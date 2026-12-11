"""Generates EndpointAD_full_pipeline.ipynb. Run: python pipeline/notebooks/build_full_pipeline_notebook.py"""
# ruff: noqa: E501  (long lines are Markdown tables inside the notebook cells)

import json
import sys


def md(text):
    return {"cell_type": "markdown", "metadata": {}, "source": text.strip("\n").splitlines(keepends=True)}


def code(text):
    return {
        "cell_type": "code",
        "execution_count": None,
        "metadata": {},
        "outputs": [],
        "source": text.strip("\n").splitlines(keepends=True),
    }


cells = [
    md(r"""
# EndpointAD Lab – full pipeline: download → combine → train → pick the best model → apply to the project

One notebook for the whole offline workflow. It runs on **Kaggle** (free, 30 GB RAM – recommended for the full run),
**Google Colab** (needs Colab Pro High-RAM for the full data) or **locally** in Jupyter/VS Code from the repo, and
produces the artifact (`<run_id>.tar.gz`) that the dashboard imports.

| Step | What happens | Code used |
|---|---|---|
| 1. Download | LMD-2023 (author's Google Drive), BETH (Kaggle), EVTX-ATTACK-SAMPLES (GitHub) | `scripts/fetch_datasets.py` |
| 2. Verify | Label counts vs. the published numbers, file sizes, checksums | this notebook |
| 3. Combine | Map to the common `endpoint_event` schema, anonymize, split, deduplicate, inject T3, leakage check | `pipeline.data build` |
| 4. Train | iforest, pca, rf, xgb, deeplog, lstm_sup × seeds, ECDF calibration, ensemble, SHAP, ATT&CK | `pipeline.models run` |
| 5. Best model | Seed with the best **validation** AUC-PR is deployed (`online_seed: auto`); comparison table on test | `pipeline/models/select.py`, `tools/model_report.py` |
| 6. Export + check | Artifact contract 1.0, recomputed metrics | `pipeline.models export`, `tools/validate_artifact.py`, `tools/verify_metrics.py` |
| 7. Apply | Save (Kaggle Output / Drive) + download; locally: import into the running dashboard and check consistency | `scripts/import_artifact.py`, `tools/check_dashboard_consistency.py` |

## Kaggle (free, 30 GB RAM) – run overnight

1. kaggle.com → *Create → New Notebook* → *File → Import Notebook* → paste the GitHub URL of this notebook
   (`https://github.com/TrinhHoa-23520508/endpointad-lab/blob/main/pipeline/notebooks/EndpointAD_full_pipeline.ipynb`).
2. Right panel → *Session options*: **Accelerator: None** (CPU – the code does not use a GPU), **Internet: On**
   (needs a phone-verified Kaggle account), *Persistence*: Files only.
3. Right panel → *Add Input* → search **beth-dataset** (katehighnam) → *Add*. No Kaggle API token is needed then.
4. *Add-ons → Secrets* → add **`ANON_KEY`** (the team's shared value) and tick it for this notebook.
5. Test interactively first if you like (*Run all*), then **Save Version → Save & Run All (Commit)**: it runs on Kaggle's
   servers for up to 12 h, the browser can be closed. Results: notebook page → *Output* →
   `endpoint_data/artifacts/<run_id>.tar.gz`, `.sha256`, `-model_report.md`, figures, log, and
   `endpoint_data/processed/dataset_package-*.zip`.
   Keep `DATA_ONLY = False` for a committed run (one run gives both the dataset package and the model).

## What you have to do (Colab / local)

1. **Once:** accept the BETH terms on Kaggle (open https://www.kaggle.com/datasets/katehighnam/beth-dataset, click
   *Download* once) and create an API token (*Settings → API → Create New Token*). On Colab, also add the shared
   **endpoint_data** Drive folder to *My Drive* (*Organize → Add shortcut*).
2. **Enter the secrets** – Colab: 🔑 *Secrets* panel (enable *Notebook access*); locally: environment variables or `.env`.

| Secret | Required | Notes |
|---|---|---|
| `KAGGLE_USERNAME`, `KAGGLE_KEY` | yes (unless BETH is already downloaded) | from `kaggle.json` |
| `ANON_KEY` | yes | the team lead's value – **everyone uses the same one** |
| `GITHUB_TOKEN` | only for a private repo | read-only token |
| `LLM_PROVIDER`, `LLM_MODEL`, `LLM_API_KEY` | no | empty = template explanations |

3. **Run all.** Colab: *Runtime → Change runtime type → CPU + High-RAM* if available, then *Runtime → Run all*.

Kaggle / Colab: if the Python version is not 3.12 (the version the models must be trained with), the notebook creates a
separate Python 3.12 environment with `uv` and runs the pipeline in it – no action needed. On Kaggle it always uses that
separate environment, so Kaggle's preinstalled packages are never touched.

| Profile | Seeds | Sequence models | Data | Time (8 CPUs) | RAM |
|---|---|---|---|---|---|
| `full` | 13, 42, 2026 | ≤ 10 epochs | all | 3–6 h (8 CPUs); Kaggle 4 CPUs: ~6–10 h, limit 12 h | ≥ 24 GB |
| `fast` | 42 | 3 epochs | all | ~1–1.5 h | ~12–16 GB |
| `quick` | 42 | 1 epoch | 1/5 of the rows | ~10 min | ~8 GB – **smoke test only, not for the report** |
| `auto` (default) | `full` if RAM ≥ 24 GB, otherwise `fast` | | | | |

Every step is **resumable**: downloads, the combined benchmark and the logs are kept in the work folder
(Drive `endpoint_data/` on Colab, `data/notebook_work/` locally), so *Run all* after a disconnect continues quickly.
On Kaggle each committed run starts fresh (about 15–20 extra minutes for downloads and the build).
"""),
    md("## 0. Settings"),
    code(r"""
import os
import pathlib
import sys
import time

REPO_URL = "https://github.com/TrinhHoa-23520508/endpointad-lab.git"  # @param {type:"string"}
BRANCH = "main"  # @param {type:"string"}
DRIVE_DIR = "/content/drive/MyDrive/endpoint_data"  # @param {type:"string"}
PROFILE = "auto"  # @param ["auto", "full", "fast", "quick"]
USE_DRIVE = True  # @param {type:"boolean"}
FORCE_REBUILD_DATA = False  # @param {type:"boolean"}
DOWNLOAD_TO_COMPUTER = True  # @param {type:"boolean"}
APPLY_TO_LOCAL_STACK = True  # @param {type:"boolean"}
# Stop after the benchmark is built and packaged (dataset submission first, training later)
DATA_ONLY = False  # @param {type:"boolean"}
# Also put the processed parquet files in the package (license-restricted: team-internal use only, BR-02)
PACKAGE_PROCESSED_DATA = False  # @param {type:"boolean"}
API_URL = "http://localhost:8080"  # @param {type:"string"}

# Any setting can be overridden with an environment variable EAD_<NAME> (used for headless runs and tests).
for _name in ("REPO_URL", "BRANCH", "DRIVE_DIR", "PROFILE", "API_URL"):
    globals()[_name] = os.environ.get(f"EAD_{_name}", globals()[_name])
for _name in ("USE_DRIVE", "FORCE_REBUILD_DATA", "DOWNLOAD_TO_COMPUTER", "APPLY_TO_LOCAL_STACK", "DATA_ONLY",
              "PACKAGE_PROCESSED_DATA"):
    if f"EAD_{_name}" in os.environ:
        globals()[_name] = os.environ[f"EAD_{_name}"].lower() in ("1", "true", "yes")

NB_START = time.time()  # Kaggle stops a session after 12 h – the training step plans around it
PLATFORM = os.environ.get("EAD_PLATFORM", "")  # colab | kaggle | local (auto-detected when empty)
if not PLATFORM:
    # Kaggle first: the Kaggle image can import google.colab too, so that import alone does not mean Colab.
    if os.environ.get("KAGGLE_KERNEL_RUN_TYPE") or pathlib.Path("/kaggle/working").is_dir():
        PLATFORM = "kaggle"
    else:
        try:
            import google.colab  # noqa: F401

            PLATFORM = "colab"
        except ImportError:
            PLATFORM = "local"
IN_COLAB = PLATFORM == "colab"
IN_KAGGLE = PLATFORM == "kaggle"
KAGGLE_ROOT = pathlib.Path(os.environ.get("EAD_KAGGLE_ROOT", "/kaggle"))
SCRATCH = pathlib.Path(os.environ.get("EAD_SCRATCH", "/content" if IN_COLAB else "/tmp"))


def find_repo_root() -> pathlib.Path:
    here = pathlib.Path.cwd().resolve()
    for folder in (here, *here.parents):
        if (folder / "pipeline").is_dir() and (folder / "docker-compose.yml").is_file():
            return folder
    raise SystemExit("Run this notebook from inside the endpointad-lab repo (or on Colab).")


USE_DRIVE = USE_DRIVE and IN_COLAB
if IN_COLAB:
    REPO = SCRATCH / "endpointad-lab"
    WORK = pathlib.Path(DRIVE_DIR) if USE_DRIVE else REPO / "data" / "notebook_work"
    CACHE = WORK / "raw_cache"
elif IN_KAGGLE:
    REPO = SCRATCH / "endpointad-lab"  # code + raw data stay outside /kaggle/working (not saved as output)
    WORK = KAGGLE_ROOT / "working" / "endpoint_data"  # saved as the notebook's Output
    CACHE = SCRATCH / "ead_cache"
else:
    REPO = find_repo_root()
    WORK = REPO / "data" / "notebook_work"
    CACHE = WORK / "raw_cache"
print(f"Platform: {PLATFORM} | Python {sys.version.split()[0]} | repo: {REPO} | work folder: {WORK} | "
      f"profile: {PROFILE}")
"""),
    md("## 1. Secrets (Colab 🔑 Secrets, environment variables or `.env`; asked for if still missing)"),
    code(r"""
from getpass import getpass


def dotenv_value(name: str) -> str | None:
    env_file = REPO / ".env"
    if not env_file.is_file():
        return None
    for line in env_file.read_text(encoding="utf-8").splitlines():
        if line.startswith(f"{name}="):
            return line.split("=", 1)[1].strip() or None
    return None


def platform_secret(name: str) -> str | None:
    try:
        if IN_COLAB:
            from google.colab import userdata

            return userdata.get(name)
        if IN_KAGGLE:
            from kaggle_secrets import UserSecretsClient

            return UserSecretsClient().get_secret(name)
    except Exception:  # secret not defined / not attached to this notebook
        return None
    return None


def secret(name: str, required: bool) -> str | None:
    value = os.environ.get(name) or platform_secret(name) or dotenv_value(name)
    if not value and required and IN_KAGGLE:
        raise SystemExit(f"Secret {name} is missing: Add-ons → Secrets → add {name} and tick it for this notebook.")
    if not value and required:
        value = getpass(f"Enter {name}: ").strip()
    if value:
        os.environ[name] = value
    return value


BETH_FILES = ("labelled_training_data.csv", "labelled_validation_data.csv", "labelled_testing_data.csv")
beth_ready = all((REPO / "data" / "raw" / "beth" / f).is_file() for f in BETH_FILES)
BETH_INPUT = None  # a BETH dataset attached as notebook input (Kaggle: Add Input → beth-dataset)
if IN_KAGGLE and (KAGGLE_ROOT / "input").is_dir():
    found = {f: sorted((KAGGLE_ROOT / "input").rglob(f)) for f in BETH_FILES}
    if all(found.values()):
        BETH_INPUT = KAGGLE_ROOT / "input"
        print("BETH input found:", [str(v[0]) for v in found.values()])
    else:
        print("⚠️ BETH is not attached as input (Add Input → beth-dataset); falling back to the Kaggle API.")
kaggle_file = pathlib.Path.home() / ".kaggle" / "kaggle.json"
for name in ("KAGGLE_USERNAME", "KAGGLE_KEY"):
    secret(name, required=not beth_ready and BETH_INPUT is None and not kaggle_file.is_file())
anon_key = secret("ANON_KEY", required=True)
if anon_key.startswith("change-me"):
    print("⚠️ ANON_KEY is still the .env.example placeholder – use the team's shared value for real results.")
for name in ("GITHUB_TOKEN", "LLM_PROVIDER", "LLM_MODEL", "LLM_API_KEY"):
    secret(name, required=False)
print("Secrets set:", [k for k in ("KAGGLE_USERNAME", "KAGGLE_KEY", "ANON_KEY", "GITHUB_TOKEN", "LLM_API_KEY")
                       if os.environ.get(k)], "| BETH already downloaded:", beth_ready)
"""),
    md("## 2. Source code and work folder"),
    code(r"""
import subprocess
import threading

TIMED_OUT = -1000  # sh() return code when the command was stopped by its time limit


def sh(cmd, cwd=None, check=True, log=None, timeout=None):
    # Run a command, stream its output (and append it to a log file); stop it after `timeout` seconds.
    shown = cmd if isinstance(cmd, str) else " ".join(map(str, cmd))
    print("$", shown, flush=True)
    # MPLBACKEND: Jupyter sets an inline backend that the pipeline interpreter does not have → plain file output
    env = {**os.environ, "PYTHONUTF8": "1", "PYTHONIOENCODING": "utf-8", "MPLBACKEND": "Agg"}
    proc = subprocess.Popen(cmd, cwd=cwd or REPO, env=env, shell=isinstance(cmd, str), stdout=subprocess.PIPE,
                            stderr=subprocess.STDOUT, text=True, encoding="utf-8", errors="replace")
    timer = threading.Timer(timeout, proc.kill) if timeout else None
    if timer:
        timer.start()
    with open(log or os.devnull, "a", encoding="utf-8") as sink:
        for line in proc.stdout:
            print(line, end="", flush=True)
            sink.write(line)
    code_ = proc.wait()
    if timer:
        timed_out = not timer.is_alive()
        timer.cancel()
        if timed_out and code_ != 0:
            print(f"⏱️ Stopped after the time limit of {timeout / 3600:.1f} h: {shown}", flush=True)
            code_ = TIMED_OUT
    if code_ != 0 and check:
        raise RuntimeError(f"Command failed (exit {code_}): {shown}")
    return code_


if USE_DRIVE:
    from google.colab import drive

    drive.mount("/content/drive")
    if not WORK.exists():
        raise SystemExit(f"{WORK} not found: add the endpoint_data folder to My Drive (Organize → Add shortcut).")
for sub in ("processed", "artifacts", "logs"):
    (WORK / sub).mkdir(parents=True, exist_ok=True)
CACHE.mkdir(parents=True, exist_ok=True)

if IN_COLAB or IN_KAGGLE:
    url = REPO_URL
    if os.environ.get("GITHUB_TOKEN"):
        url = REPO_URL.replace("https://", f"https://x-access-token:{os.environ['GITHUB_TOKEN']}@")
    if (REPO / ".git").exists():
        sh(["git", "fetch", "-q", "origin", BRANCH])
        sh(["git", "reset", "-q", "--hard", f"origin/{BRANCH}"])
    else:
        REPO.parent.mkdir(parents=True, exist_ok=True)
        subprocess.run(["git", "clone", "-q", "--branch", BRANCH, url, str(REPO)], check=True)
os.chdir(REPO)
sh(["git", "log", "-1", "--oneline"], check=False)
RUN_STAMP = time.strftime("%Y%m%d-%H%M%S")
LOG = WORK / "logs" / f"notebook-{RUN_STAMP}.log"
print("Log file:", LOG)
"""),
    md("## 3. Libraries + machine check (versions match ml-service: scikit-learn 1.9.1, xgboost 3.4.1, torch 2.15.0)"),
    code(r"""
import shutil

REQUIREMENTS = ["-r", "pipeline/requirements-train.txt", "-r", "pipeline/requirements-data.txt", "gdown>=5.2"]
if (IN_COLAB or IN_KAGGLE) and shutil.which("apt-get"):  # RAR extractor for LMD-2023
    sh("(apt-get -qq install -y unrar || (apt-get -qq update && apt-get -qq install -y unrar p7zip-full))"
       " > /dev/null 2>&1 || true", check=False)

# The models must be trained with Python 3.12 (same as ml-service). Kaggle: always a separate environment so its
# preinstalled packages are untouched; Colab/local: only when the kernel is not Python 3.12 (or EAD_FORCE_VENV=1).
USE_VENV = IN_KAGGLE or sys.version_info[:2] != (3, 12) or os.environ.get("EAD_FORCE_VENV") == "1"
if USE_VENV:
    VENV = SCRATCH / "ead-py312"
    PY = VENV / ("Scripts/python.exe" if os.name == "nt" else "bin/python")
    if not PY.is_file():
        sh([sys.executable, "-m", "pip", "install", "-q", "uv"])
        sh([sys.executable, "-m", "uv", "venv", "--python", "3.12", str(VENV)])
    sh([sys.executable, "-m", "uv", "pip", "install", "-q", "--python", str(PY), "--index-strategy",
        "unsafe-best-match", *REQUIREMENTS, "kaggle>=1.6"], log=LOG)
else:
    PY = pathlib.Path(sys.executable)
    if IN_COLAB:
        sh([str(PY), "-m", "pip", "install", "-q", *REQUIREMENTS, "kaggle>=1.6", "psutil"], log=LOG)
    else:
        try:
            import gdown  # noqa: F401
            import sklearn  # noqa: F401
            import xgboost  # noqa: F401
        except ImportError:
            sh([str(PY), "-m", "pip", "install", "-q", *REQUIREMENTS], log=LOG)
PY = str(PY)
versions = subprocess.run(
    [PY, "-c", "import sys, importlib.metadata as m; print('python', sys.version.split()[0]); "
     "[print(p, m.version(p)) for p in ('scikit-learn', 'xgboost', 'torch', 'pandas', 'numpy', 'shap')]"],
    capture_output=True, text=True, check=True).stdout
print("Pipeline interpreter:", PY)
print(versions)
if "python 3.12" not in versions:
    raise SystemExit("The pipeline interpreter is not Python 3.12 – trained models would not load in ml-service.")

try:
    import psutil

    ram_gb = psutil.virtual_memory().total / 2**30
except ImportError:
    ram_gb = None
free_gb = shutil.disk_usage(REPO).free / 2**30
if PROFILE == "auto":
    PROFILE = "full" if ram_gb and ram_gb >= 24 else "fast"
print(f"RAM: {ram_gb and round(ram_gb, 1)} GB | CPUs: {os.cpu_count()} | free disk: {free_gb:.0f} GB | "
      f"profile → {PROFILE}")
if free_gb < 8:
    print("⚠️ Less than 8 GB free disk: the LMD-2023 archive + CSV + benchmark need about 5 GB.")
if PROFILE == "full" and ram_gb and ram_gb < 24:
    print("⚠️ Profile full with < 24 GB RAM may run out of memory – consider 'fast'.")
"""),
    md("""
## 4. Download the three datasets

Archives are cached (Colab: Drive `raw_cache/`; local: `data/notebook_work/raw_cache/`), so later runs do not download
again. On Kaggle, BETH is copied from the attached input dataset.
- **LMD-2023**: `LMD-2023.rar` (~345 MB) → only `LMD-2023 [1.75M Elements][Labelled]checked.csv` (~1 GB) is kept.
- **BETH**: the 3 `labelled_*_data.csv` files from Kaggle.
- **EVTX-ATTACK-SAMPLES**: git clone (~66 MB, 278 `.evtx` files).
"""),
    code(r"""
t0 = time.time()
fetch = [PY, "scripts/fetch_datasets.py", "--raw-dir", "data/raw", "--cache-dir", str(CACHE)]
if BETH_INPUT is not None:
    fetch += ["--beth-dir", str(BETH_INPUT)]
sh(fetch, log=LOG)
print(f"Download step: {time.time() - t0:.0f}s")
"""),
    md("## 5. Verify the raw data (before combining)"),
    code(r"""
import pandas as pd

RAW = REPO / "data" / "raw"
PUBLISHED_LMD = {"0": ("Normal", 1_611_637), "1": ("EoRS", 110_746), "2": ("EoHT", 30_507)}
problems = []

lmd_files = sorted((RAW / "lmd2023").glob("*.csv"))
print("LMD-2023 files:", [f.name for f in lmd_files])
if len(lmd_files) != 1:
    problems.append("data/raw/lmd2023 must contain exactly one CSV (the labelled 1.75M file)")
else:
    labels = pd.read_csv(lmd_files[0], usecols=["Label"], dtype=str)["Label"].str.replace(".0", "", regex=False)
    for code_, (name, published) in PUBLISHED_LMD.items():
        found = int((labels == code_).sum())
        diff = abs(found - published) / published
        state = "ok" if diff <= 0.01 else "MISMATCH"
        print(f"   {name:6s} {found:>10,} (published {published:,}, {diff:.2%}) {state}")
        if diff > 0.01:
            problems.append(f"LMD-2023 {name} count differs from the published number by {diff:.1%}")

for name in BETH_FILES:
    path = RAW / "beth" / name
    if path.is_file():
        with open(path, "rb") as fh:
            rows = sum(1 for _ in fh) - 1
        print(f"BETH {name}: {rows:,} rows")
    else:
        problems.append(f"BETH file missing: {name}")

evtx_count = len(list((RAW / "evtx_attack").rglob("*.evtx")))
print(f"EVTX-ATTACK-SAMPLES: {evtx_count} .evtx files")
if evtx_count == 0:
    problems.append("EVTX-ATTACK-SAMPLES is missing")
print((RAW / "CHECKSUMS.txt").read_text(encoding="utf-8") if (RAW / "CHECKSUMS.txt").is_file() else "no CHECKSUMS.txt")
if problems:
    raise SystemExit("Raw data problems:\n- " + "\n- ".join(problems))
print("✅ Raw data looks complete.")
"""),
    md("""
## 6. Combine into the benchmark (`pipeline.data build`)

Maps all three sources to the common `endpoint_event` schema, anonymizes hosts/users with `ANON_KEY`, splits
(LMD by time, with the `interleaved_blocks` fallback; BETH by host), deduplicates, injects the EVTX attacks into
the test period (scenario T3) and runs the leakage check. The result is cached in `processed/` of the work folder
and reused when the data, the configs and `ANON_KEY` are unchanged.
"""),
    code(r"""
import hashlib
import tarfile


def fingerprint() -> str:
    h = hashlib.sha256()
    for p in ("data/raw/CHECKSUMS.txt", "configs/bench.yaml", "configs/evtx_technique_map.csv"):
        h.update((REPO / p).read_bytes())
    h.update(hashlib.sha256(os.environ["ANON_KEY"].encode()).digest())
    return h.hexdigest()[:16]


PROCESSED = REPO / "data" / "processed"
# Kaggle: keep the cache out of the Output (license-restricted data, BR-02; not reused between Kaggle runs anyway)
cached = (CACHE if IN_KAGGLE else WORK / "processed") / f"processed-{fingerprint()}.tar"
if cached.is_file() and not FORCE_REBUILD_DATA:
    print("Reusing the combined benchmark:", cached)
    shutil.rmtree(PROCESSED, ignore_errors=True)
    with tarfile.open(cached) as tf:
        tf.extractall(REPO / "data", filter="data")
else:
    t0 = time.time()
    sh([PY, "-m", "pipeline.data", "build", "--config", "configs/bench.yaml"], log=LOG)
    print(f"Combined in {time.time() - t0:.0f}s – caching …")
    with tarfile.open(cached, "w") as tf:
        tf.add(PROCESSED, arcname="processed")
for p in sorted(PROCESSED.glob("*.parquet")):
    print(f"{p.name:22s} {p.stat().st_size / 2**20:8.1f} MB")
"""),
    md("### 6b. Benchmark report – read before trusting any result"),
    code(r"""
import json

bench = PROCESSED / "bench"
stats = json.loads((bench / "bench_stats.json").read_text(encoding="utf-8"))
split = json.loads((bench / "split_report.json").read_text(encoding="utf-8"))
leak = json.loads((bench / "leakage_report.json").read_text(encoding="utf-8"))
for src in stats["sources"]:
    print(f"{src['source_dataset']} (track {src['track']}, scenario {src['scenario']}):")
    for name, s in src["splits"].items():
        print(f"   {name:5s} {s['n_events']:>10,} events | {s['n_pos']:>8,} positives | {s['n_hosts']} hosts")
print("T3 injection:", json.dumps(stats.get("injected", {}))[:300])
print("\nT1 split method:", split["T1"]["method"])
if split["T1"].get("deviation"):
    print("   ⚠️", split["T1"]["deviation"])
print("\nLeakage checks:")
for check in leak["checks"]:
    print(f"   {check['result']:5s} {check['id']}: {check.get('detail', '')}")
print("Verdict:", leak.get("verdict"), "– WARN/FAIL needs the team lead's review (MAN-REV-005); the run continues.")
"""),
    md("""
### 6c. Dataset submission package

Everything that documents the benchmark – datasheet, statistics, split and leakage reports, the ATT&CK sample
library, checksums of the raw files and the configs used – zipped as `dataset_package-<code>.zip` in `processed/` of
the work folder. Raw data is **not** included (BR-02: never redistribute BETH/LMD-2023/EVTX); the package plus the
scripts in the repo let anyone rebuild the identical benchmark. `PACKAGE_PROCESSED_DATA = True` adds the processed
parquet files for team-internal use only. With `DATA_ONLY = True` the notebook stops here.
"""),
    code(r"""
import zipfile

package = WORK / "processed" / f"dataset_package-{fingerprint()}.zip"
members = {
    "README.txt": None,
    "CHECKSUMS.txt": RAW / "CHECKSUMS.txt",
    "configs/bench.yaml": REPO / "configs" / "bench.yaml",
    "configs/evtx_technique_map.csv": REPO / "configs" / "evtx_technique_map.csv",
    "configs/attack_rules.yaml": REPO / "configs" / "attack_rules.yaml",
}
for f in sorted(bench.iterdir()):
    members[f"bench/{f.name}"] = f
if PACKAGE_PROCESSED_DATA:
    for f in sorted(PROCESSED.glob("*.parquet")):
        members[f"processed/{f.name}"] = f
commit = subprocess.run(["git", "rev-parse", "--short", "HEAD"], cwd=REPO, capture_output=True, text=True).stdout
readme = (
    "EndpointAD-Bench dataset package\n"
    f"built: {time.strftime('%Y-%m-%d %H:%M')} | code commit: {commit.strip()} | config fingerprint: {fingerprint()}\n"
    "Rebuild: python scripts/fetch_datasets.py && python -m pipeline.data build --config configs/bench.yaml\n"
    "Raw data is not included (licenses: BETH – Kaggle terms, LMD-2023 – no license stated, "
    "EVTX-ATTACK-SAMPLES – GPL-3.0). See bench/datasheet.md.\n"
)
with zipfile.ZipFile(package, "w", compression=zipfile.ZIP_DEFLATED) as zf:
    for arcname, path in members.items():
        if path is None:
            zf.writestr(arcname, readme)
        elif path.is_file():
            zf.write(path, arcname)
print(f"Dataset package: {package} ({package.stat().st_size / 2**20:.1f} MB, {len(members)} files)")
if IN_COLAB and DOWNLOAD_TO_COMPUTER:
    from google.colab import files

    files.download(str(package))
if DATA_ONLY:
    raise SystemExit("DATA_ONLY: benchmark built and packaged – set DATA_ONLY = False and run again to train.")
"""),
    md("""
## 7. Train all models and pick the best (`pipeline.models run`)

For every track and seed: features (fit on train only) → 6 models → ECDF calibration and thresholds on
**validation** → ensemble weights on validation. Then `online_seed: auto` picks the seed whose ensemble has the best
**validation** AUC-PR and exports that seed's models for the dashboard (the test set is never used for any choice).
This is the longest step; its log is written to the work folder.
"""),
    code(r"""
import yaml

PROFILES = {
    "full": {"seeds": [13, 42, 2026], "epochs": 10, "timeout": 30, "neg_stride": 1, "sample_every": 1},
    "fast": {"seeds": [42], "epochs": 3, "timeout": 15, "neg_stride": 4, "sample_every": 1},
    "quick": {"seeds": [42], "epochs": 1, "timeout": 10, "neg_stride": 4, "sample_every": 5},
}
p = PROFILES[PROFILE]
cfg = yaml.safe_load((REPO / "configs" / "exp.yaml").read_text(encoding="utf-8"))
cfg.update(seeds=p["seeds"], online_seed="auto", work_dir="data/work")
for model in ("deeplog", "lstm_sup"):
    cfg["models"][model].update(max_epochs=p["epochs"], timeout_minutes=p["timeout"])
cfg["models"]["lstm_sup"]["neg_stride"] = p["neg_stride"]
cfg["notes"] = [f"Notebook profile '{PROFILE}' (seeds {p['seeds']}, sequence max_epochs {p['epochs']})."]
if p["sample_every"] > 1:
    sh([PY, "tools/sample_processed.py", "--src", "data/processed", "--dst", "data/processed-quick",
        "--every", str(p["sample_every"])])
    cfg["data_dir"] = "data/processed-quick"
    cfg["notes"].append(f"QUICK TEST: every {p['sample_every']}th row of each split – not for reported results.")
if os.environ.get("LLM_API_KEY"):
    print("LLM key present: the top-50 explanations will be generated with", os.environ.get("LLM_PROVIDER"))
config_path = REPO / "configs" / "exp.notebook.yaml"
config_path.write_text(yaml.safe_dump(cfg, allow_unicode=True, sort_keys=False), encoding="utf-8")
print(json.dumps({k: cfg[k] for k in ("data_dir", "seeds", "online_seed", "notes")}, indent=1))

# Kaggle ends a session after 12 h and then keeps NO output. 'full' may use the time until 12 h minus a reserve
# for a 'fast' retry and the export; past that it is stopped and 'fast' runs instead.
KAGGLE_SESSION_HOURS = float(os.environ.get("EAD_KAGGLE_SESSION_HOURS", "12"))
RESERVE_HOURS = 3.5
budget = None
if IN_KAGGLE and PROFILE == "full":
    budget = NB_START + (KAGGLE_SESSION_HOURS - RESERVE_HOURS) * 3600 - time.time()
    print(f"Time budget for 'full' on Kaggle: {budget / 3600:.1f} h (then fallback to 'fast')")
t0 = time.time()
code_ = sh([PY, "-m", "pipeline.models", "run", "--config", str(config_path)], check=False, log=LOG,
           timeout=budget)
if code_ in (-9, 137, TIMED_OUT) and PROFILE == "full":
    # Out of memory (killed by the OS) or out of time: an overnight run falls back to 'fast' instead of ending empty.
    reason = "out of time" if code_ == TIMED_OUT else "out of memory"
    print(f"⚠️ Profile 'full' ran {reason} – retrying with 'fast' (1 seed, 3 epochs, neg_stride 4).")
    p = PROFILES["fast"]
    cfg.update(seeds=p["seeds"])
    for model in ("deeplog", "lstm_sup"):
        cfg["models"][model].update(max_epochs=p["epochs"], timeout_minutes=p["timeout"])
    cfg["models"]["lstm_sup"]["neg_stride"] = p["neg_stride"]
    cfg["notes"] = [f"Notebook profile 'fast' after 'full' ran {reason} (seeds {p['seeds']}, sequence "
                    f"max_epochs {p['epochs']})."]
    config_path.write_text(yaml.safe_dump(cfg, allow_unicode=True, sort_keys=False), encoding="utf-8")
    PROFILE = "fast"
    shutil.rmtree(REPO / "data" / "work", ignore_errors=True)
    code_ = sh([PY, "-m", "pipeline.models", "run", "--config", str(config_path)], check=False, log=LOG)
if code_ != 0:
    raise RuntimeError(f"Training failed (exit {code_}) – see the end of {LOG}")
print(f"Training finished in {(time.time() - t0) / 60:.1f} minutes (profile {PROFILE})")
"""),
    md("## 8. Export the artifact, check it, and compare the models"),
    code(r"""
from IPython.display import Markdown, display

ARTIFACTS = REPO / "artifacts"
before = {p.name for p in ARTIFACTS.glob("*") if p.is_dir()} if ARTIFACTS.exists() else set()
sh([PY, "-m", "pipeline.models", "export", "--config", str(config_path), "--out", "artifacts/"], log=LOG)
new_runs = [p for p in ARTIFACTS.iterdir() if p.is_dir() and p.name not in before]
RUN_DIR = max(new_runs or [p for p in ARTIFACTS.iterdir() if p.is_dir()], key=lambda p: p.stat().st_mtime)
RUN_ID = RUN_DIR.name
print("RUN_ID =", RUN_ID)
sh([PY, "tools/validate_artifact.py", f"artifacts/{RUN_ID}", "--load"], log=LOG)
sh([PY, "tools/verify_metrics.py", f"artifacts/{RUN_ID}"], log=LOG)
REPORT = ARTIFACTS / f"{RUN_ID}-model_report.md"
sh([PY, "tools/model_report.py", f"artifacts/{RUN_ID}", "--out", str(REPORT)], check=True)
display(Markdown(REPORT.read_text(encoding="utf-8")))
"""),
    code(r"""
# ROC/PR figures for the report (optional)
from IPython.display import Image

FIGURES = ARTIFACTS / f"{RUN_ID}-figures"
sh([PY, "tools/make_figures.py", f"artifacts/{RUN_ID}", "--out", str(FIGURES)], check=False)
for png in sorted(FIGURES.glob("*.png"))[:6]:
    display(Image(filename=str(png), width=520))
"""),
    md("""
## 9. Save the trained model (artifact) and download it

Kaggle: everything under `/kaggle/working/endpoint_data/` is the notebook's **Output** (download it from the notebook
page after the committed run). Colab: Drive `endpoint_data/artifacts/` + browser download.
"""),
    code(r"""
dest = WORK / "artifacts"
for name in (f"{RUN_ID}.tar.gz", f"{RUN_ID}.tar.gz.sha256", REPORT.name):
    shutil.copy2(ARTIFACTS / name, dest / name)
    print("saved →", dest / name)
if FIGURES.exists():
    shutil.copytree(FIGURES, dest / FIGURES.name, dirs_exist_ok=True)
shutil.copy2(LOG, dest / f"{RUN_ID}-notebook.log")
manifest = json.loads((RUN_DIR / "manifest.json").read_text(encoding="utf-8"))
print(f"\nArtifact {RUN_ID}: online seed {manifest['online_seed']}, synthetic={manifest['synthetic']}")
for note in manifest.get("deviations", []):
    print("   deviation:", note)
if IN_COLAB and DOWNLOAD_TO_COMPUTER:
    from google.colab import files

    files.download(str(ARTIFACTS / f"{RUN_ID}.tar.gz"))
    files.download(str(ARTIFACTS / f"{RUN_ID}.tar.gz.sha256"))
"""),
    md("""
## 10. Apply the model to the project

**Locally** (this notebook running inside the repo with `docker compose up` running): the next cell imports the
artifact into the dashboard, activates it and checks that the Model comparison page shows exactly the numbers in
`metrics.json` (NFR-DAT-002).

**From Colab**: download `<RUN_ID>.tar.gz` (+ `.sha256`) – or take it from Drive `endpoint_data/artifacts/` – then on
your machine:

```bash
scripts\\ead.ps1 up                                                    # Linux/macOS: make up
.venv\\Scripts\\python.exe scripts\\import_artifact.py <path>\\<RUN_ID>.tar.gz   # checks, imports, activates
.venv\\Scripts\\python.exe tools\\check_dashboard_consistency.py artifacts\\<RUN_ID>
```
"""),
    code(r"""
import urllib.request


def api_is_up(base: str) -> bool:
    try:
        with urllib.request.urlopen(f"{base}/api/v1/system/status", timeout=3):
            return True
    except urllib.error.HTTPError:
        return True  # 401 = the API answers
    except Exception:
        return False


if IN_COLAB or IN_KAGGLE:
    where = "the notebook's Output tab" if IN_KAGGLE else "Drive endpoint_data/artifacts/"
    print(f"Download {RUN_ID}.tar.gz and .sha256 from {where}, then on your machine (with docker compose up):")
    print(f"   python scripts/import_artifact.py <download folder>/{RUN_ID}.tar.gz")
    print(f"   python tools/check_dashboard_consistency.py artifacts/{RUN_ID}")
elif not APPLY_TO_LOCAL_STACK:
    print(f"Skipped. To apply later: python scripts/import_artifact.py artifacts/{RUN_ID}")
elif not api_is_up(API_URL):
    print(f"The dashboard API at {API_URL} is not running. Start it with `scripts\\ead.ps1 up` (or `make up`), "
          f"then run: python scripts/import_artifact.py artifacts/{RUN_ID}")
else:
    sh([PY, "scripts/import_artifact.py", f"artifacts/{RUN_ID}", "--api", API_URL, "--skip-validate"],
       log=LOG)
    sh([PY, "tools/check_dashboard_consistency.py", f"artifacts/{RUN_ID}", "--api", API_URL], log=LOG)
    print(f"✅ {RUN_ID} is active – open {API_URL} (Overview, Models, ATT&CK).")
"""),
]

nb = {
    "cells": cells,
    "metadata": {
        "colab": {"provenance": [], "toc_visible": True},
        "kernelspec": {"display_name": "Python 3", "language": "python", "name": "python3"},
        "language_info": {"name": "python"},
    },
    "nbformat": 4,
    "nbformat_minor": 5,
}
for i, cell in enumerate(nb["cells"]):
    cell["id"] = f"cell-{i:02d}"
OUT = (
    sys.argv[1]
    if len(sys.argv) > 1
    else str(__import__("pathlib").Path(__file__).with_name("EndpointAD_full_pipeline.ipynb"))
)
with open(OUT, "w", encoding="utf-8") as fh:
    json.dump(nb, fh, ensure_ascii=False, indent=1)
print("wrote", OUT)
