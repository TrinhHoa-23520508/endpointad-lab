# DATA_GUIDE – Downloading data and building the benchmark (`pipeline.data`)

For whoever runs the data pipeline (FR-DAT-001..011). Steps marked **[MAN]** can only be done by a human (accepting licenses, creating tokens, reviews); AI/scripts do not do them.

Output contract: `docs/contracts/PROCESSED_DATA_CONTRACT.md`. Source code: `pipeline/data/`. Config: `configs/bench.yaml` (validated against `configs/schema/bench.schema.json`).

## 0. Two ways to run

> Automatic download of all 3 sources: `python scripts/fetch_datasets.py` (or `scripts\ead.ps1 fetch-data`; on Colab: the notebook
> `pipeline/notebooks/EndpointAD_full_pipeline.ipynb`). Guide for team members: `TEAM_SETUP_TRAINING_GUIDE.md`.
> Sections §2–§4 below describe the manual way and how the loaders handle each source.

| Mode | Command | When |
|---|---|---|
| Synthetic data | `.venv/Scripts/python.exe -m pipeline.data synth --out data/processed --seed 42` | Demo, CI, before the datasets are downloaded. Takes about 10–40 seconds, needs no network or ANON_KEY |
| Real data | `.venv/Scripts/python.exe -m pipeline.data build --config configs/bench.yaml` | After completing steps §1–§4 |

Both commands write to the same `data/processed/` under the same contract. Synthetic data has `bench_stats.json.synthetic = true` and the datasheet says "SYNTHETIC DEMO DATA". Artifacts built from it must have `manifest.synthetic = true`.

## 1. Common preparation

1. Install the pipeline.data dependencies. The `python-evtx` package reads `.evtx` files:
   ```
   .venv/Scripts/python.exe -m pip install -r pipeline/requirements-data.txt
   ```
2. **[MAN]** Put the anonymization key in `.env`, or set an environment variable before running:
   ```
   # PowerShell
   $env:ANON_KEY = "<secret string held by the team lead>"
   # Git Bash
   export ANON_KEY="<secret string>"
   ```
   Without `ANON_KEY` the command stops with `CONFIG_INVALID`. Keep the key fixed across runs so `host_id`/`user` stay stable. Never commit the key (BR-13).
3. Folder layout: `data/` is in `.gitignore` and is never committed (BR-02).
   ```
   data/raw/
     beth/          labelled_training_data.csv, labelled_validation_data.csv, labelled_testing_data.csv
     lmd2023/       exactly ONE csv: LMD-2023_1.75M_Labelled.csv
     evtx_attack/   clone of EVTX-ATTACK-SAMPLES (keep the folder tree as is)
     atlasv2/       (only if TBD-01 chooses ATLASv2)
     CHECKSUMS.txt  (optional) lines "sha256  path_relative_to_data/raw"
   ```

## 2. BETH (track L, scenario T2) – FR-DAT-001

1. **[MAN]** Log in to Kaggle and accept the terms of the dataset `katehighnam/beth-dataset`. Create an API token (Settings → API → Create New Token), then put `kaggle.json` in `%USERPROFILE%\.kaggle\` (Windows) or `~/.kaggle/` – or set `KAGGLE_USERNAME` + `KAGGLE_KEY`.
2. Download and extract:
   ```
   .venv/Scripts/python.exe -m pip install kaggle
   kaggle datasets download -d katehighnam/beth-dataset -p data/raw/beth --unzip
   ```
3. Keep only the 3 `labelled_*_data.csv` files in `data/raw/beth/`. The DNS and unlabelled files can be deleted.
4. The files must contain the columns: `timestamp, processId, threadId, parentProcessId, userId, mountNamespace, processName, hostName, eventId, eventName, stackAddresses, argsNum, returnValue, args, sus, evil`. Missing columns stop with `DATA_SCHEMA_MISMATCH`.

How the pipeline handles BETH:
- Original split by file: training → train, validation → val, testing → test. This split is by host.
- `label = evil`; `label_class` ∈ benign/sus/evil.
- `ts = anchor_utc + timestamp` (relative seconds). `anchor_utc` comes from `configs/bench.yaml` and is only a conventional anchor, recorded in the datasheet.
- Original IDs are dropped. Instead the pipeline keeps the flags `beth_pid_le2`, `beth_ppid_le2`, `beth_uid_lt1000`, `beth_mnt_host`.
- Train and val contain no `evil`, so the supervised models (rf/xgb/lstm_sup) on T2 get N/A `NO_POSITIVE_IN_TRAIN` (TBD-06).

## 3. LMD-2023 (track W, scenario T1) – FR-DAT-002

1. **[MAN]** Read the terms of use in the author's repo: <https://github.com/ChristosSmiliotopoulos/Lateral-Movement-Dataset--LMD_Collections>.
   The repo **states no license** – say so in the datasheet/report; use for academic purposes only, do not redistribute.
2. Download (checked 2026-12-01): the GitHub repo only contains a notice; the data moved to Google Drive
   <https://drive.google.com/drive/folders/1PkJiGpD0Kn1rV8GC9m2b_eWvqQTSa1eH> → `LMD-2023/LMD-2023.rar` (~345 MB, id
   `1ApiVzhAYv1ARRoCzDOIR6UhTjqn7lKh6`). This RAR contains 3 nested RARs (1.75M / 1.87M / 2.3M Elements). The SRS uses the **1.75M** version:
   `LMD-2023 [1.75M Elements] Checked/Labelled LMD-2023/LMD-2023 [1.75M Elements][Labelled]checked.csv` (1.07 GB,
   1,752,836 rows, 93 columns). Put **only this file** into `data/raw/lmd2023/` (the glob `**/*.csv` reads every CSV – the
   "Labelled Subsets" are duplicates). `scripts/fetch_datasets.py` does exactly this.
   Properties of the real file: numeric labels `0/1/2` = Normal/EoRS/EoHT; `SystemTime` is a full timestamp while `UtcTime` is only "mm:ss.f" (the loader picks
   the column with full date-times); fields that do not belong to the event type are filled with `"0"`/`"-"` (the loader treats them as empty); attacks are concentrated in the last 2 days.
3. Loader assumptions (`pipeline/data/lmd.py`):
   - Reads every `*.csv` matching the glob `track_w.files` (default `**/*.csv`).
   - Column names are accepted in many variants: case, spaces, `_`, and the prefixes `EventData.` / `System.`. E.g. `EventID`/`Event ID`/`event_id`, `UtcTime`/`SystemTime`/`TimeCreated`, `Computer`/`hostname`. EventID, a time column and Computer are required.
   - The label column is one of: `Label`, `Labels`, `Class`, `Category`, `AttackType`, `Tag`. Numeric codes 0/1/2 map to Normal/EoRS/EoHT; text containing "eors" → EoRS, "eoht" → EoHT, "normal"/"benign" → Normal. Other values are dropped and counted in `rejected_rows.unknown_label`.
   - Normal → 0; EoRS/EoHT → 1. `attack_technique` follows the original label: EoRS → T1210, EoHT → T1550.002 (source `lmd_label`).
   - The datasheet compares counts with the published numbers (Normal 1,611,637; EoRS 110,746; EoHT 30,507, tolerance ±1%) and states "match" or "MISMATCH – needs explanation". The real file gives 1,611,619 / 110,710 / 30,507 (match).
4. If the real column names differ from these variants, the command stops with `DATA_SCHEMA_MISMATCH` and prints the column list. Add an alias to `CANONICAL_ALIASES` (`pipeline/data/sysmon.py`) or `LABEL_ALIASES` (`lmd.py`) and rerun.

Split (FR-DAT-007): chronological 60/20/20 over the whole of track W. If a split has less than 1% of all positives, the pipeline switches to `time_blocks`: 10 consecutive blocks, 6/2/2 blocks, choosing the assignment that maximizes the smallest positive share across splits. If that still fails and `track_w.split_fallback: interleaved_blocks` is set (default in `configs/bench.yaml`), the pipeline uses a 3rd fallback: `split_blocks` (100) consecutive blocks, where blocks with positives and negative-only blocks are each assigned using a repeating 6/2/2 pattern. **The real LMD-2023 needs this step** (both earlier methods give SPLIT_INFEASIBLE; real result: train 1,051,699 / 71,103 positives, val 350,568 / 35,057, test 350,569 / 35,057). This deviates from the SRS, is recorded in `split_report.json → deviation`, and awaits MAN-REV-006. Set `split_fallback: none` to stop with `SPLIT_INFEASIBLE` as the SRS specifies.

## 4. EVTX-ATTACK-SAMPLES (source of T3 injection) – FR-DAT-003, FR-DAT-009

1. Clone the repo:
   ```
   git clone --depth 1 https://github.com/sbousseaden/EVTX-ATTACK-SAMPLES data/raw/evtx_attack
   ```
   **[MAN]** Read the repo's LICENSE (GPL-3.0).
2. **[MAN – TBD-03 / MAN-REV-003]** Review `configs/evtx_technique_map.csv`. This file is a **draft, not reviewed**. On 2026-12-01 every path was checked against the real repo and read successfully (5 enabled techniques: T1003.001, T1218.011, T1547.001, T1112, T1047 → 90 injected events with repeats=3).
   - Each row has `sample_file` (path relative to `data/raw/evtx_attack/`), `technique_id`, `include` (yes/no), `status`, `reviewed_by`.
   - Choose 4–6 techniques that are **not** in LMD-2023. Do not choose T1210, T1550.002, T1550.003: if chosen they are dropped with `INJECTION_TECHNIQUE_SEEN`; if every technique is dropped the command stops.
   - Only the reviewer fills in `reviewed_by`.
3. How the pipeline handles EVTX samples:
   - Keeps only the `Microsoft-Windows-Sysmon/Operational` channel and Event IDs that occur in track W.
   - Broken or missing files are skipped and their names logged and written to the datasheet. If no sample can be read the command stops with `DATA_SOURCE_MISSING`.
   - Injection (FR-DAT-009): each sample is injected `repeats` times (default 3) into the test period of track W, on a test host chosen randomly by seed. Can be restricted with `inject.hosts`.
   - The start time is taken from a real event of that host to preserve the daily rhythm. Relative spacing between the sample's events is preserved.
   - `user` is replaced by the host's main user in test.
   - Every injected event has `label = 1`, `label_source = injected`, `split = test`, `scenario = T3`.
   - `source_file` has the form `<sample>#rep<k>`, so each repetition gets its own event_uid.

## 5. ATLASv2 (TBD-01 fallback)

Only used if the team decides to drop LMD-2023 (MAN-DATA-002/003). The loader is **not implemented**: `track_w.source: atlasv2` stops with `CONFIG_INVALID` and a clear message. To implement:
1. **[MAN]** Download ATLASv2 from the authors' release page (see the ATLASv2 paper) and put the Sysmon logs of scenario s1 into `data/raw/atlasv2/`.
2. Implement `pipeline/data/atlasv2.py`: read Sysmon logs via `map_sysmon`, label events in the s1 attack window as 1, `source_dataset = "atlasv2"`. Keep the output contract unchanged.

## 6. Running the build and checking checksums

```
# (optional) create CHECKSUMS.txt the first time after downloading – Git Bash (fetch_datasets.py does this automatically):
cd data/raw && find beth lmd2023 -type f -name "*.csv" -exec sha256sum {} \; > CHECKSUMS.txt && cd ../..
# run
.venv/Scripts/python.exe -m pipeline.data build --config configs/bench.yaml
```

- If `checksums` is set, every listed file must exist and match its SHA-256. Missing or mismatching files stop with `DATA_SOURCE_MISSING`.
- `bench/data_sha256.json` records the combined hash per source: `{lmd2023, beth, evtx_attack}`. This is copied into `manifest.data_sha256`.
- The command writes to a temporary folder and then atomically renames it to `data/processed/`. If it fails midway, the old output is kept.
- Same data, same ANON_KEY and same seed → same result.
- Measured: the full LMD-2023 + real EVTX build takes ~90 seconds on a 16-thread laptop.

## 7. Outputs

| File | Content | Estimated size (real / synthetic) |
|---|---|---|
| `track_W.parquet` | LMD-2023 events (`scenario=T1`, split train/val/test) | ~1.75 million rows, ~80–150 MB / 60k rows, ~3.6 MB |
| `track_L.parquet` | BETH events (`scenario=T2`, original split) | ~1.14 million rows, ~60–100 MB / 40k rows, ~2.5 MB |
| `injected_T3.parquet` | Injected events (`scenario=T3`) | 90 rows with the current map / 291 rows |
| `bench/bench_stats.json` | Events, positives, hosts, time ranges per source and split; label classes; event_category; duplicate rate; dropped records | |
| `bench/leakage_report.json` | Checks: split_disjoint, event_uid_unique, injected_only_in_test, injection_technique_unseen, adversarial_auc (PASS ≤ 0.75 < WARN ≤ 0.90 < FAIL); `reviewed_by: null` | |
| `bench/split_report.json` | `T1` (`time_60_20_20`, `time_blocks_10_6_2_2` or `interleaved_blocks_100_6_2_2` + boundaries), `T2` (`original_by_host` + hosts) | |
| `bench/datasheet.md` | Sources, URLs, licenses, checksums, numbers, split policy, leakage, ATT&CK, limitations | |
| `bench/attack_library.json` | Sample attack chains (offset_ms, no host/ts) for FR-RPL-002 | |
| `bench/attack_catalog.json` | Technique catalog (id, name, tactic, URL) | |
| `bench/data_sha256.json` | Data hashes per source | |

Parquet columns: per ARTIFACT_CONTRACT §5, plus `source_file`, `row_id`, `dup_in_train` (FR-DAT-008, True only on test rows duplicating train), and the 4 `beth_*` flags (track L only).

T3 events at evaluation time = `track_W[split=test]` (relabelled `scenario=T3`) ∪ `injected_T3`.

Outside the scope of `pipeline.data` under the current contract: the FR-DAT-006 windows (`windows.parquet`). `pipeline.models` builds them itself from the processed parquet.

## 8. Troubleshooting by error code

Each error code has its own non-zero exit code, and no error overwrites the previous output.

| Code (exit) | Common cause | Fix |
|---|---|---|
| `CONFIG_INVALID` (2) | Missing `ANON_KEY`; `bench.yaml` does not match the schema (seed ∉ {13, 42, 2026}, split ratios do not sum to 1); `python-evtx` missing; `evtx_technique_map.csv` missing columns or containing an unknown technique; `atlasv2` chosen while its loader is not implemented | Read the "How to fix" line in the log; fix `.env`/YAML; install `pipeline/requirements-data.txt` |
| `DATA_SOURCE_MISSING` (3) | Missing file in `data/raw/<source>/`; checksum mismatch; no EVTX sample readable | Re-download per §2–§4 (MAN-DATA); check the paths in the mapping table |
| `DATA_SCHEMA_MISMATCH` (4) | CSV missing required columns or with unknown column names; LMD label column not found; required field empty after mapping | Look at the printed column list; add aliases (§3.4) |
| `SPLIT_INFEASIBLE` (5) | Track W has no positives, or positives are concentrated in one time period and `split_fallback: none` | Check labels; enable `interleaved_blocks`; await MAN-REV-006 |
| `INJECTION_TECHNIQUE_SEEN` (6) | Every injected technique already appears in train/val (e.g. only T1210 chosen) | Choose other techniques in the mapping table (TBD-03) |

Warnings that do not stop the command:
- Skipped EVTX samples: names written to the log and datasheet.
- `adversarial_auc` = WARN/FAIL: per the SRS, mitigate by aligning field formats and re-timing, then rerun. If still FAIL then `leakage_flag = true` and await MAN-REV-005. On the real data (2026-12-01) the verdict is FAIL (AUC ≈ 0.996, top features: null user, time gap to the previous event on the same host, field lengths) – the injected EVTX samples differ from the LMD background in structure.
- LMD counts off by more than 1%: must be explained in the report.

## 9. What the synthetic data (`synth`) simulates

- **Track W**: simulated Sysmon on 8 hosts (6 workstations, 1 file server, 1 admin machine) over 3 days, about 60k events.
  - About 3% positives: 170 lateral-movement chains. EoRS includes psexec, wmic process call create, sc create; EoHT includes impacket-style wmiexec/smbexec.
  - Benign-looking events are interleaved in the chains (svchost DNS, conhost, image load).
  - Legitimate admin activity that resembles attacks (PsExec/wmic/Invoke-Command from ADM-01, PSEXESVC on the server, svchost/MsMpEng accessing lsass, OneDrive writing a Run key) provides hard negatives.
- **Track L**: BETH-style eBPF on 9 hosts (5 train, 2 val, 2 test), 40k events. Train and val have no `evil`. Test has an attacker SSH session: wget/chmod/miner/pool connection.
- **T3**: 12 synthetic samples of 6 techniques (T1003.001, T1059.001, T1547.001, T1218.011, T1021.002, T1112), each injected 3 times, 291 events in total.
- Quick checks during development (not official results):
  - RF on T1 test: F1 ≈ 0.73, AUC ≈ 0.97.
  - IsolationForest on rarity features: AUC ≈ 0.83 (T1) and 0.88 (T2).
  - Supervised models almost entirely miss the unseen T3 techniques, which is the purpose of scenario T3.
  - Leakage: AUC 0.83, verdict WARN.
- Raw records pass through the same mappers as real data (`map_sysmon`, `map_beth`). The anonymization key is fixed to `demo`.

## 10. Tests

```
.venv/Scripts/python.exe -m pytest pipeline/tests/data -q
.venv/Scripts/ruff.exe check pipeline/data pipeline/common pipeline/tests/data
```

Tests only use synthetic fixtures and never read `data/raw`. Test groups:
- Integrity: `test_split_disjoint`, `test_injected_only_in_test`.
- BETH/LMD/EVTX loaders, including the real LMD-2023 formats (`test_real_data_formats.py`: numeric labels, two time columns, interleaved_blocks).
- Sysmon mapping (Table 77), HMAC anonymization, event_uid formula.
- Splitting and the `time_blocks` fallback, injection and `INJECTION_TECHNIQUE_SEEN`.
- ATT&CK rules.
- Atomic writes, end-to-end build (with simulated EVTX), and each error code.
