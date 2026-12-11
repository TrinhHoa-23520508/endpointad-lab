"""Tải 3 bộ dữ liệu thật vào data/raw/ đúng bố cục mà `pipeline.data build` cần (DATA_GUIDE §1–§4).

    python scripts/fetch_datasets.py                       # tải cả 3, bỏ qua nguồn đã có
    python scripts/fetch_datasets.py --only lmd2023 evtx   # chỉ một số nguồn
    python scripts/fetch_datasets.py --cache-dir /content/drive/MyDrive/endpointad/cache   # giữ tệp nén

Nguồn:
- BETH (track L): Kaggle `katehighnam/beth-dataset`. Cần token Kaggle: biến môi trường KAGGLE_USERNAME + KAGGLE_KEY
  hoặc tệp ~/.kaggle/kaggle.json. Phải bấm chấp nhận điều khoản dataset trên kaggle.com một lần (MAN-DATA-001).
- LMD-2023 (track W): Google Drive công khai của tác giả (repo GitHub LMD_Collections trỏ tới). Tệp `LMD-2023.rar`
  chứa 3 phiên bản RAR lồng nhau; chỉ lấy `LMD-2023 [1.75M Elements][Labelled]checked.csv` (bản SRS dùng).
  Không chép các "Labelled Subsets" (trùng dòng) hay bản Preprocessed. Cần công cụ giải nén RAR:
  unrar | 7z | bsdtar (Windows 10/11 có sẵn tar.exe đọc được RAR).
- EVTX-ATTACK-SAMPLES (nguồn cấy T3): git clone GitHub (giấy phép GPL-3.0).

Xong thì ghi data/raw/CHECKSUMS.txt (SHA-256) để `build` kiểm tính toàn vẹn ở các lần sau.
Chỉ dùng thư viện chuẩn + gdown (LMD) + kaggle (BETH); thiếu thì script tự `pip install`.
"""

from __future__ import annotations

import argparse
import hashlib
import importlib
import os
import shutil
import subprocess
import sys
import tempfile
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
BETH_DATASET = "katehighnam/beth-dataset"
BETH_FILES = ("labelled_training_data.csv", "labelled_validation_data.csv", "labelled_testing_data.csv")
LMD_DRIVE_FILE_ID = "1ApiVzhAYv1ARRoCzDOIR6UhTjqn7lKh6"  # LMD-2023.rar (~345 MB) trong thư mục Drive của tác giả
LMD_VERSION = "1.75M Elements"
LMD_TARGET_NAME = "LMD-2023_1.75M_Labelled.csv"
EVTX_REPO = "https://github.com/sbousseaden/EVTX-ATTACK-SAMPLES"
SOURCES = ("beth", "lmd2023", "evtx")


def log(msg: str) -> None:
    print(f"[fetch] {msg}", flush=True)


def ensure_module(module: str, package: str) -> None:
    try:
        importlib.import_module(module)
    except ImportError:
        log(f"cài {package} …")
        subprocess.check_call([sys.executable, "-m", "pip", "install", "-q", package])


def sha256_of(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as fh:
        for chunk in iter(lambda: fh.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def human(n: int) -> str:
    size = float(n)
    for unit in ("B", "KB", "MB", "GB"):
        if size < 1024 or unit == "GB":
            return f"{size:.1f} {unit}"
        size /= 1024
    return f"{n} B"


# ---------------------------------------------------------------- RAR
def rar_commands(archive: Path, dest: Path) -> list[list[str]]:
    """Các lệnh giải nén RAR khả dụng, theo thứ tự ưu tiên."""
    cmds: list[list[str]] = []
    if shutil.which("unrar"):
        cmds.append(["unrar", "x", "-o+", "-idq", str(archive), str(dest) + os.sep])
    for name in ("7z", "7zz", "7za"):
        exe = shutil.which(name)
        if exe:
            cmds.append([exe, "x", "-y", "-bso0", f"-o{dest}", str(archive)])
    tars = [shutil.which("bsdtar"), shutil.which("tar")]
    if os.name == "nt":
        tars.insert(0, str(Path(os.environ.get("SYSTEMROOT", r"C:\Windows")) / "System32" / "tar.exe"))
    for exe in dict.fromkeys(t for t in tars if t and Path(t).exists()):
        if _tar_reads_rar(exe):
            cmds.append([exe, "-xf", str(archive), "-C", str(dest)])
    return cmds


def _tar_reads_rar(exe: str) -> bool:
    try:
        out = subprocess.run([exe, "--version"], capture_output=True, text=True, timeout=10).stdout.lower()
    except (OSError, subprocess.SubprocessError):
        return False
    return "bsdtar" in out or "libarchive" in out


def extract_rar(archive: Path, dest: Path) -> None:
    dest.mkdir(parents=True, exist_ok=True)
    cmds = rar_commands(archive, dest)
    if not cmds:
        raise SystemExit(
            "Không có công cụ giải nén RAR. Cài một trong: `sudo apt-get install -y unrar` (Linux/Colab), "
            "`brew install 7zip` (macOS), 7-Zip (Windows) – hoặc dùng tar.exe có sẵn của Windows 10/11."
        )
    last_error = ""
    for cmd in cmds:
        proc = subprocess.run(cmd, capture_output=True, text=True)
        if proc.returncode == 0:
            return
        last_error = (proc.stderr or proc.stdout)[-500:]
        log(f"{Path(cmd[0]).name} không giải nén được {archive.name}, thử công cụ khác …")
    raise SystemExit(f"Giải nén {archive} thất bại: {last_error}")


# ---------------------------------------------------------------- LMD-2023
def fetch_lmd(raw: Path, cache: Path, force: bool) -> None:
    dest_dir = raw / "lmd2023"
    target = dest_dir / LMD_TARGET_NAME
    if target.is_file() and not force:
        log(f"LMD-2023 đã có: {target} ({human(target.stat().st_size)}) – bỏ qua")
        return
    ensure_module("gdown", "gdown>=5.2")
    import gdown

    cache.mkdir(parents=True, exist_ok=True)
    archive = cache / "LMD-2023.rar"
    if not archive.is_file() or archive.stat().st_size < 300_000_000:
        log("tải LMD-2023.rar (~345 MB) từ Google Drive của tác giả …")
        gdown.download(id=LMD_DRIVE_FILE_ID, output=str(archive), quiet=False)
    if not archive.is_file():
        raise SystemExit(
            "Không tải được LMD-2023.rar (Drive có thể giới hạn lượt tải). Mở thủ công: "
            "https://drive.google.com/drive/folders/1PkJiGpD0Kn1rV8GC9m2b_eWvqQTSa1eH → LMD-2023/LMD-2023.rar, "
            f"tải về rồi đặt vào {archive} và chạy lại."
        )
    with tempfile.TemporaryDirectory(dir=cache) as tmp:
        work = Path(tmp)
        log("giải nén lớp ngoài …")
        extract_rar(archive, work / "outer")
        inner = next((p for p in (work / "outer").rglob("*.rar") if LMD_VERSION in p.name), None)
        if inner is None:
            raise SystemExit(f"Không thấy bản '{LMD_VERSION}' trong {archive.name}")
        log(f"giải nén {inner.name} …")
        extract_rar(inner, work / "inner")
        candidates = [
            p
            for p in (work / "inner").rglob("*.csv")
            if "[Labelled]" in p.name and "Preprocessed" not in p.name and "Subsets" not in str(p.parent)
        ]
        if len(candidates) != 1:
            raise SystemExit(f"Cần đúng 1 tệp '[Labelled]checked.csv', thấy {[c.name for c in candidates]}")
        dest_dir.mkdir(parents=True, exist_ok=True)
        for old in dest_dir.glob("*.csv"):
            old.unlink()
        shutil.move(str(candidates[0]), target)
    log(f"LMD-2023 xong: {target} ({human(target.stat().st_size)})")


# ---------------------------------------------------------------- BETH
def find_local_beth(folder: Path) -> dict[str, Path]:
    """Tìm 3 tệp labelled_* trong một thư mục có sẵn (vd. dataset BETH gắn vào notebook Kaggle: /kaggle/input/...)."""
    found: dict[str, Path] = {}
    for name in BETH_FILES:
        matches = sorted(folder.rglob(name))
        if matches:
            found[name] = matches[0]
    return found


def copy_local_beth(raw: Path, folder: Path) -> bool:
    found = find_local_beth(folder)
    if len(found) != len(BETH_FILES):
        log(f"không thấy đủ 3 tệp BETH trong {folder} (thấy {sorted(found)}) – chuyển sang tải bằng Kaggle API")
        return False
    dest = raw / "beth"
    dest.mkdir(parents=True, exist_ok=True)
    for name, path in found.items():
        shutil.copy2(path, dest / name)
    log(f"BETH lấy từ {folder} ({', '.join(str(p) for p in found.values())})")
    return True


def fetch_beth(raw: Path, cache: Path, force: bool, local_dir: Path | None = None) -> None:
    dest = raw / "beth"
    if all((dest / f).is_file() for f in BETH_FILES) and not force:
        log("BETH đã có đủ 3 tệp labelled_* – bỏ qua")
        return
    if local_dir is not None and local_dir.is_dir() and copy_local_beth(raw, local_dir):
        return
    if (
        not (os.environ.get("KAGGLE_USERNAME") and os.environ.get("KAGGLE_KEY"))
        and not (Path.home() / ".kaggle" / "kaggle.json").is_file()
    ):
        raise SystemExit(
            "Thiếu token Kaggle. Đặt KAGGLE_USERNAME + KAGGLE_KEY (kaggle.com → Settings → API → Create New Token) "
            "hoặc chép kaggle.json vào ~/.kaggle/. Nhớ bấm 'I Understand and Accept' trên trang dataset BETH."
        )
    ensure_module("kaggle", "kaggle>=1.6")
    from kaggle.api.kaggle_api_extended import KaggleApi

    api = KaggleApi()
    api.authenticate()
    dest.mkdir(parents=True, exist_ok=True)
    stash = cache / "beth"
    stash.mkdir(parents=True, exist_ok=True)
    for name in BETH_FILES:
        if (stash / name).is_file() and not force:
            log(f"BETH {name}: dùng bản cache")
        else:
            log(f"tải BETH {name} …")
            api.dataset_download_file(BETH_DATASET, name, path=str(stash), force=True, quiet=False)
            zipped = stash / f"{name}.zip"
            if zipped.is_file():
                with zipfile.ZipFile(zipped) as zf:
                    zf.extractall(stash)
                zipped.unlink()
        if not (stash / name).is_file():
            raise SystemExit(f"Không tải được {name} – kiểm tra đã chấp nhận điều khoản dataset trên Kaggle chưa")
        shutil.copy2(stash / name, dest / name)
    log(f"BETH xong: {dest}")


# ---------------------------------------------------------------- EVTX-ATTACK-SAMPLES
def fetch_evtx(raw: Path, force: bool) -> None:
    dest = raw / "evtx_attack"
    if dest.is_dir() and any(dest.rglob("*.evtx")) and not force:
        log("EVTX-ATTACK-SAMPLES đã có – bỏ qua")
        return
    if dest.exists():
        shutil.rmtree(dest)
    if not shutil.which("git"):
        raise SystemExit("Cần git để clone EVTX-ATTACK-SAMPLES")
    log("clone EVTX-ATTACK-SAMPLES (~66 MB) …")
    subprocess.check_call(["git", "clone", "-q", "--depth", "1", EVTX_REPO, str(dest)])
    log(f"EVTX xong: {sum(1 for _ in dest.rglob('*.evtx'))} tệp .evtx")


# ---------------------------------------------------------------- checksums
def write_checksums(raw: Path) -> Path:
    files = sorted([*(raw / "lmd2023").glob("*.csv"), *(raw / "beth").glob("labelled_*.csv")])
    lines = [f"{sha256_of(p)}  {p.relative_to(raw).as_posix()}" for p in files]
    out = raw / "CHECKSUMS.txt"
    out.write_text("\n".join(lines) + ("\n" if lines else ""), encoding="utf-8")
    log(f"ghi {out} ({len(lines)} tệp)")
    return out


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--raw-dir", type=Path, default=ROOT / "data" / "raw")
    parser.add_argument("--cache-dir", type=Path, default=ROOT / "data" / "cache", help="giữ tệp nén đã tải")
    parser.add_argument("--only", nargs="+", choices=SOURCES, default=list(SOURCES))
    parser.add_argument("--force", action="store_true", help="tải lại kể cả khi đã có")
    parser.add_argument("--beth-dir", type=Path, help="thư mục có sẵn 3 tệp BETH (vd. /kaggle/input), khỏi cần token")
    args = parser.parse_args(argv)
    raw: Path = args.raw_dir.resolve()
    raw.mkdir(parents=True, exist_ok=True)
    if "evtx" in args.only:
        fetch_evtx(raw, args.force)
    if "lmd2023" in args.only:
        fetch_lmd(raw, args.cache_dir.resolve(), args.force)
    if "beth" in args.only:
        fetch_beth(raw, args.cache_dir.resolve(), args.force, args.beth_dir)
    write_checksums(raw)
    log("xong. Bước tiếp: python -m pipeline.data build --config configs/bench.yaml")
    return 0


if __name__ == "__main__":
    sys.exit(main())
