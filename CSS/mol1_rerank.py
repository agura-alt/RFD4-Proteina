#!/usr/bin/env python
"""Rerank the collected AF3 passers with Mol-1, and compare the two rankings.

Two stages, run separately so the GPU work sits in its own SLURM job:

    python CSS/mol1_rerank.py prepare --passers passers --work-dir WORK
    # ... run the `mol pred` command that `prepare` prints ...
    python CSS/mol1_rerank.py collect --passers passers --work-dir WORK

`prepare` turns each collected design into a Mol-1 prediction job. `collect`
reads Mol-1's outputs back and joins them to the AF3 iPAE the designs were
gated on, so the question "did Mol-1 reorder the ranking, or reproduce it"
can be answered in one table.

### What `prepare` does, and why each step is there

1. Reads every `manifest*.csv` under --passers. The manifests are keyed on
   `(run, example_id)` -- **not** on example_id alone. Two runs can emit the
   same example_id: `css_vobarilizumab_10000` and
   `css_vobarilizumab_1000_hotspotadd` both produced
   `css_VHH_vobarilizumab_cdr123_L204CD2_L206CD2_Y246CE1_rep7_job7`, because
   an example_id is built from the input name plus `_rep<N>_job<M>` and is
   unique only within a run. Keying on example_id alone silently merges two
   different designs.

2. Decompresses each design's structure. The collected CIFs are `.cif.zst`
   and `mol json` reads neither compressed bytes nor a renamed copy.

3. Runs `mol json` per design to convert the structure to Mol-1's input JSON.
   This is deliberately not a sequence reconstruction: feeding Mol-1 the
   design's own complex means the binder and target cannot be mispaired.

4. Rewrites the job `name`. `mol json` takes the name from the *filename*, so
   every design converts to `"name": "design"` and Mol-1 would write all of
   them to `output/design/`, each overwriting the last. Jobs are renamed
   `<run>__<example_id>`, which is unique by the keying above.

5. Checks the target chain is identical across every job, and fails if not.
   A rerank compares designs against a common target; if one design's target
   drifted, its score is not comparable and averaging over it hides that.

### Which chain is which

`mol json` emits chains in structure order with no `id` field, so position is
not a reliable way to tell binder from target. Instead the target is
identified as the sequence that appears in *every* job -- it is the same
construct throughout -- and the binder is the other chain. That also gives
the check in step 5 for free.

### What `collect` reads

Mol-1 writes `output/<job_name>/seed_<seed>/predictions/` with a confidence
JSON per sample, samples ranked by `ranking_score`. Rather than assume field
names, `collect` takes **every scalar** in the confidence JSON and writes it
as a column, so which metric becomes primary stays an open choice after the
run rather than a guess before it.

Interface PAE -- the direct analogue of `oracle_ppi.min_ipae_coi` -- needs the
PAE matrix, which Mol-1 writes to a separate `full_data` JSON only with
`--need_atom_confidence true`. `collect` computes it when that file is present
and says so when it is not.

### Matching Divergence Labs' protocol

Their VHH benchmark (Sledzieski et al., *A Large-Scale Experimental Benchmark
of Open-Source Generative Antibody Design Methods*) scored designs with Mol-1
using **one seed, five diffusion samples, 20 recycles and 200 diffusion steps**,
giving Mol-1 **the target sequence with its ColabFold MSA and the binder as a
single sequence**, with **no templates**. A design's Mol-1 ipTM and ipSAE are
the **mean over its five samples**; they call a design high-ipTM at >= 0.7.

`--binder-single-sequence` reproduces the MSA half of that. `collect` averages
over samples rather than taking the first or the best.

The run settings need nothing: `mol pred` already defaults to `--seeds 101`,
`--cycle 20`, `--step 200` and `--sample 5` (confirmed from its help on
2026-12-15), which is exactly that protocol. `--pred-extra` exists only for
departing from it.

In their hands Mol-1 ipTM was the best single ranker of binders within a
target, at median average precision 0.26 (IQR 0.14-0.39); Mol-1 ipSAE reached
0.22. Note their RFD4-Proteina arm gated on **OpenFold3** interface PAE, not
AF3's, so "interface PAE" there is not the same number as the
`oracle_ppi.min_ipae_coi` this script joins against.

**Unverified against a real Mol-1 output:** the confidence JSON's field names
and the `full_data` PAE layout are read defensively here but have not been
checked against an actual prediction. Run `collect` on a single job first and
read what it reports before trusting a full sweep.
"""

import argparse
import hashlib
import json
import re
import shutil
import subprocess
import sys
from pathlib import Path

import pandas as pd

IPAE_COLUMN = "oracle_ppi.min_ipae_coi"
STRUCTURE_COLUMN = "designed_structure_path"
KEY = ["run", "example_id"]

# The four repo VHH frameworks the campaign used. These are real antibody
# frameworks with designed CDRs, not de novo sequences, so each has a deep
# MSA -- and the four differ in how deep. Recording the framework lets a
# ranking be checked for tracking framework rather than design quality.
FRAMEWORKS = ("caplacizumab", "ozoralizumab", "vobarilizumab", "h-NbBCII10")


def framework_of(example_id: str) -> str:
    low = str(example_id).lower()
    for fw in FRAMEWORKS:
        if fw.lower() in low:
            return fw
    return "unknown"


def population(run: str) -> str:
    """Which gate a design was selected under.

    The two arms were gated differently -- de novo at iPAE <= 5.0, partial
    diffusion at <= 1.2 -- so a pooled correlation against iPAE is partly
    measuring which arm a design came from. Reported separately as well.
    """
    return "partial_diffusion" if "partial" in str(run) else "de_novo"


def sequence_id(seq: str, target_seq: str) -> str:
    """Stable FASTA record name for a sequence, derived from the sequence itself.

    Deterministic across runs, so the FASTA written by one `prepare` and the
    MSAs searched from it still line up on a later `prepare --msa-dir`.
    """
    if seq == target_seq:
        return "target"
    return "binder_" + hashlib.sha1(seq.encode()).hexdigest()[:12]


# ---------------------------------------------------------------- helpers


def load_manifests(passers: Path) -> pd.DataFrame:
    """Read every manifest under the collected tree into one frame."""
    paths = sorted(passers.glob("manifest*.csv"))
    if not paths:
        raise SystemExit(
            f"no manifest*.csv under {passers}\n"
            "       Run CSS/collect_passers.py first; it writes manifest.csv\n"
            "       into its --dest, which this expects to be --passers."
        )
    frames = []
    for p in paths:
        df = pd.read_csv(p)
        df = df.copy()
        df["manifest"] = p.name
        frames.append(df)
        print(f"  {p.name}: {len(df)} design(s)")
    pooled = pd.concat(frames, ignore_index=True)

    for col in KEY + [STRUCTURE_COLUMN]:
        if col not in pooled.columns:
            raise SystemExit(f"manifest is missing required column `{col}`")

    dupes = pooled.duplicated(subset=KEY, keep=False)
    if dupes.any():
        print(f"\n{dupes.sum()} row(s) share a (run, example_id); keeping the first of each:")
        print(pooled.loc[dupes, KEY + ["manifest"]].to_string(index=False))
        pooled = pooled.drop_duplicates(subset=KEY, keep="first")
    return pooled


def job_name(run: str, example_id: str) -> str:
    return f"{run}__{example_id}"


def decompress(src: Path, dst: Path) -> None:
    """Write src to dst, decompressing if it is zstd-compressed.

    Never renames compressed bytes: a .cif holding zstd fails to parse later,
    somewhere unrelated to here.
    """
    dst.parent.mkdir(parents=True, exist_ok=True)
    if src.suffix != ".zst":
        shutil.copy2(src, dst)
        return
    try:
        import zstandard

        dst.write_bytes(zstandard.ZstdDecompressor().decompress(src.read_bytes()))
        return
    except ImportError:
        pass
    proc = subprocess.run(
        ["zstd", "-q", "-d", "-f", str(src), "-o", str(dst)],
        capture_output=True,
        text=True,
    )
    if proc.returncode != 0:
        raise RuntimeError(f"zstd failed on {src}: {proc.stderr.strip()}")


def run_mol_json(structure: Path, out_dir: Path) -> list[dict]:
    """Convert one structure to Mol-1 input JSON and return its job list."""
    out_dir.mkdir(parents=True, exist_ok=True)
    for stale in out_dir.glob("*.json"):
        stale.unlink()
    proc = subprocess.run(
        ["mol", "json", "--input", str(structure), "--out_dir", str(out_dir)],
        capture_output=True,
        text=True,
    )
    if proc.returncode != 0:
        raise RuntimeError(
            f"`mol json` failed on {structure}\n{proc.stdout}\n{proc.stderr}"
        )
    written = sorted(out_dir.glob("*.json"))
    if not written:
        raise RuntimeError(f"`mol json` wrote no JSON for {structure}")
    loaded = json.loads(written[0].read_text())
    return loaded if isinstance(loaded, list) else [loaded]


def load_msa_index(msa_dir: Path) -> dict[str, dict[str, str]] | None:
    """Map a chain to its MSA files, from `mol msa`'s msa_index.json.

    The real shape, confirmed 2026-12-15 against a Delta run, is a list of
    records::

        {"id": "binder_00aa0144cc79", "sequence": "EVQL...", "dir": "/.../binder_00aa0144cc79"}

    where `dir` holds `pairing.a3m` and `non_pairing.a3m` -- the taxonomy-paired
    and unpaired alignments. Both are attached: the paired alignment exists so
    chains can be matched across species, and leaving it out discards that.

    Keyed by **sequence** as well as by id, because the sequence is carried in
    the index itself and matching on it removes any dependence on this script's
    own naming lining up with what was searched.
    """
    candidates = sorted(msa_dir.rglob("msa_index.json"))
    if not candidates:
        return None
    raw = json.loads(candidates[0].read_text())
    base = candidates[0].parent
    out: dict[str, dict[str, str]] = {}

    def resolve(value: str) -> Path:
        p = Path(value)
        return p if p.is_absolute() else (base / p)

    def from_dir(directory: Path) -> dict[str, str]:
        found: dict[str, str] = {}
        unpaired = directory / "non_pairing.a3m"
        paired = directory / "pairing.a3m"
        if unpaired.exists():
            found["unpairedMsaPath"] = str(unpaired)
        if paired.exists():
            found["pairedMsaPath"] = str(paired)
        if not found:
            # Unexpected filenames: take a lone a3m rather than nothing.
            loose = sorted(directory.glob("*.a3m"))
            if len(loose) == 1:
                found["unpairedMsaPath"] = str(loose[0])
        return found

    records = raw if isinstance(raw, list) else []
    if isinstance(raw, dict):
        records = [
            {"id": k, **(v if isinstance(v, dict) else {"dir": v})} for k, v in raw.items()
        ]

    for item in records:
        if not isinstance(item, dict):
            continue
        paths: dict[str, str] = {}
        if isinstance(item.get("dir"), str):
            paths = from_dir(resolve(item["dir"]))
        else:
            for field in ("unpairedMsaPath", "unpaired", "a3m", "path"):
                if isinstance(item.get(field), str):
                    paths["unpairedMsaPath"] = str(resolve(item[field]))
                    break
            if isinstance(item.get("pairedMsaPath"), str):
                paths["pairedMsaPath"] = str(resolve(item["pairedMsaPath"]))
        if not paths:
            continue
        for key in (item.get("sequence"), item.get("id"), item.get("name")):
            if isinstance(key, str) and key:
                out[key] = paths
    return out or None


def write_single_sequence_msa(directory: Path, seq: str, target_seq: str) -> dict[str, str]:
    """Write an a3m holding only the query, and return its path for the job JSON.

    An a3m whose only record is the sequence itself gives the model no
    evolutionary signal for that chain -- Divergence's "the binder as a single
    sequence". Written as a file rather than left absent so `mol pred` treats
    the chain's MSA as supplied and does not search for it, which on a compute
    node would fail for want of network.
    """
    directory.mkdir(parents=True, exist_ok=True)
    name = sequence_id(seq, target_seq)
    path = directory / f"{name}.a3m"
    if not path.exists():
        path.write_text(f">{name}\n{seq}\n")
    return {"unpairedMsaPath": str(path)}


def chain_sequences(job: dict) -> list[str]:
    seqs = []
    for entry in job.get("sequences", []):
        for kind, body in entry.items():
            if kind == "proteinChain":
                seqs.append(body.get("sequence", ""))
    return seqs


# ---------------------------------------------------------------- prepare


def cmd_prepare(args: argparse.Namespace) -> int:
    passers = args.passers
    work = args.work_dir
    print(f"reading manifests under {passers}")
    manifest = load_manifests(passers)
    print(f"\n{len(manifest)} unique design(s) by (run, example_id)")

    struct_dir = work / "structures"
    json_dir = work / "mol_json"
    jobs: list[dict] = []
    index_rows: list[dict] = []
    failures: list[tuple[str, str]] = []

    total = len(manifest)
    reused = 0
    for position, (_, row) in enumerate(manifest.iterrows(), start=1):
        name = job_name(row["run"], row["example_id"])
        rel = str(row[STRUCTURE_COLUMN])
        if not rel:
            failures.append((name, f"no {STRUCTURE_COLUMN} recorded"))
            continue
        src = passers / rel
        if not src.exists():
            failures.append((name, f"missing structure {src}"))
            continue

        plain = struct_dir / f"{name}.cif"
        cached = sorted((json_dir / name).glob("*.json")) if args.resume else []
        try:
            if cached:
                # A conversion from an earlier run. `mol json` is deterministic
                # for a given structure, so reusing it is equivalent to redoing
                # it -- and at ~11 s per design, redoing 161 of them is not.
                loaded = json.loads(cached[0].read_text())
                converted = loaded if isinstance(loaded, list) else [loaded]
                reused += 1
                print(f"[{position}/{total}] {name} (cached)", flush=True)
            else:
                decompress(src, plain)
                converted = run_mol_json(plain, json_dir / name)
                print(f"[{position}/{total}] {name}", flush=True)
        except Exception as exc:  # noqa: BLE001 - reported, not swallowed
            failures.append((name, str(exc)))
            print(f"[{position}/{total}] {name} FAILED", flush=True)
            continue

        if len(converted) != 1:
            failures.append((name, f"`mol json` produced {len(converted)} jobs, expected 1"))
            continue
        job = converted[0]
        job["name"] = name
        jobs.append(job)
        index_rows.append(
            {
                "run": row["run"],
                "example_id": row["example_id"],
                "job_name": name,
                "framework": framework_of(row["example_id"]),
                "manifest": row.get("manifest", ""),
                IPAE_COLUMN: row.get(IPAE_COLUMN, ""),
                "n_protein_chains": len(chain_sequences(job)),
            }
        )

    if reused:
        print(f"\nreused {reused} conversion(s) already under {json_dir}")

    if failures:
        print(f"\n{len(failures)} design(s) could not be prepared:")
        for name, why in failures[:10]:
            print(f"  {name}\n    {why}")
        if len(failures) > 10:
            print(f"  ... and {len(failures) - 10} more")

    if not jobs:
        print("\nNothing to predict.")
        return 1

    # The target is the chain common to every job; the binder is the other.
    common = set(chain_sequences(jobs[0]))
    for job in jobs[1:]:
        common &= set(chain_sequences(job))
    if len(common) != 1:
        print(
            f"\nFAIL: expected exactly one sequence shared by all {len(jobs)} jobs "
            f"(the target); found {len(common)}."
        )
        print("      The designs do not share a single common target, so their")
        print("      Mol-1 scores are not comparable. Inspect before continuing.")
        for job in jobs[:3]:
            print(f"      {job['name']}: lengths {[len(s) for s in chain_sequences(job)]}")
        return 1
    target_seq = next(iter(common))
    print(f"\ncommon target chain: {len(target_seq)} residues")

    for job, row in zip(jobs, index_rows):
        seqs = chain_sequences(job)
        binders = [s for s in seqs if s != target_seq]
        row["binder_length"] = len(binders[0]) if len(binders) == 1 else -1
        row["target_length"] = len(target_seq)

    odd = [r for r in index_rows if r["binder_length"] < 0]
    if odd:
        print(f"\n{len(odd)} job(s) do not have exactly one non-target chain:")
        for r in odd[:5]:
            print(f"  {r['job_name']}")
        print("  These are kept, but their binder length is recorded as -1.")

    work.mkdir(parents=True, exist_ok=True)

    # Every distinct chain sequence, written once, for a single `mol msa` run.
    unique: dict[str, str] = {}
    for job in jobs:
        for seq in chain_sequences(job):
            unique.setdefault(sequence_id(seq, target_seq), seq)
    fasta_path = work / "sequences.fasta"
    with fasta_path.open("w") as fh:
        for name, seq in sorted(unique.items()):
            fh.write(f">{name}\n{seq}\n")
    print(f"\nwrote {fasta_path}  ({len(unique)} unique sequence(s))")
    print("  The binders are VHH frameworks with designed CDRs, not de novo")
    print("  sequences, so each has a real MSA and the frameworks differ in depth.")

    index = None
    if args.msa_dir is not None:
        index = load_msa_index(args.msa_dir)
        if index is None:
            print(f"\nFAIL: no readable msa_index.json under {args.msa_dir}")
            print("      Run `mol msa` on sequences.fasta first; see the command below.")
            return 1

    attached = 0
    paired_count = 0
    single_seq = 0
    unresolved: set[str] = set()
    if index is not None or args.msa_path is not None:
        single_dir = work / "single_sequence_msa"
        for job in jobs:
            for entry in job.get("sequences", []):
                body = entry.get("proteinChain")
                if body is None:
                    continue
                seq = body.get("sequence", "")
                is_target = seq == target_seq

                if not is_target and args.binder_single_sequence:
                    # "the binder as a single sequence" -- an a3m holding only
                    # the query. Written rather than left absent so `mol pred`
                    # skips the search instead of reaching for the network,
                    # which a compute node cannot do.
                    body.update(write_single_sequence_msa(single_dir, seq, target_seq))
                    single_seq += 1
                    attached += 1
                    continue

                msa: dict[str, str] | None = None
                if is_target and args.msa_path is not None:
                    msa = {"unpairedMsaPath": str(args.msa_path)}
                elif index is not None:
                    # Sequence first: it is carried in the index, so this does
                    # not depend on this script's naming matching what was
                    # searched.
                    msa = index.get(seq) or index.get(sequence_id(seq, target_seq))
                if msa is None:
                    unresolved.add(sequence_id(seq, target_seq))
                    continue
                body.update(msa)
                attached += 1
                if "pairedMsaPath" in msa:
                    paired_count += 1

        print(f"\nattached MSAs to {attached} chain(s)")
        if single_seq:
            print(f"  {single_seq} binder chain(s) as a single sequence, under {single_dir}")
        print(f"  {paired_count} chain(s) also got a taxonomy-paired alignment")
        if unresolved:
            print(f"  {len(unresolved)} sequence(s) had no MSA:")
            for key in sorted(unresolved)[:5]:
                print(f"    {key}")
            print("  Those chains will be searched at predict time, which needs network.")

    jobs_path = work / "mol1_jobs.json"
    jobs_path.write_text(json.dumps(jobs, indent=2))

    shard_paths: list[Path] = []
    if args.shards > 1:
        # Round-robin, not contiguous blocks: the manifests are read in order,
        # so contiguous shards would put every partial-diffusion design in the
        # same task. Round-robin spreads any systematically slower population
        # across tasks, so one task does not become the long pole.
        for stale in work.glob("mol1_jobs_[0-9][0-9][0-9].json"):
            stale.unlink()
        for shard in range(args.shards):
            members = jobs[shard :: args.shards]
            if not members:
                continue
            path = work / f"mol1_jobs_{shard:03d}.json"
            path.write_text(json.dumps(members, indent=2))
            shard_paths.append(path)
        sizes = [len(json.loads(p.read_text())) for p in shard_paths]
        print(
            f"\nwrote {len(shard_paths)} shard(s) of "
            f"{min(sizes)}-{max(sizes)} job(s) each, as mol1_jobs_NNN.json"
        )
    index_path = work / "mol1_index.csv"
    pd.DataFrame(index_rows).to_csv(index_path, index=False)

    print(f"\nwrote {jobs_path}  ({len(jobs)} job(s))")
    print(f"wrote {index_path}")

    root = args.mol_root or "<your MOL_ROOT_DIR>"
    if attached == 0:
        print("\nNo MSAs attached. Search them once, on a LOGIN node (needs network):\n")
        print(f"  export MOL_ROOT_DIR={root}")
        print(f"  mol msa --input {fasta_path} --out_dir {work / 'msa'}")
        print(f"\nThen re-run this with --msa-dir {work / 'msa'} and predict.")
        print("\nOr skip MSAs entirely, with --use_msa false on the predict step.")
        print("  That handicaps every design, but not equally: the four VHH")
        print("  frameworks have different alignment depths, so turning MSAs off")
        print("  removes different amounts of signal from different designs.")

    print("\nPredict with (GPU node):\n")
    print(f"  export MOL_ROOT_DIR={root}")
    print("  export LAYERNORM_TYPE=torch")
    extra = " --need_atom_confidence true" if args.need_atom_confidence else ""
    msa = "" if attached else " --use_msa false"
    tail = f" {args.pred_extra}" if args.pred_extra else ""
    print(f"  mol pred -i {jobs_path} -o {work / 'output'}{msa}{extra}{tail}")
    if not args.pred_extra:
        print(
            "\n  Divergence ran one seed, five diffusion samples, 20 recycles and\n"
            "  200 diffusion steps per design, scoring each design as the MEAN over\n"
            "  its five samples. `mol pred` already defaults to --seeds 101,\n"
            "  --sample 5, --cycle 20 and --step 200, so that protocol needs no\n"
            "  flags; --pred-extra is only for departing from it."
        )
    if shard_paths:
        last = len(shard_paths) - 1
        print(f"\nOr as an array over the shards, which is what {len(jobs)} designs wants:")
        print(f"  sbatch --array=0-{last} CSS/submit_mol1_pred.sh")
        print("  Add %5 to the array range to throttle concurrency.")
    return 0


# ---------------------------------------------------------------- collect


def scalars(obj: dict, prefix: str = "") -> dict:
    """Flatten every scalar in a confidence JSON into one row of columns."""
    out: dict[str, object] = {}
    for key, value in obj.items():
        name = f"{prefix}{key}"
        if isinstance(value, (int, float, str, bool)) or value is None:
            out[name] = value
        elif isinstance(value, dict):
            out.update(scalars(value, prefix=f"{name}."))
    return out


def interface_pae(full_data: dict, target_len: int, binder_len: int) -> float | None:
    """Minimum PAE across the chain interface, mirroring AF3's `chain_pair_pae_min`.

    Mol-1 writes the matrix as `token_pair_pae` in the `full_data` JSON, with
    `token_asym_id` giving each token's chain. Tokens are NOT one per residue
    -- a 140 + 124 residue complex comes out at 267 tokens, not 264 -- so the
    interface is split by `token_asym_id` rather than by residue counts.

    Falls back to a length split only when there is no chain map and the token
    count does happen to equal the residue count. Returns None rather than
    guessing when neither holds.
    """
    pae = (
        full_data.get("token_pair_pae")
        or full_data.get("pae")
        or full_data.get("predicted_aligned_error")
    )
    if not isinstance(pae, list) or not pae:
        return None
    n = len(pae)
    if any(not isinstance(row, list) or len(row) != n for row in pae):
        return None

    import numpy as np

    matrix = np.asarray(pae, dtype=float)
    asym = full_data.get("token_asym_id")
    if isinstance(asym, list) and len(asym) == n and len(set(asym)) > 1:
        ids = np.asarray(asym)
        cross = ids[:, None] != ids[None, :]
        return float(matrix[cross].min())

    if target_len > 0 and binder_len > 0 and target_len + binder_len == n:
        cross = np.zeros((n, n), dtype=bool)
        cross[:target_len, target_len:] = True
        cross[target_len:, :target_len] = True
        return float(matrix[cross].min())
    return None


def spearman_block(frame: pd.DataFrame, columns: list[str], label: str) -> None:
    """Rank-correlate each column against iPAE over one set of designs.

    Columns that are constant across the set are listed once rather than
    printed as nan: scipy cannot define a correlation for them, and a column
    like num_recycles is constant by construction, not by accident.
    """
    ip = pd.to_numeric(frame[IPAE_COLUMN], errors="coerce")
    print(f"  [{label}]")
    constant = []
    reported = 0
    for col in columns:
        if col not in frame.columns:
            continue
        vals = pd.to_numeric(frame[col], errors="coerce")
        ok = ip.notna() & vals.notna()
        if ok.sum() < 3:
            continue
        if vals[ok].nunique() < 2:
            constant.append(col)
            continue
        rho = ip[ok].corr(vals[ok], method="spearman")
        reported += 1
        print(f"    {col:<40} rho = {rho:+.3f}  (n={int(ok.sum())})")
    if constant:
        print(f"    constant across this set, so no rho: {', '.join(constant)}")
    if not reported:
        print("    too few designs with both values to correlate (need 3)")


def cmd_collect(args: argparse.Namespace) -> int:
    work = args.work_dir
    index_path = work / "mol1_index.csv"
    if not index_path.exists():
        raise SystemExit(f"no {index_path}; run `prepare` first")
    index = pd.read_csv(index_path)
    out_root = work / "output"
    if not out_root.exists():
        raise SystemExit(f"no {out_root}; run `mol pred` first")

    rows = []
    missing = []
    no_pae = 0
    for _, entry in index.iterrows():
        name = entry["job_name"]
        job_dir = out_root / name
        confs = sorted(job_dir.rglob("*confidence*.json"))
        if not confs:
            missing.append(name)
            continue
        for conf_path in confs:
            try:
                conf = json.loads(conf_path.read_text())
            except json.JSONDecodeError as exc:
                missing.append(f"{name} ({conf_path.name}: {exc})")
                continue
            row = {
                "run": entry["run"],
                "example_id": entry["example_id"],
                "job_name": name,
                "framework": entry.get("framework", "unknown"),
                "population": population(entry["run"]),
                IPAE_COLUMN: entry.get(IPAE_COLUMN),
                "seed": conf_path.parent.parent.name,
                "sample": conf_path.stem,
            }
            row.update(scalars(conf))
            # Pair by sample index, not by directory order: a predictions/
            # directory holds one full_data file per sample, and taking the
            # first would give sample 0's confidence another sample's PAE.
            suffix = re.search(r"(sample_\d+)$", conf_path.stem)
            full = [
                p
                for p in sorted(conf_path.parent.glob("*full_data*.json"))
                if suffix is None or p.stem.endswith(suffix.group(1))
            ]
            if full:
                try:
                    fd = json.loads(full[0].read_text())
                    row["mol1_min_interface_pae"] = interface_pae(
                        fd,
                        int(entry.get("target_length", -1) or -1),
                        int(entry.get("binder_length", -1) or -1),
                    )
                except (json.JSONDecodeError, OSError):
                    row["mol1_min_interface_pae"] = None
            else:
                no_pae += 1
            rows.append(row)

    if missing:
        print(f"{len(missing)} job(s) have no readable confidence JSON:")
        for name in missing[:10]:
            print(f"  {name}")
        if len(missing) > 10:
            print(f"  ... and {len(missing) - 10} more")

    if not rows:
        print("No Mol-1 results found.")
        return 1

    scores = pd.DataFrame(rows)
    out_csv = work / "mol1_scores.csv"
    scores.to_csv(out_csv, index=False)
    print(f"\nwrote {out_csv}  ({len(scores)} row(s), {scores.job_name.nunique()} job(s))")
    if no_pae:
        print(
            f"{no_pae} prediction(s) had no full_data JSON, so no interface PAE.\n"
            "  Re-run `mol pred` with --need_atom_confidence true to get the PAE matrix."
        )

    numeric = [
        c
        for c in scores.columns
        if c not in KEY + ["job_name", "framework", "population", "seed", "sample", IPAE_COLUMN]
        and pd.api.types.is_numeric_dtype(scores[c])
    ]
    print(f"\nnumeric Mol-1 columns available: {', '.join(numeric) if numeric else '(none)'}")

    # One row per design, each metric averaged over that design's samples.
    # Divergence defines a design's Mol-1 ipTM and ipSAE as the mean over its
    # five samples; taking the first or the best would not be the same number.
    keep = ["run", "example_id", "job_name", "framework", "population", IPAE_COLUMN]
    per_job = (
        scores.groupby("job_name", as_index=False)
        .agg(
            {
                **{c: "first" for c in keep if c in scores.columns and c != "job_name"},
                **{c: "mean" for c in numeric},
                "sample": "count",
            }
        )
        .rename(columns={"sample": "n_samples"})
    )

    # Keep the spread beside each mean. Mol-1 reproduces itself almost exactly
    # when it believes a complex and scatters when it does not, so sample SD is
    # a confidence signal in its own right -- measured at rho = -0.75 against
    # ipTM on the first 29 designs -- and averaging alone discards it.
    spread = scores.groupby("job_name")[numeric].std(ddof=1)
    spread.columns = [f"{c}_sd" for c in spread.columns]
    per_job = per_job.merge(spread.reset_index(), on="job_name", how="left")

    head = [c for c in keep if c in per_job.columns]
    pairs = [x for c in numeric for x in (c, f"{c}_sd") if x in per_job.columns]
    per_job = per_job[head + pairs + ["n_samples"]]

    per_job_csv = work / "mol1_scores_per_design.csv"
    per_job.to_csv(per_job_csv, index=False)
    print(f"wrote {per_job_csv}  ({len(per_job)} design(s), metrics averaged over samples)")
    counts = per_job["n_samples"].value_counts().sort_index()
    summary = ", ".join(f"{int(n)} sample(s): {int(k)} design(s)" for n, k in counts.items())
    print(f"  {summary}")
    if len(counts) > 1:
        print("  NOT every design has the same sample count; means are over unequal n.")

    ipae = pd.to_numeric(scores[IPAE_COLUMN], errors="coerce")
    if ipae.notna().any() and numeric:
        columns = numeric + [f"{c}_sd" for c in numeric if f"{c}_sd" in per_job.columns]
        print(f"\nSpearman against {IPAE_COLUMN} (lower iPAE = better design):")
        spearman_block(per_job, columns, "all designs")
        if "population" in per_job.columns and per_job.population.nunique() > 1:
            print(
                "\n  The two arms were gated differently (de novo <= 5.0, partial\n"
                "  diffusion <= 1.2), so the pooled rho above is partly reading\n"
                "  which arm a design came from. Separately:"
            )
            for name, part in per_job.groupby("population"):
                print()
                spearman_block(part, columns, f"{name} (n={len(part)})")
        print(
            "\n  A metric where better = higher should show a NEGATIVE rho against\n"
            "  iPAE, where better = lower. A rho near zero means Mol-1 is ranking\n"
            "  on something AF3's iPAE does not capture -- which is the point of\n"
            "  the exercise, not a failure."
        )
    return 0


# ---------------------------------------------------------------- cli


def main() -> int:
    ap = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter
    )
    sub = ap.add_subparsers(dest="command", required=True)

    p = sub.add_parser("prepare", help="build Mol-1 input JSON from the collected passers")
    p.add_argument("--passers", type=Path, default=Path("passers"))
    p.add_argument("--work-dir", type=Path, required=True)
    p.add_argument(
        "--msa-dir",
        type=Path,
        help="output of `mol msa` on sequences.fasta; attaches an MSA to EVERY chain",
    )
    p.add_argument(
        "--msa-path",
        type=Path,
        help="single precomputed target MSA; use with --binder-single-sequence",
    )
    p.add_argument(
        "--binder-single-sequence",
        action="store_true",
        help=(
            "give each binder an a3m holding only its own sequence, so it gets no "
            "evolutionary signal. Matches Divergence's protocol (target with its "
            "ColabFold MSA, binder as a single sequence, no templates)."
        ),
    )
    p.add_argument(
        "--pred-extra",
        default="",
        help="extra flags to print in the mol pred command, e.g. sample/recycle settings",
    )
    p.add_argument(
        "--shards",
        type=int,
        default=1,
        help="also write the jobs split round-robin into N files, for a SLURM array",
    )
    p.add_argument("--mol-root", help="value to print in the MOL_ROOT_DIR export")
    p.add_argument(
        "--resume",
        action="store_true",
        help="reuse conversions already under <work-dir>/mol_json instead of redoing them",
    )
    p.add_argument(
        "--need-atom-confidence",
        action="store_true",
        default=True,
        help="print the mol pred command with --need_atom_confidence true (default)",
    )
    p.add_argument(
        "--no-need-atom-confidence",
        dest="need_atom_confidence",
        action="store_false",
        help="omit it; no PAE matrix, so no interface PAE",
    )
    p.set_defaults(func=cmd_prepare)

    c = sub.add_parser("collect", help="read Mol-1 outputs and join to the AF3 iPAE")
    c.add_argument("--passers", type=Path, default=Path("passers"))
    c.add_argument("--work-dir", type=Path, required=True)
    c.set_defaults(func=cmd_collect)

    args = ap.parse_args()
    return args.func(args)


if __name__ == "__main__":
    sys.exit(main())
