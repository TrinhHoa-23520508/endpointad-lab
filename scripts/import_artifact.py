"""Đưa một artifact đã huấn luyện vào dashboard đang chạy: giải nén → kiểm → nạp → kích hoạt.

    python scripts/import_artifact.py path/to/<run_id>.tar.gz          # .sha256 cạnh bên được kiểm nếu có
    python scripts/import_artifact.py artifacts/<run_id>               # thư mục đã giải nén sẵn
    python scripts/import_artifact.py <run_id>.tar.gz --no-activate    # chỉ nạp, chưa kích hoạt

Mật khẩu ADMIN lấy theo thứ tự: --password, biến môi trường SEED_ADMIN_PASSWORD, dòng SEED_ADMIN_PASSWORD trong .env,
cuối cùng hỏi qua bàn phím. Mặc định gọi web nginx http://localhost:8080 (proxy /api → api:8081).
Yêu cầu: `docker compose up` đang chạy và thư mục `artifacts/` là thư mục docker compose mount (mặc định).
Chỉ dùng thư viện chuẩn (trừ bước kiểm --load cần .venv có pipeline/requirements.txt).
"""

from __future__ import annotations

import argparse
import getpass
import hashlib
import json
import os
import subprocess
import sys
import tarfile
import time
import urllib.error
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
ARTIFACTS = ROOT / "artifacts"
POLL_SECONDS = 3
IMPORT_TIMEOUT_SECONDS = 60 * 60


def log(msg: str) -> None:
    print(f"[import] {msg}", flush=True)


def sha256_of(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as fh:
        for chunk in iter(lambda: fh.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def unpack(archive: Path) -> Path:
    sidecar = archive.with_name(archive.name + ".sha256")
    if sidecar.is_file():
        expected = sidecar.read_text(encoding="utf-8").split()[0].strip().lower()
        actual = sha256_of(archive)
        if expected != actual:
            raise SystemExit(f"SHA-256 lệch: {archive.name} = {actual}, tệp .sha256 ghi {expected}")
        log("SHA-256 khớp")
    else:
        log("không có tệp .sha256 – bỏ qua kiểm toàn vẹn")
    ARTIFACTS.mkdir(exist_ok=True)
    with tarfile.open(archive, "r:gz") as tf:
        roots = {Path(m.name).parts[0] for m in tf.getmembers() if m.name not in (".", "./")}
        if len(roots) != 1:
            raise SystemExit(f"tar.gz phải chứa đúng 1 thư mục <run_id>, thấy {sorted(roots)}")
        run_id = roots.pop()
        target = ARTIFACTS / run_id
        if target.exists():
            log(f"{target} đã tồn tại – dùng bản đang có (xóa thư mục đó nếu muốn giải nén lại)")
        else:
            tf.extractall(ARTIFACTS, filter="data")
            log(f"giải nén vào {target}")
    return ARTIFACTS / run_id


def as_local_dir(source: Path) -> Path:
    if source.is_dir():
        resolved = source.resolve()
        if resolved.parent != ARTIFACTS.resolve():
            raise SystemExit(f"Thư mục artifact phải nằm ngay trong {ARTIFACTS} (thư mục docker compose mount)")
        return resolved
    if source.name.endswith(".tar.gz"):
        return unpack(source)
    raise SystemExit(f"{source}: cần thư mục artifact hoặc tệp <run_id>.tar.gz")


def validate(run_dir: Path) -> None:
    python = ROOT / ".venv" / ("Scripts/python.exe" if os.name == "nt" else "bin/python")
    python = python if python.is_file() else Path(sys.executable)
    env = {**os.environ, "PYTHONUTF8": "1"}
    for tool in (["tools/validate_artifact.py", str(run_dir), "--load"], ["tools/verify_metrics.py", str(run_dir)]):
        log(f"chạy {tool[0]} …")
        if subprocess.run([str(python), *tool], cwd=ROOT, env=env).returncode != 0:
            raise SystemExit(f"{tool[0]} FAIL – không nạp artifact lỗi (xem các dòng FAIL ở trên)")


def admin_password(cli_value: str | None) -> str:
    if cli_value:
        return cli_value
    if os.environ.get("SEED_ADMIN_PASSWORD"):
        return os.environ["SEED_ADMIN_PASSWORD"]
    env_file = ROOT / ".env"
    if env_file.is_file():
        for line in env_file.read_text(encoding="utf-8").splitlines():
            if line.startswith("SEED_ADMIN_PASSWORD="):
                return line.split("=", 1)[1].strip()
    return getpass.getpass("Mật khẩu admin: ")


class Api:
    def __init__(self, base: str) -> None:
        self.base = base.rstrip("/") + "/api/v1"
        self.token: str | None = None

    def call(self, method: str, path: str, body: dict | None = None) -> object:
        data = json.dumps(body).encode() if body is not None else None
        req = urllib.request.Request(self.base + path, data=data, method=method)
        req.add_header("Content-Type", "application/json")
        if self.token:
            req.add_header("Authorization", f"Bearer {self.token}")
        try:
            with urllib.request.urlopen(req, timeout=60) as resp:
                raw = resp.read()
        except urllib.error.HTTPError as err:
            raise SystemExit(f"{method} {path} → HTTP {err.code}: {err.read().decode(errors='replace')[:400]}") from err
        except urllib.error.URLError as err:
            raise SystemExit(f"Không gọi được {self.base} ({err.reason}). Đã `docker compose up` chưa?") from err
        return json.loads(raw) if raw else None

    def login(self, username: str, password: str) -> None:
        self.token = self.call("POST", "/auth/login", {"username": username, "password": password})["accessToken"]


def import_and_activate(api: Api, run_id: str, activate: bool) -> None:
    available = {a["runId"]: a for a in api.call("GET", "/admin/imports/available")}
    if run_id not in available:
        raise SystemExit(f"API chưa thấy {run_id} trong /artifacts. Kiểm tra docker compose mount ./artifacts.")
    existing = [i for i in api.call("GET", "/admin/imports") if i["runId"] == run_id and i["status"] == "SUCCEEDED"]
    if existing:
        job = existing[0]
        log(f"{run_id} đã nạp trước đó (import #{job['id']})")
    else:
        job = api.call("POST", "/admin/imports", {"runId": run_id})
        log(f"bắt đầu nạp import #{job['id']} …")
        deadline = time.monotonic() + IMPORT_TIMEOUT_SECONDS
        while job["status"] in ("PENDING", "RUNNING"):
            if time.monotonic() > deadline:
                raise SystemExit("Quá thời gian chờ nạp – xem `docker compose logs api`")
            time.sleep(POLL_SECONDS)
            job = next(i for i in api.call("GET", "/admin/imports") if i["id"] == job["id"])
        if job["status"] != "SUCCEEDED":
            raise SystemExit(f"Nạp thất bại: {job.get('error')}")
        log(f"nạp xong: {json.dumps(job.get('counts'), ensure_ascii=False)}")
    if activate and not job.get("active"):
        api.call("POST", f"/admin/imports/{job['id']}/activate")
        log(f"đã kích hoạt {run_id} – ml-service được nạp lại mô hình mới")
    elif job.get("active"):
        log(f"{run_id} đang là artifact kích hoạt")


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("source", type=Path, help="<run_id>.tar.gz hoặc artifacts/<run_id>")
    parser.add_argument("--api", default="http://localhost:8080", help="gốc web/API (mặc định http://localhost:8080)")
    parser.add_argument("--username", default="admin")
    parser.add_argument("--password")
    parser.add_argument("--skip-validate", action="store_true", help="bỏ kiểm validate/verify (không khuyến nghị)")
    parser.add_argument("--no-activate", action="store_true")
    args = parser.parse_args(argv)
    run_dir = as_local_dir(args.source)
    if not args.skip_validate:
        validate(run_dir)
    api = Api(args.api)
    api.login(args.username, admin_password(args.password))
    import_and_activate(api, run_dir.name, activate=not args.no_activate)
    log("xong – mở http://localhost:8080 (Tổng quan, Mô hình) để xem kết quả")
    return 0


if __name__ == "__main__":
    sys.exit(main())
