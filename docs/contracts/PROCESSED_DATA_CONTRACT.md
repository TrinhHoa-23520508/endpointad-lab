# Processed data contract (`pipeline.data` → `pipeline.models`)

Producer: `python -m pipeline.data build --config configs/bench.yaml` (real data) or `python -m pipeline.data synth --out data/processed --seed 42` (synthetic data for demo/CI).
Consumer: `python -m pipeline.models run --config configs/exp.yaml`.

Directory `data/processed/` (never committed):

| File | Content |
|---|---|
| `track_W.parquet` | All track W events (LMD-2023, ATLASv2 or synthetic) with `split` ∈ train/val/test, `scenario = T1` |
| `track_L.parquet` | All BETH events (or synthetic Linux) with the original `split`, `scenario = T2` |
| `injected_T3.parquet` | Only the injected EVTX events (assigned to a test host/user, shifted into the T1 test period), `split = test`, `scenario = T3`, `label = 1`, `label_source = injected`, `attack_technique`, `attack_tactic` |
| `bench/bench_stats.json`, `bench/leakage_report.json`, `bench/split_report.json`, `bench/datasheet.md`, `bench/attack_library.json`, `bench/attack_catalog.json` | Same format as ARTIFACT_CONTRACT §8, §13, §14 – copied verbatim into the artifact by `export` |
| `bench/data_sha256.json` | `{source_dataset: sha256}` → `manifest.data_sha256` |

T3 events at evaluation time = `track_W[split=test]` (relabelled `scenario=T3`) ∪ `injected_T3`.

Columns: exactly the ARTIFACT_CONTRACT §5 table (same names and types), plus derived BETH-only columns `beth_pid_le2` (bool), `beth_ppid_le2` (bool), `beth_uid_lt1000` (bool), `beth_mnt_host` (bool), and `source_file` (string), `row_id` (int64) for traceability. `host_id`/`user` are anonymized with HMAC-SHA256(`ANON_KEY`) truncated to 8 hex chars (synthetic data uses the fixed key `demo`).

Fields forbidden as features (BR-03, checked by `test_no_forbidden_features`): `event_uid, host_id, raw_message, label, label_class, label_source, attack_technique, attack_tactic, source_dataset, split, scenario, track, source_file, row_id` and the original process/thread IDs/GUIDs (already removed from the parquet files).

Synthetic data (`synth`) must be a plausible simulation: track W ~60,000 Sysmon events (8 hosts, 3 days, ~3% positives: EoRS/EoHT lateral-movement chains in the style of psexec/wmic/pass-the-hash), track L ~40,000 eBPF events (BETH-like, no positives in train → T2 rf/xgb N/A), ~300 injected events from ≥ 6 techniques (T1003.001, T1059.001, T1547.001, T1218.011, T1021.002, T1112) that do not appear in train/val. Same seed → same files (byte-identical parquet is not required, but the values must match).
