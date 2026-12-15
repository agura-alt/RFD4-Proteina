# Design run history

Reconstructed 2026-11-19 from the output trees under `runs/`, the provenance headers in
`CSS/configs/*.yaml`, and git history. Updated 2026-11-23 with the Phase 3 results, the native
control's diagnosis, and the triage and structural clustering of the ≤5 Å designs.

Provenance of the numbers below: Phase 1, Phase 2 and the native control were recomputed
locally from each run's `per_example_metrics.csv`. The Phase 3 arms have **not** been synced
to this machine — their figures are transcribed from `CSS/report_ipae.py` output run against
the output trees on Delta. Sync the CSVs before relying on anything beyond what is quoted here.

---

## Run trees and their configs

Delta inventory taken **2026-12-10** at `/u/agurajapu/RFD4-Proteina` with

```bash
for d in runs/*/inference_samples; do printf '%6d  %s\n' "$(find "$d" -name '*_generated.cif*' | wc -l)" "${d%/inference_samples}"; done
```

**5,471 designs in 17 trees on Delta.** Design counts are from that command and are the
authoritative record of what ran — `slurm_run_outputs/timings/` is not, because the timing
trap (`536df6d`) landed 2026-11-24, after most of Phase 3, and holds only
`css_partial_seeds_generate_24776466.json`.

A run directory is not named after its config. `out_dir` is frequently overridden at submit
time, so the mapping below is the only reliable route from a tree back to the settings that
produced it. Where a row says *inferred*, read the resolved config in the output tree before
citing that run.

| Run tree (Delta) | n | Config in `CSS/configs/` | Mapping |
|---|---|---|---|
| `css_6hot_E165OE2_D166OD2_L204CD2_L206CD2_Q241NE2_Y246CE1` | 1000 | `css_6hot_E165OE2_D166OD2_L204CD2_L206CD2_Q241NE2_Y246CE1_generate.yaml` | `out_dir` matches |
| `css_wallphilic_E165OE2_D166OD2_H239CE1_Q241NE2` | 1000 | `css_wallphilic_E165OE2_D166OD2_H239CE1_Q241NE2_generate.yaml` | `out_dir` matches; complete, see Phase 3 footnote ¹ |
| `css_groove_E165OE2_L204CD2_L206CD2_Q241NE2` | **0** | `css_groove_E165OE2_L204CD2_L206CD2_Q241NE2_generate.yaml` | Ran on **Anvil** via `CSS/submit_generate_anvil.sh`. The Delta tree holds only chain CIFs carried over for clustering; the 1000 designs and their refolds are on Anvil |
| `css_vobarilizumab_1000_hotspotadd` | 1000 | `css_vobarilizumab_1000_hotspotadd_generate.yaml` | `out_dir` matches |
| `css_high` | 100 | `css_cdr123_L204CD2_L206CD2_Y246CE1_high_generate.yaml` | **`out_dir` overridden.** The config writes `runs/css_cdr123_L204CD2_L206CD2_Y246CE1_high`; the tree is `runs/css_high` |
| `css_partial_seeds` | 300 | `css_partial_seeds_generate.yaml` | `out_dir` matches. Round 1, all three seeds |
| `css_partial_groove_1000` | 1000 | `css_partial_seeds_generate.yaml` | **Same config**, `subset_to_examples=seed_groove_1p46` + `out_dir` override. Round 2 |
| `css_partial_groove_r2_1000` | 1000 | `css_partial_seeds_generate.yaml` | **Same config**, `subset_to_examples=seed_groove_r2_1p24` + `out_dir` override — *inferred from the directory name and the seed spec*. Round 3 |
| `smoke_batch_css_cdr123_L204CD2_L206CD2_Y246CE1_generate_24215451_0` | 12 | `css_cdr123_L204CD2_L206CD2_Y246CE1_generate.yaml` | `SMOKE=1`; dir name embeds `%A_%a` |
| `smoke_batch_css_cdr123_L204CD2_L206CD2_Y246CE1_hotspotadd_generate_24215453_0` | 12 | `css_cdr123_L204CD2_L206CD2_Y246CE1_hotspotadd_generate.yaml` | `SMOKE=1` |
| `smoke_batch_css_cdr123_L204CD2_L206CD2_Y246CE1_hotspotswap_generate_24215466_0` | 12 | `css_cdr123_L204CD2_L206CD2_Y246CE1_hotspotswap_generate.yaml` | `SMOKE=1` |
| `smoke_batch_css_partial_seeds_generate_24776466_0` | 9 | `css_partial_seeds_generate.yaml` | `SMOKE=1`; 3 replicates × 3 seeds |
| `submit_test` | 4 | `css_cdr123_L204CD2_L206CD2_Y246CE1_generate.yaml` | The launcher self-test from `CSS/submit_generate.sh`: `num_replicates=1 out_dir=$PWD/runs/submit_test` |
| `vhh_pilot`, `vhh_pilot2` | 8, 8 | — | Phase 1, repo example antigens (7AAH, 3CH4). No CSS config |
| `first` | 2 | — | Phase 1 smoke |
| `inference` | 4 | — | **Unidentified.** Default `out_dir`; provenance unknown |

Configs with **no** run tree on Delta:

| Config | Status |
|---|---|
| `css_cdr123_L204CD2_L206CD2_Y246CE1_generate.yaml` | Production arm never run — only the 12-design smoke and the 4-design `submit_test` above |
| `css_vobarilizumab_1000_generate.yaml` | Never run anywhere confirmed |
| `css_vobarilizumab_1000_hotspotswap_generate.yaml` | Not on Delta; unconfirmed on Anvil |
| `css_vobarilizumab_10000_generate.yaml` | Ran on **Anvil**, complete at 9,800 designs; see Phase 3 |
| `css_native_control_evaluate.yaml` | An **evaluate**, not a generate. Its trees (`runs/native_control{,_2,_3,_annotated}`) are not on Delta. **Resolved 2026-12-14: all four are on Anvil** — the "run elsewhere" was Anvil |
| `css_1g8pin_1G8_cdr123_L13-10-14_D166OD2_Q241NE2_Y246OH_generate.yaml` | Absolute `/net/scratch/dlsee/...` paths, not `${oc.env:PROJECT_ROOT}` — authored for a different environment and will not compose here as written |

### Anvil inventory

Taken **2026-12-14** from `ls -d runs/*/`. Sixteen entries, of which two are production arms.

| Run tree (Anvil) | What it is |
|---|---|
| `css_groove_E165OE2_L204CD2_L206CD2_Q241NE2` | **Production.** The groove arm, 1000 designs. Metrics *and* structures are here; Delta holds only the chain CIFs carried over for clustering |
| `css_vobarilizumab_10000` | **Production.** 9,800 designs — see Phase 3 |
| `css_high` | Duplicate of the Delta tree of the same name |
| `native_control{,_2,_3,_annotated}` | The four native-control evaluates. This is the "elsewhere" above |
| `smoke_20261118_{145742,160816,161549}` | Phase 2 CSS smokes, 12 designs each |
| `smoke_anvil_groove` | Unidentified. By name an Anvil throughput test of the groove config; not confirmed from its config |
| `vhh_pilot`, `vhh_pilot2`, `first` | Phase 1, repo example antigens — **not CSS**, so not comparable on `min_ipae_coi` |
| `submit_test` | Launcher self-test, 4 designs, `css_cdr123_L204CD2_L206CD2_Y246CE1_generate.yaml` |
| `pretrained` | **Not a run.** Holds `autoencoder/` only — the AE checkpoint cache, downloaded into `runs/` instead of `DATA_PATH` on 2026-11-21 |

A tree's name is not stable across clusters: the groove arm is `css_groove` on Delta and
`css_groove_E165OE2_L204CD2_L206CD2_Q241NE2` on Anvil. Pooling both would double-count it,
since `report_ipae.py` and `collect_passers.py` dedupe on `example_id` *within* a tree but
not across trees. Use the Anvil copy — it is the one with the structures.

---

## Read this before reading any number

`oracle_ppi.min_ipae_coi` is AF3's `chain_pair_pae_min` passed through unscaled
(`src/rfproteina/metrics/oracles/oracle_metric.py`, `_COI_INTERFACE_METRICS`): the **minimum
predicted aligned error between the two chains, in Ångströms**, saturating near 31.5.

That makes the scale, not the ranking, the thing to read:

| Range | What AF3 is saying |
|---|---|
| 15–25 Å | No predicted interface. The binder's position relative to the antigen is unconstrained. |
| 5–12 Å | Sparse transition region; few designs land here. |
| ≤ 5 Å | A confidently predicted interface. |
| ≤ 1.2 Å | The campaign's `min_ipae` pass criterion. |

Two consequences that invalidate how earlier revisions of this file read the data:

1. **The bulk is not "poor designs."** It is the no-interface floor. A distribution centred at
   20 Å contains no interface predictions at all, so comparing arm means over that bulk
   compares how much nothing each arm produced.
2. **The 1.2 Å gate sits near the floor of AF3's reported range**, well inside the conventional
   ≤5 Å confident-interface threshold. A pass rate of 0/1000 against it is consistent with a
   campaign that produced confident interfaces at a useful rate. It did — see Phase 3.

The distributions are close to bimodal for this reason: a no-interface bulk, a sparse valley,
and a small confident mode. Read the ≤5 Å fraction, not the mean.

---

## Phase 1 — Exploratory VHH pilots (repo example targets)

Repo example antigens, not CSS. Establishes that the pipeline runs end to end.

| Run | Target / framework | n | min_ipae_coi best / mean | Gates |
|---|---|---|---|---|
| `runs/first` | first binder smoke | 2 | no oracle metrics | — |
| `runs/vhh_pilot` | mzb1 (7AAH) + pmvk (3CH4) × 4 VHH frameworks | 8 | 3.36 / 10.12 | 0 pass |
| `runs/vhh_pilot2` | same, re-run | 8 | 1.79 / 10.48 | 0 pass |

---

## Phase 2 — CSS campaign, epitope L204.CD2 / L206.CD2 / Y246.CE1

Four repo VHH frameworks (caplacizumab, ozoralizumab, vobarilizumab, h-NbBCII10) against
the CSS target crop. Inputs built by `CSS/build_annotated_cifs.py`; configs in `CSS/configs/`.

### Smoke tests, 2026-11-18

`runs/smoke_20261118_145742`, `runs/smoke_20261118_160816`, `runs/smoke_20261118_161549`,
`runs/submit_test`. Staged 1-design (stage0) → 12-design (stage1) runs on medium /
front-loaded recycling, 180 trunk passes. 12 designs at 15.8–24.5 Å — i.e. entirely within
the no-interface bulk, which at n=12 is the expected outcome and not evidence of anything.

### High-recycling arm — `runs/css_high`

`CSS/configs/css_cdr123_L204CD2_L206CD2_Y246CE1_high_generate.yaml`: high / front-loaded,
300 trunk passes, 100 designs (25 per framework).

| Framework | iPAE mean ± sd | best | hotspot | apo/holo | apo pTM |
|---|---|---|---|---|---|
| vobarilizumab | **18.27 ± 2.78** | 12.09 | **15/25** | 9/25 | 66.8 |
| ozoralizumab | 20.28 ± 3.61 | **8.96** | 9/25 | 3/25 | 54.0 |
| h-NbBCII10 | 20.56 ± 3.43 | 15.17 | 14/25 | 10/25 | 70.8 |
| caplacizumab | 21.32 ± 2.75 | 15.10 | 11/25 | 17/25 | 71.0 |

Totals: 0/100 on `min_ipae` and `ppi`; 49/100 hotspots, 39/100 apo/holo. **0/100 under 5 Å** —
no confident interface in this arm. At the ~2–3% rate Phase 3 later measured, 100 designs
expect ~2, so this is a depth limit, not a framework verdict.

Framework choice is the one manipulation that has moved anything: vobarilizumab separates
from caplacizumab at t ≈ 3.9, which is why it was carried forward alone into the depth probes.
The 8.96 design is an ozoralizumab artefact — apo pTM 37, so its binder barely folds alone.

### Native positive control — BROKEN, do not cite as calibration

`runs/native_control`, `_2`, `_3`, and `runs/native_control_annotated`
(`CSS/configs/css_native_control_evaluate.yaml`, input from
`CSS/build_native_control_annotated.py`). The crystallographic 1G8 complex scored through
the campaign's own metric definitions.

| Run | min_ipae_coi | iptm_coi | plddt_coi | ptm_coi | apo plddt_coi | apo ptm_coi |
|---|---|---|---|---|---|---|
| unannotated, plain `oracle` | 16.56 | 13 | — | — | — | — |
| annotated, `oracle_ppi` + `oracle_apo` | 14.19 | 17 | **52.1** | 51 | **39.6** | 31 |

A crystallographic complex should refold at iptm ~80+ and pLDDT ~90. pLDDT 52 on the chain of
interest, and 39.6 apo, means AF3 never folded the binder chain — so it was never in a position
to dock it. **This run is a broken control, not a calibrated one**, and it says nothing about
whether the gate is reachable.

Earlier revisions of this file drew the opposite conclusion — that a known-good binder landing
inside the design distribution proved the gate miscalibrated. That reading is withdrawn. The
control never produced a folded binder, so it cannot bound what the gate can reach.

#### Diagnosed 2026-11-23: the input is correct; the oracle folds single-sequence

An earlier revision attributed this to the control *input* being wrong — chain mapping,
annotation, or the target crop. **That is withdrawn too.** The input
(`CSS/inputs/native_control/css_native_1G8_control.cif`) was checked against all three and is
correct:

- chain A is the 140-residue target crop carrying exactly the three template-arm hotspot
  atoms (L204 CD2, L206 CD2, Y246 CE1);
- chain H is 124 residues — the insertion-code merge that `721c8ab` guards against did **not**
  occur; the CIF postdates that fix — with the canonical VHH sequence
  `QVQLQESGGGLVQAGDSLRLSCAAS…WGQGTQVTVSSHHH`;
- `C_SEQ` is present on framework and absent on exactly 34 CDR residues, as intended;
  `chain_of_interest` resolved to `H_1`; all four criteria report `all_metrics_present = 1`;
- `hotspot_obedience = 1.0` — the native binder genuinely contacts all three conditioned
  atoms, which is the first thing a bad crop or chain mapping would break.

The defect is in the refolding oracle. Per-residue pLDDT, read from the B-factor column of
the two refolded CIFs:

| Refold | chain | mean pLDDT | profile |
|---|---|---|---|
| `oracle_ppi` | A (target) | 76.6 | mostly ordered |
| `oracle_ppi` | H (binder) | 52.7 | bad throughout |
| `oracle_apo` | H (binder) | 40.2 | **uniformly < 50 across the whole chain** |

A renumbering, masking or annotation bug gives a *localized* defect — framework fine, CDRs
garbage. This is global: the VHH framework scores no better than the loops, and the target
chain is itself depressed (a natural 140-residue domain with an MSA should reach ~90). That
is the signature of folding with **no MSA**, and the code confirms it:

- `msa_paths_by_chain_id: dict | None = None` — "`None` folds single-sequence"
  (`src/rfproteina/metrics/oracles/oracle_metric.py:56`);
- both `OracleJobInput` construction sites omit the field —
  `oracle_metric.py:500` and `src/rfproteina/metrics/utils/metrics_utils.py:494`;
- no MSA setting exists anywhere in `configs/` or `CSS/`.

The machinery in `af3_oracle.py:835` is real but unreachable from the production path; only
`tests/e2e/test_af3_structure_quality.py:284` populates it, by hand.

**Why this breaks the control specifically.** De novo designed binders are idealized sequences
that fold well single-sequence; natural antibody sequences do not. The asymmetry is visible in
this file's own numbers: Phase 2 designs score apo pTM 54–71, the crystallographic native
binder scores 31. The pipeline folds designs under conditions that flatter them and folds the
control under conditions it cannot survive.

**Consequence: rebuilding the CIF will not fix this.** Two routes that would:

1. Give the control an MSA. It travels as an `msa_paths_by_chain_id` CIF category, which
   `parse()` lands in `chain_info[chain]["msa_path"]` (`atomworks/io/_pipeline.py:252`) — but
   adding the category alone is not enough, because `metrics_utils.py:494` builds the job from
   the atom array and never reads `chain_info`. A small patch is needed to carry it through.
   The control would then be scored with *more* information than the designs, so it answers
   "can AF3 see this interface at all", not "is a design comparable to a real binder". Worth
   having if the write-up says which question it answered.
2. Use a de novo designed binder with a published structure as the control instead. Same
   single-sequence regime as the designs, so the comparison is like-for-like and no code
   change is needed. This is the cleaner fix.

**Confirm before acting on either:** fold chain H's sequence once *with* an MSA — ColabFold is
fine, it need not be this pipeline. ~90 where this run says 40 closes the diagnosis. Anything
else means something further is wrong with the oracle, and the priority list changes.

**This applies to every number in this file, not just the control.** All refolding in the
campaign is single-sequence, designs included. That is consistent across arms, so it does not
invalidate the between-arm comparisons or the ≤5 Å counts — but the oracle is weaker than its
reputation, which raises the value of measuring its re-score noise before spending compute on
any follow-up.

---

## Phase 3 — Epitope and hotspot-sampling arms (on Delta and Anvil, not synced here)

Design counts from `ls inference_samples | wc -l`; distributions from `CSS/report_ipae.py`.

| Arm | Epitope | Frameworks | Recycling | n | mean ± sd | min | ≤5 Å | ≤1.2 Å |
|---|---|---|---|---|---|---|---|---|
| `css_wallphilic_E165OE2_D166OD2_H239CE1_Q241NE2` | wall, 4 hotspots | 4 | medium/front_loaded | **1000**¹ | *not recomputed* | **1.695** | **19 (1.9%)** | 0 |
| `css_6hot_E165OE2_D166OD2_L204CD2_L206CD2_Q241NE2_Y246CE1` | 6 hotspots | 4 | medium/front_loaded | 1000 | 20.20 ± 4.49 | 1.78 | **26 (2.6%)** | 0 |
| `css_vobarilizumab_1000_hotspotadd` | L204/L206/Y246 + 2–3 drawn | 1 (voba) | high/front_loaded | 1000 | 18.99 ± 4.17 | 1.27 | **17 (1.7%)** | 0 |
| `css_groove_E165OE2_L204CD2_L206CD2_Q241NE2` | groove, 4 hotspots | —² | —² | 1000 | 20.25 ± 4.18 | 1.46 | **16 (1.6%)** | 0 |
| `css_vobarilizumab_10000` (Anvil) | — ³ | 1 (voba) | — ³ | **9,800** | *not transcribed* | **1.055** | **74 (0.76%)** | ≥1 ³ |

¹ **Complete at 1000, and recomputed 2026-12-14.** The min and ≤5 Å count in the row are over
all 1000. The **mean and sd have not been recomputed** and the 600-design figures (20.12 ± 4.40)
are therefore not quoted in the row; regenerate them with `CSS/report_ipae.py` before using them
anywhere.

² Run on Anvil via `CSS/submit_generate_anvil.sh`, not through `scripts/launch_generate.sh`.
Framework mix and recycling schedule are not transcribed here; read them off the run's config.

³ `css_vobarilizumab_10000` ran on Anvil and completed; see "Not run" below for the correction.
Its epitope, recycling schedule, mean and sd are not transcribed here — read them off
`CSS/configs/css_vobarilizumab_10000_generate.yaml` and recompute. The ≤1.2 Å cell is **≥1**
rather than a measured count: its minimum of 1.055 is below 1.2, so at least one design clears
that gate, but the exact count has not been taken. That matters because it contradicts the
claim made elsewhere in this file that no de novo design ever cleared 1.2.

**The headline, recomputed 2026-12-14: 152 designs across these five arms predict a confident
interface (≤5 Å)** — 6hot 26, hotspotadd 17, groove 16, wallphilic 19, `css_vobarilizumab_10000`
74. The earlier figure of 75–76 predated both the wallphilic backfill and any accounting of the
Anvil 10,000 arm.

Per-arm rates are 0.76–2.6%, in the neighbourhood of the ~1% published rate for
hotspot-conditioned binder design. The campaign produced leads; the 1.2 Å gate did not report
them.

**Scale bought the best design and the worst rate.** `css_vobarilizumab_10000` holds the
campaign's lowest iPAE at 1.055 — below groove's 1.46 and hotspotadd's 1.27, the two parents the
partial-diffusion rounds were seeded from — while passing at 0.76%, roughly a third of the rate
of the 1000-design arms. Ten times the draws found a better tail and a thinner one. Whether that
is a real difference in the arm or an artefact of comparing a 9,800-design rate against
1000-design rates is not settled here.

The mode is real and not a Gaussian tail. A normal(20.2, 4.49) at n=1000 has an expected minimum
of ~5.7; the observed minima are 1.27–1.78, and the histograms show a populated low cluster
separated from the bulk by a sparse valley.

### What did and did not move

- **Epitope: no effect.** wallphilic 20.12 ± 0.18 vs 6hot 20.20 ± 0.14 (SEs) — 0.08 apart, under
  half a standard error. Two different epitopes, one conditioning on six hotspots rather than
  four, giving superimposable distributions and the same ≤5 Å rate.
  *The wallphilic side of this comparison is the 600-design figure; recompute over 1000 before
  restating it. The conclusion is unlikely to move — the arms were already within half an SE —
  but the number quoted here is stale.*
- **Hotspot resampling: no effect.** `hotspotadd` (18.99, n=1000) against the matched
  `css_high` vobarilizumab slice (18.27 ± 2.78, n=25 — same epitope, framework and recycling)
  is **+0.72 ± 0.57, t = 1.27**: not significant, and the sign is *worse*. n=25 is sufficient
  here because the baseline SE is 0.57.
- **`hotspotadd`'s lower mean is framework composition, not sampling.** It is vobarilizumab-only
  against four-framework mixtures, and vobarilizumab already ran ~1.2 Å below the panel mean.

### Comparing arms: what is and is not valid

- **`min`, `max` and the best-N tables are n-dependent** and must not be compared across arms of
  different size. `hotspotadd`'s 1.27 against wallphilic's 1.70 is substantially 1000 draws
  against 600. When wallphilic's last tasks land its minimum will likely fall to ~1.3–1.5 from
  the extra draws alone; that is not an improvement.
  **Update 2026-12-10:** those tasks have landed — wallphilic is complete at 1000. The
  prediction above is now a testable one and should be checked when the arm is recomputed: a
  minimum arriving near 1.3–1.5 confirms that the earlier gap was sampling depth, not epitope.
  **Retracted 2026-12-14: the prediction failed.** Recomputed over all 1000, wallphilic's
  minimum is **1.695** — it moved 0.005 from the 600-design figure of 1.70, not the 0.2–0.4
  predicted. The ≤5 Å count rose 16 → 19, so the extra 400 designs did land and were scored;
  they simply produced nothing near the bottom of the distribution.
  So the gap to `hotspotadd`'s 1.27 is **not** sampling depth. The depth explanation was
  covering a real arm difference, and the dismissal of that gap as "not an improvement" no
  longer has support. What the difference *is* remains open: `hotspotadd` differs from
  wallphilic in epitope, framework count, recycling budget and sampling scheme at once, so this
  does not identify a cause — it only removes the one explanation that had been assumed.
  Treat the general caution as intact: minima **are** n-dependent, and this is one arm pair
  where the n-dependence turned out not to be what mattered.
- **Means, medians and threshold fractions are safe** at these n (SE 0.14–0.18).
- Only **wallphilic vs 6hot** is a clean two-arm comparison — same frameworks, recycling and
  reps, with epitope the single variable. `hotspotadd` differs from both in epitope, framework
  count, recycling budget *and* sampling scheme, so its row in a three-way table is not
  interpretable as a hotspot-sampling result.
- Hotspot *pass rates* are not comparable across the sampling arms at all: `hotspot_obedience`
  is a fraction over 3, 5–6 and 2–3 conditioned atoms respectively.

### Triage and structural clustering, 2026-11-23

All four arms pooled on Delta with `CSS/triage_and_cluster.py` (`f2d9aef`), cut at ≤5 Å and
clustered with foldseek `easy-cluster` (`--alignment-type 1`, structure only — sequence
invisible to the clustering). The groove arm's chain CIFs were carried over from Anvil and its
recorded paths rebased with `--remap`.

**76 designs at ≤5 Å**: 26 `6hot`, 17 `hotspotadd`, 16 `wallphilic`, 16 `groove`, plus one
`vhh_pilot2` carry-over dropped for having no chain-of-interest CIF. 75 clustered.

> **The clustering below was run over the set as it stood on 2026-11-23 and has not been
> redone.** That set is now superseded: wallphilic has since been backfilled to 1000 (16 → 19
> at ≤5 Å) and `css_vobarilizumab_10000` was never counted at all (74 at ≤5 Å). The current
> de novo set is 152, roughly double. The cluster counts and the TM-threshold conclusion below
> still describe what was clustered then; they do **not** describe the current set, and seed
> selections made from them rest on half the designs now available.

| TM threshold | clusters over 75 |
|---|---|
| 0.5 / 0.7 / 0.8 | 1 |
| 0.9 | 3 |
| 0.95 | **11** |
| 0.99 | 36 |

**The pipeline default of TM 0.5 is useless here, and so is anything below 0.9.** Every design
is a CDR graft onto a conserved VHH framework — roughly 110 of ~125 residues are identical by
construction — so whole-chain TM-score is dominated by the part that does not vary. TM 0.95 is
the working threshold; 11 clusters over 75 designs is the right granularity for seed selection.
TM 0.99 is sampling noise.

**The arms are not a proxy for structural diversity.** At TM 0.95 the clusters cut across them:
cluster 1 holds 15 `6hot` + 6 `groove` + 8 `wallphilic`, cluster 8 holds 6 + 5 + 3 of the same
three. Different hotspot sets are converging on the same CDR solutions, so one-winner-per-arm
would have handed partial diffusion the same answer three times. The exception is `hotspotadd`,
11 of whose 17 sit alone in cluster 0 — that is the vobarilizumab framework separating from the
caplacizumab and h-NbBCII10 grafts, i.e. scaffold diversity rather than a distinct binding mode.

Caveat on all of the above: foldseek saw the **binder chain only**. It says nothing about where
each design docks on CSS, so cluster identity is a claim about CDR conformation, not epitope.

#### Seeds for partial diffusion

Best clash-free design per cluster, ranked on `min_ipae_coi`:

| c95 | Arm | Design | iPAE | apo pTM | iptm | obedience | |
|---|---|---|---|---|---|---|---|
| 0 | `hotspotadd` | `css_VHH_vobarilizumab_cdr123_L204CD2_L206CD2_Y246CE1_rep5_job6` | 1.27 | 80 | 83 | 0.5 | **rejected** |
| 1 | `groove` | `css_VHH_caplacizumab_cdr123_E165OE2_L204CD2_L206CD2_Q241NE2_rep3_job5` | 1.46 | 88 | 83 | 1.0 | seed |
| 8 | `6hot` | `css_h-NbBCII10_cdr123_E165OE2_D166OD2_L204CD2_L206CD2_Q241NE2_Y246CE1_rep13_job1` | 1.785 | 88 | 77 | 1.0 | seed |

**The 1.27 was rejected on visual inspection: it binds on its side, through framework rather
than CDR contacts.** Its `hotspot_obedience` of 0.5 and apo pTM of 80 — weakest of the three on
both — said the same thing numerically before the structure was opened. Framework-mediated
binding is a specificity risk, since that surface is shared by every VHH in the panel; it is
the region partial diffusion has least freedom to improve; and a confident iPAE over it is the
signature of an AF3 pose that is sure without cause. Best iPAE of the three and still the worst
candidate — which is the argument for looking at structures rather than ranking on the oracle.

A third seed is still to be chosen: the next clash-free cluster representative with obedience
≥ 0.9, inspected before use. The two selected seeds carry two different parent frameworks
(caplacizumab, h-NbBCII10) and two different hotspot sets, so they are independent bets.

**Superseded 2026-11-24:** the collaborator reviewed the same 1.27 structure and judged its CDR
contact sufficient, so it was reinstated as the third seed rather than replaced. All three ran;
see Phase 4. The obedience of 0.5 is not disputed by either reading — judge its children against
that parent, not against the two obedience-1.0 seeds.

## Phase 4 — Partial diffusion

### Round 1: three seeds, 300 children (`css_partial_seeds`)

100 children per seed at `partial_trajectory_fraction_steps=0.4166666666666667` (the repo's
antibody tutorial value; schedule coordinate ~0.7, since the schedules are nonlinear).

Blowout rate -- the fraction of children with iPAE > 10, i.e. the corruption destroyed the
interface rather than perturbing it -- separates the seeds completely:

| Seed | median iPAE | min | blowout (>10) |
|---|---|---|---|
| `seed_groove_1p46` | 1.542 | 1.235 | 0.04 |
| `seed_voba_1p27` | 1.740 | 1.200 | 0.28 |
| `seed_6hot_1p785` | 17.377 | 1.610 | 0.79 |

That spread is the argument for keeping 0.4167 rather than lowering it: at this corruption
level the groove parent is barely perturbed while the 6hot parent is destroyed, so the
fraction is not too aggressive in general -- it is too aggressive *for that parent*. Groove
was scaled up; the other two were not.

### Round 2: groove at depth, 1000 children (`css_partial_groove_1000`)

`subset_to_examples=seed_groove_1p46`, same fraction, 20 array tasks.

| | |
|---|---|
| iPAE | min 1.160, q25 1.47, median 1.555, q75 1.68 |
| `min_ipae <= 1.2` | **2 / 1000 (0.2%)** |
| `<= 1.5` (repo `ppi`) | 351 / 1000 |
| `<= 2.0` (repo `antibody`) | 932 / 1000 |
| blowout (>10) | 36 / 1000, matching round 1's 0.04 |
| `apo_holo_consistency` | **932 / 1000 (93.2%)**; median apo RMSD 0.497 A, CDR 0.780 A |

**The apo/holo question is answered.** It was the criterion that disqualified Anvil's design
471 (8.09 / 12.63 A, apo pLDDT 55) and the one partial diffusion visibly fixed in the smoke
(groove 3/3). At n=1000 the groove parent transmits its fold to 93% of its children. This is
no longer a limiting criterion and does not need re-checking on groove descendants.

**Two findings that do limit the campaign:**

1. *iPAE and hotspot obedience trade off.* The run's two iPAE passers (1.160, 1.190) both
   reach the gate at obedience 0.75 -- by dropping a hotspot. The best iPAE at full obedience
   is 1.240. **Zero designs pass `min_ipae` + `hotspot_adherence` + `apo_holo_consistency`
   together**, even though each criterion in isolation looks healthy (2, ~500 and 932
   respectively). Reading the three pass columns separately hides this; intersect them.
2. *Depth is close to exhausted.* Round 1 gave groove 100 children with a minimum of 1.235;
   10x the sampling moved it to 1.160. A further 10x plausibly reaches ~1.09, at ten times
   the cost, and says nothing about whether those children keep their hotspots. The left tail
   is thin because it is thin.

So the next move is not more sampling at this seed. It is a new seed: `seed_groove_r2_1p24`
(`seed_groove_1p46_48_job10`), the best full-obedience child, added to
`CSS/inputs/partial_seeds_spec.yaml`. Improving iPAE from a backbone that already satisfies
the hotspot constraint is a different search from improving it in general, which is what the
anticorrelation above says this run was actually doing.

Caveat carried forward from item 3 of the through-line: `min_ipae <= 1.2` still has no
justification as a *pass* threshold, and it is 0.3 below the repo's own `ppi` standard. The
0.2% rate is partly a statement about the gate, not only about the designs.

### Round 3: the round-2 seed at depth, 1000 children (`css_partial_groove_r2_1000`)

**Recorded 2026-12-10 from the Delta output tree; no results are transcribed here yet.**

`runs/css_partial_groove_r2_1000` holds **1000 designs** on Delta. By name and size it is
`seed_groove_r2_1p24` — the best full-obedience child of round 2, added to
`CSS/inputs/partial_seeds_spec.yaml` on 2026-11-29 — run at the same 0.4167 fraction, i.e. the
"next move" the round-2 section above argues for. That is an inference from the directory name
and the seed spec, not from the run's own config: **confirm `subset_to_examples` and the
fraction by reading the resolved config in the output tree before citing this run.**

**iPAE computed 2026-12-14** with `CSS/report_ipae.py`:

| | round 2 (`seed_groove_1p46`) | round 3 (`seed_groove_r2_1p24`) |
|---|---|---|
| n | 1000 | 1000 |
| min | 1.160 | **1.125** |
| median | 1.555 | **1.440** |
| `<= 1.2` | 2 (0.2%) | **18 (1.8%)** |

**Reseeding moved the arm.** From the same 1000 draws at the same corruption fraction, round 3
produced nine times as many designs under 1.2, and its median fell 0.115. That is the clearest
single-variable result in the campaign: the two rounds differ only in which parent was re-noised,
and the round-2 child outperformed its own parent as a seed.

Two cautions on reading it. The 18 are **siblings off one seed**, so they are near-identical
structurally and should not be counted as 18 independent leads; cluster before treating them as
distinct. And 1.2 sits essentially at this arm's minimum of 1.125, so the count is extremely
sensitive to the gate — a threshold of 1.3 would return a very different number.

Still open, and **not** answered by the iPAE alone — these need the obedience and apo/holo
metrics, which have not been computed for this arm:

- does seeding from a full-obedience parent break the iPAE/obedience anticorrelation that
  round 2 found, i.e. are there now children passing `min_ipae` **and** `hotspot_adherence`
  **and** `apo_holo_consistency` together?
- does the blowout rate stay near round 2's 0.036 at a third generation of corruption?

Judge its children against the 1.240 / obedience 1.0 parent, not against the 1.46 grandparent
or the round-2 distribution.

### Round 1 revisited: the voba seed was the better of the two, and was not scaled

Round 1's per-seed table above gives `seed_voba_1p27` a minimum of **1.200** against
`seed_groove_1p46`'s **1.235**, from 100 children each. Groove was scaled to 1000 and voba was
not — the decision was made on blowout rate (0.04 vs 0.28), not on the minimum, where voba was
ahead.

A 28% blowout says 0.4167 is too aggressive *for that parent*, which is an argument for
re-running it at a lower fraction rather than for abandoning the line. Against that: the 1.27
parent was rejected on visual inspection for binding through framework rather than CDR (see
Phase 3 triage), and its children may inherit the pose. Both points are unresolved.

**Unverified:** the single `css_partial_seeds` design at ≤1.2 is almost certainly a
`seed_voba_1p27` child, since 1.200 is that seed's minimum and the other two seeds' minima are
1.235 and 1.610. This has **not** been confirmed by splitting the arm by seed. Do that before
relying on it — directory- and name-level inference is what hid the groove arm until
2026-11-23.

---

### Not run

| Config | Status |
|---|---|
| `css_cdr123_..._hotspotadd / _hotspotswap` | **Corrected 2026-12-10: both were submitted, as 12-design smokes** — `runs/smoke_batch_css_cdr123_L204CD2_L206CD2_Y246CE1_hotspotadd_generate_24215453_0` and `..._hotspotswap_generate_24215466_0` on Delta. Neither was scaled to production; 400 designs each if wanted. The earlier "never submitted" was inferred from a laptop that holds no Phase 3 output trees at all, which is the same bad inference that hid the groove arm until 2026-11-23. |
| `css_vobarilizumab_1000_generate` (fixed baseline) | Not on Delta. The matched 25-design comparison above stands in for the bulk question; a 1000-design version would only add tail resolution. |
| `css_vobarilizumab_1000_hotspotswap` | Not on Delta. Unconfirmed elsewhere — the listing that established this covered one cluster only. |
| `css_vobarilizumab_10000_generate` | **Corrected 2026-12-14: it ran, on Anvil, and completed at 9,800 designs.** Promoted to the Phase 3 table above, where it is the largest arm, holds the campaign's best design at 1.055, and has the campaign's lowest pass rate at 0.76%. The earlier "running off-Delta; may not complete" was written from a Delta-only listing. |
| `css_groove_E165OE2_L204CD2_L206CD2_Q241NE2` | **Resolved 2026-11-23: it ran, on Anvil, to 1000 designs.** Promoted to the Phase 3 table above. Note that `runs/css_groove_.../inference_samples` **on Delta holds 0 designs** — only the chain-of-interest CIFs carried over for clustering. The designs and refolds live on Anvil alone. |

---

## Phase 5 — Mol-1 rerank of the passing set (2026-12-14)

Reranking the designs that passed the AF3 gate with **Mol-1** (Molence Bio, arXiv 2612.08103,
Apache-2.0), to see whether a second cofolding model reorders the AF3 ranking or reproduces it.
No oracle integration: Mol-1 runs outside the RFD4 pipeline and its scores are joined back by
`(run, example_id)`.

**The pass set is two populations under two gates**, because no single threshold separates them.
The partial-diffusion arms' *medians* already sit below any usable de novo gate — tightening
5.0 → 2.0 retains 17% of de novo but 97% of partial-diffusion — so one gate would have produced
a set that was effectively all partials.

| Population | Gate | n |
|---|---|---|
| De novo — 6hot, hotspotadd, groove, wallphilic, `css_vobarilizumab_10000` | `min_ipae_coi <= 5.0` | 152 |
| Partial diffusion — `partial_groove_1000`, `partial_groove_r2_1000`, `partial_seeds` | `<= 1.2` | 21 |
| **Total** | | **173** |

1.2 is not arbitrary: it is the campaign's original gate (`DEFAULT_GATE` in
`CSS/report_ipae.py`). The partial rounds are the first designs in the campaign to meet the bar
originally set. 18 of the 21 come from `css_partial_groove_r2_1000` alone.

**Consequence of the split:** the two populations are **not** comparable to each other on Mol-1
score, since they differ in gate as well as in origin. The set supports "which designs should be
ordered", not "did partial diffusion beat de novo". The latter needs a matched gate on both.

### Collection

Designs were split across both clusters, so `CSS/collect_passers.py` (added 2026-12-14) copies
each passer's recorded artifacts into one tree per cluster, preserving source layout so
`CSS/triage_and_cluster.py --remap` still works. Delta contributed 83 (62 de novo, 21 partial),
Anvil 90 (groove 16, `css_vobarilizumab_10000` 74). Anvil's tree was carried over by git on a
throwaway branch — 34.9 MB — and the branch deleted afterwards.

**`example_id` is unique within a run and nowhere else.** Pooling the manifests turned up
`css_VHH_vobarilizumab_cdr123_L204CD2_L206CD2_Y246CE1_rep7_job7` in **both**
`css_vobarilizumab_10000` and `css_vobarilizumab_1000_hotspotadd` — two different designs, the
same id, because an id is the input name plus `_rep<N>_job<M>`. Every join involving these
designs must key on `(run, example_id)`. A join on `example_id` alone silently merges them and
gives one design the other's score. `collect_passers.py` lays out by source path, which includes
the run directory, so the two files did not collide on disk; a flattened layout would have had
one overwrite the other with no error.

### Rerank

`CSS/mol1_rerank.py` (added 2026-12-14) has two stages. `prepare` converts each design's own
complex through `mol json` — not a sequence reconstruction, so binder and target cannot be
mispaired — renames each job `<run>__<example_id>`, and verifies all 173 share one target chain.
`collect` reads Mol-1's confidence JSONs back and records **every scalar** as a column rather
than depending on guessed field names, so the choice of primary metric stays open.

Target construct: the **crop**, the same one AF3 scored (140 residues), so the two rankings are
over the same complex. Binders are 124-residue VHHs; 264 tokens total, well within default
memory settings.

**The binders are VHH frameworks with designed CDRs, not de novo sequences**, so each has a real
and fairly deep MSA — and the four frameworks differ in depth. Running without MSAs therefore
removes different amounts of signal from different designs, which would inject a
framework-correlated artefact into the ranking. MSAs are searched once for all unique chains
from a login node; the framework is recorded as a column so a ranking can be checked for
tracking framework rather than design quality.

Delta environment: Mol-1 in its own uv venv on Python 3.12, `LAYERNORM_TYPE=torch` (the fused
LayerNorm extension will not build for sm80 against torch 2.13+cu130), `MOL_ROOT_DIR` on
`/work/hdd`. Do **not** load `cray-python` in Mol-1 jobs: it sets `PYTHONPATH` to its install
prefix, which breaks any venv built on another interpreter.

**Nothing has been run yet.** No Mol-1 prediction has been made on campaign designs, so the
confidence-JSON field names, the `full_data` PAE layout and the `msa_index.json` shape are all
still unverified. Run one job and `collect` it before the full sweep.

---

## Through-line

The campaign produced 75 designs with confidently predicted interfaces, at 1.6–2.7% per arm,
and none of them was visible through the `min_ipae ≤ 1.2` gate the campaign reported on.
**Superseded 2026-12-14: the count is 152 at ≤5 Å across five arms, at 0.76–2.6%** (the
wallphilic backfill plus the previously unaccounted Anvil 10,000 arm). The second clause also
no longer holds in full: `css_vobarilizumab_10000`'s best design is 1.055, below 1.2.

Neither epitope choice nor hotspot resampling moved that rate. Framework choice is still the
only manipulation with a measurable effect. Depth is what surfaced the mode: it is invisible at
n=100 and clear at n=600–1000, which was the depth probes' purpose, and it is already answered
without the 10k.

Open, in priority order:

1. **Choose the third partial-diffusion seed.** Triage and clustering are done (see Phase 3);
   two of three seeds are selected and the 1.27 was rejected on inspection. The earlier claim
   here that *no design passes every gate* is withdrawn: the groove 1.46 passes `ppi`,
   `antibody` and `hotspot_adherence` together, failing only the campaign's own
   `min_ipae ≤ 1.2`. Inspect any replacement before committing compute to it.
2. **Anchor the metric with a control that can survive the oracle.** Not a CIF rebuild — the
   input is correct and the oracle folds single-sequence (see the Phase 2 control section).
   Confirm with one MSA fold of chain H, then either wire MSA through to the control or adopt
   a de novo binder with a published structure as the like-for-like control.
3. **Re-set the reporting threshold.** ≤5 Å is the defensible confident-interface cut; 1.2 Å
   as a *pass* criterion needs justification it has never had.
4. ~~Backfill wallphilic's four missing array tasks~~ — **done**; the arm is complete at 1000,
   and its min and ≤5 Å count are recomputed. Its **mean and sd are still the 600-design
   figures** and remain to be regenerated.
5. ~~Analyse `css_partial_groove_r2_1000`~~ — **iPAE done** (min 1.125, 18 at ≤1.2, nine times
   round 2). Its **obedience and apo/holo metrics have not been computed**, so the question the
   arm exists to answer is still open. Its config is still unconfirmed from the output tree.
6. **Split `css_partial_seeds` by seed** to confirm that its one ≤1.2 design is a
   `seed_voba_1p27` child, and decide whether to re-run that seed at a lower corruption
   fraction — it had the better minimum of the two scaled candidates and was dropped on blowout
   rate alone.
7. **Count `css_vobarilizumab_10000` at ≤1.2.** Its minimum of 1.055 is below the gate, so the
   long-standing "no de novo design ever cleared 1.2" claim is false; by how much is unknown.
8. **Verify Mol-1 on one job** before the 173-design sweep — field names, PAE layout and MSA
   index shape are all unconfirmed (see Phase 5).

These are AF3-confidence leads. In-silico interface confidence is an optimistic signal and
routinely survives into designs that fail experimentally — worth ordering, not worth promising.
