#!/usr/bin/env python
"""Copy every design at or under an iPAE gate into one tree, with a manifest.

Written to move one cluster's passers to another. The groove arm ran on Anvil and
its designs and refolds live there alone; everything else in the campaign is on
Delta. This collects just the passing designs so the two halves can be pooled.

    python CSS/collect_passers.py <run_dir> [<run_dir> ...] --dest DIR [--gate 5]

Each <run_dir> is a run's out_dir -- the directory holding inference_metrics/ --
exactly as CSS/report_ipae.py takes them.

What it copies, per passing design, is whatever the metrics CSV names in its path
columns: the generated structure, the chain-of-interest CIF, and each oracle's
refold and confidence JSON. Filenames are never guessed. That matters for the
chain CIF in particular, which does NOT live in the design's own directory --
it is written under inference_samples/foldseek_input_chains/<hash>/<example_id>/,
so copying per-design folders would miss the one file CSS/triage_and_cluster.py
needs.

### Layout, and why it mirrors the source

Files are written to <dest>/<path relative to --root>, preserving the source tree
rather than flattening it. That keeps CSS/triage_and_cluster.py usable unchanged:
it reads designed_chain_path out of the same metrics CSVs and rebases with a
single prefix rewrite. After collecting with --root R, pool on the far side with

    python CSS/triage_and_cluster.py <csvs> --remap R=<dest>

--root defaults to the longest common parent of every file to be copied, which is
printed; pass it explicitly when that inference is not what you want.

### Stale paths

Paths in the CSV are absolute and recorded at generation time, so they go stale
when a run is moved. css_high's rows, for instance, still say
/scratch/bjua/agurajapu/..., a location that does not exist on Delta. Use --remap
to rewrite them on the way in -- same OLD=NEW form as triage_and_cluster.py, and
repeatable. Anything still missing afterwards is reported and counted, never
skipped silently; a design missing a file it should have is a finding, not noise.
"""

import argparse
import shutil
import sys
from pathlib import Path

import pandas as pd

DEFAULT_COLUMN = "oracle_ppi.min_ipae_coi"
DEFAULT_GATE = 5.0

# Path columns copied when present. Absent columns are not an error: a run with no
# apo oracle simply has no apo rows to carry.
PATH_COLUMNS = [
    "designed_structure_path",
    "designed_chain_path",
    "oracle_ppi.refolded_structure_path",
    "oracle_ppi.confidence_json_path",
    "oracle_apo.apo.refolded_structure_path",
    "oracle_apo.apo.confidence_json_path",
]


def load_run(out_dir: Path) -> pd.DataFrame:
    """Read every per-example metrics CSV under a run directory, newest row per design.

    Mirrors CSS/report_ipae.py so both tools agree on what a run contains.
    """
    csvs = sorted(out_dir.rglob("per_example_metrics*.csv"), key=lambda f: f.stat().st_mtime)
    if not csvs:
        raise FileNotFoundError(
            f"no per_example_metrics*.csv under {out_dir}\n"
            "       Check the path is the run's out_dir (the directory containing\n"
            "       inference_metrics/), not the repository root or inference_samples/."
        )
    frames = [pd.read_csv(c) for c in csvs]
    df = pd.concat(frames, ignore_index=True)
    if "example_id" in df.columns:
        df = df.drop_duplicates(subset="example_id", keep="last")
    # .copy() de-fragments first: these CSVs run to ~150 columns and assigning into
    # the concatenated frame otherwise warns.
    df = df.copy()
    df["run"] = out_dir.name
    return df


def apply_remaps(path: str, remaps: list[tuple[str, str]]) -> str:
    for old, new in remaps:
        if path.startswith(old):
            return new + path[len(old):]
    return path


def resolve(path: str) -> Path | None:
    """Return the file, trying the other compression suffix if the recorded one is gone.

    compress_outputs decides whether structures land as .cif or .cif.zst, and a run
    can be re-aggregated under the other setting. Never rename the bytes -- just look
    for the sibling the recorded name implies.
    """
    p = Path(path)
    if p.exists():
        return p
    alt = Path(path[: -len(".zst")]) if path.endswith(".zst") else Path(path + ".zst")
    return alt if alt.exists() else None


def main() -> int:
    ap = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter
    )
    ap.add_argument("out_dirs", nargs="+", type=Path)
    ap.add_argument("--dest", required=True, type=Path, help="destination root")
    ap.add_argument("--gate", type=float, default=DEFAULT_GATE)
    ap.add_argument("--column", default=DEFAULT_COLUMN, help=f"default {DEFAULT_COLUMN}")
    ap.add_argument(
        "--root",
        type=Path,
        help="source prefix stripped before copying; default is the common parent",
    )
    ap.add_argument(
        "--remap",
        action="append",
        default=[],
        metavar="OLD=NEW",
        help="rewrite recorded paths starting with OLD; repeatable",
    )
    ap.add_argument("--dry-run", action="store_true", help="report, copy nothing")
    args = ap.parse_args()

    remaps: list[tuple[str, str]] = []
    for entry in args.remap:
        if "=" not in entry:
            print(f"--remap needs OLD=NEW, got {entry!r}", file=sys.stderr)
            return 2
        old, new = entry.split("=", 1)
        remaps.append((old, new))

    frames = []
    for out_dir in args.out_dirs:
        try:
            frames.append(load_run(out_dir))
        except FileNotFoundError as exc:
            print(f"=== {out_dir} ===\n  FAIL: {exc}\n")
    if not frames:
        print("No runs could be read.")
        return 1

    pooled = pd.concat(frames, ignore_index=True)
    if args.column not in pooled.columns:
        near = [c for c in pooled.columns if "ipae" in c.lower()]
        print(f"MISSING column `{args.column}`.")
        print(f"iPAE-ish columns present: {', '.join(near) if near else '(none)'}")
        return 1

    values = pd.to_numeric(pooled[args.column], errors="coerce")
    passers = pooled[values <= args.gate].copy()
    print(f"{len(pooled)} design(s) pooled, {len(passers)} at or under {args.column} <= {args.gate}")
    for run, n in passers["run"].value_counts().sort_index().items():
        print(f"  {run}: {n}")
    if passers.empty:
        return 1

    present = [c for c in PATH_COLUMNS if c in passers.columns]
    missing_cols = [c for c in PATH_COLUMNS if c not in passers.columns]
    if missing_cols:
        print(f"\ncolumns not in these runs (nothing copied for them): {', '.join(missing_cols)}")

    # Resolve every file first, so --root is inferred over what will actually be copied
    # and a run with broken paths fails before anything is written.
    jobs: list[tuple[int, str, Path]] = []
    misses: list[tuple[str, str, str]] = []
    for idx, row in passers.iterrows():
        for col in present:
            raw = row.get(col)
            if not isinstance(raw, str) or not raw:
                continue
            remapped = apply_remaps(raw, remaps)
            found = resolve(remapped)
            if found is None:
                misses.append((str(row.get("example_id", idx)), col, remapped))
            else:
                jobs.append((idx, col, found))

    if misses:
        print(f"\n{len(misses)} recorded file(s) not found:")
        for example_id, col, path in misses[:10]:
            print(f"  {example_id}  {col}\n    {path}")
        if len(misses) > 10:
            print(f"  ... and {len(misses) - 10} more")
        print("  Use --remap OLD=NEW if the run moved since it was written.")

    if not jobs:
        print("\nNothing to copy.")
        return 1

    if args.root is not None:
        root = args.root
    else:
        root = jobs[0][2].parent
        for _, _, p in jobs[1:]:
            while root != root.parent and not p.is_relative_to(root):
                root = root.parent
    print(f"\nsource root: {root}")
    print(f"destination: {args.dest}")
    print(f"  pool on the far side with --remap {root}={args.dest.resolve()}")

    outside = [p for _, _, p in jobs if not p.is_relative_to(root)]
    if outside:
        print(f"\n{len(outside)} file(s) fall outside --root and cannot be laid out relative to it:")
        for p in outside[:5]:
            print(f"  {p}")
        print("  Pass a --root that contains them, or collect those runs separately.")
        return 1

    copied = 0
    total_bytes = 0
    rel_by_row: dict[tuple[int, str], str] = {}
    for idx, col, src in jobs:
        rel = src.relative_to(root)
        dst = args.dest / rel
        rel_by_row[(idx, col)] = str(rel)
        total_bytes += src.stat().st_size
        if args.dry_run:
            continue
        dst.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(src, dst)
        copied += 1

    verb = "would copy" if args.dry_run else "copied"
    print(f"\n{verb} {len(jobs)} file(s), {total_bytes / 1e6:.1f} MB")

    manifest = passers[[c for c in ("run", "example_id", args.column) if c in passers.columns]].copy()
    for col in present:
        manifest[col] = [rel_by_row.get((idx, col), "") for idx in passers.index]
    manifest_path = args.dest / "manifest.csv"
    if args.dry_run:
        print(f"would write {manifest_path}")
    else:
        manifest.to_csv(manifest_path, index=False)
        print(f"wrote {manifest_path}")

    if misses:
        print(f"\n{len(misses)} file(s) were missing; the manifest leaves those cells empty.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
