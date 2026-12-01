"""Log Sender (UC-09): bắn sự kiện endpoint_event vào POST /api/v1/ingest.

Ví dụ:
  python tools/log_sender.py --url http://localhost:8081/api/v1/ingest --token "$INGEST_TOKEN" \
      --track W --file samples/live_windows.jsonl --rate 20
  python tools/log_sender.py --track W --generate 200 --rate 20     # tự sinh sự kiện mẫu (có ~5% đáng ngờ)

Tệp vào: JSON Lines (mỗi dòng một sự kiện) hoặc mảng JSON. Trường `ts` thiếu → dùng thời điểm hiện tại.
Chỉ dùng thư viện chuẩn để chạy được ở mọi máy.
"""

from __future__ import annotations

import argparse
import json
import os
import random
import sys
import time
import urllib.error
import urllib.request
from datetime import UTC, datetime
from pathlib import Path

MAX_BATCH = 500

NORMAL_PROCS = [
    ("explorer.exe", "userinit.exe", "C:\\Windows\\explorer.exe"),
    ("chrome.exe", "explorer.exe", '"C:\\Program Files\\Google\\Chrome\\Application\\chrome.exe" --type=renderer'),
    ("svchost.exe", "services.exe", "C:\\Windows\\system32\\svchost.exe -k netsvcs -p"),
    ("outlook.exe", "explorer.exe", '"C:\\Program Files\\Microsoft Office\\OUTLOOK.EXE"'),
    ("notepad.exe", "explorer.exe", "notepad.exe C:\\Users\\Public\\notes.txt"),
]
SUSPICIOUS = [
    (
        "powershell.exe",
        "winword.exe",
        "powershell -nop -w hidden -enc JABjAGwAaQBlAG4AdAAgAD0AIABOAGUAdwAtAE8AYgBqAGUAYwB0",
        "1",
    ),
    (
        "rundll32.exe",
        "cmd.exe",
        "rundll32.exe C:\\Windows\\System32\\comsvcs.dll, MiniDump 624 C:\\temp\\l.dmp full",
        "10",
    ),
    ("psexec.exe", "cmd.exe", "psexec.exe \\\\10.0.0.12 -u admin -s cmd.exe", "1"),
    (
        "reg.exe",
        "cmd.exe",
        "reg add HKCU\\Software\\Microsoft\\Windows\\CurrentVersion\\Run /v upd /d C:\\temp\\u.exe",
        "13",
    ),
]


def now_iso() -> str:
    return datetime.now(UTC).isoformat(timespec="milliseconds").replace("+00:00", "Z")


def generate_event(track: str, rng: random.Random) -> dict:
    host = f"h_live{rng.randrange(16):04x}"
    user = f"u_live{rng.randrange(8):04x}"
    if track == "L":
        return {
            "ts": now_iso(),
            "host_id": host,
            "os_family": "linux",
            "log_channel": "ebpf",
            "event_category": "process",
            "event_code": rng.choice(["execve", "openat", "close", "connect"]),
            "user": user,
            "process_name": rng.choice(["sshd", "bash", "systemd", "cron"]),
            "parent_process_name": "systemd",
            "command_line": "",
            "num_args": rng.randrange(1, 4),
        }
    if rng.random() < 0.05:
        proc, parent, cmd, code = rng.choice(SUSPICIOUS)
        target = "lsass.exe" if code == "10" else None
    else:
        proc, parent, cmd = rng.choice(NORMAL_PROCS)
        code, target = "1", None
    return {
        "ts": now_iso(),
        "host_id": host,
        "os_family": "windows",
        "log_channel": "sysmon",
        "event_category": "process",
        "event_code": code,
        "user": user,
        "process_name": proc,
        "parent_process_name": parent,
        "command_line": cmd,
        "target": target,
        "num_args": len(cmd.split()),
    }


def load_events(path: Path) -> list[dict]:
    text = path.read_text(encoding="utf-8-sig").strip()
    if text.startswith("["):
        return json.loads(text)
    return [json.loads(line) for line in text.splitlines() if line.strip()]


def post_batch(url: str, token: str, track: str, events: list[dict]) -> dict:
    body = json.dumps({"track": track, "events": events}).encode("utf-8")
    req = urllib.request.Request(
        url, data=body, method="POST", headers={"Content-Type": "application/json", "X-Ingest-Token": token}
    )
    with urllib.request.urlopen(req, timeout=10) as resp:
        return json.loads(resp.read().decode("utf-8"))


def main() -> int:
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(encoding="utf-8", errors="replace")
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--url", default=os.environ.get("INGEST_URL", "http://localhost:8081/api/v1/ingest"))
    ap.add_argument("--token", default=os.environ.get("INGEST_TOKEN"))
    ap.add_argument("--track", choices=["W", "L"], default="W")
    ap.add_argument("--file", type=Path)
    ap.add_argument("--generate", type=int, default=0, help="số sự kiện tự sinh nếu không có --file")
    ap.add_argument("--rate", type=float, default=20.0, help="sự kiện/giây")
    ap.add_argument("--batch", type=int, default=20)
    ap.add_argument("--seed", type=int, default=42)
    args = ap.parse_args()

    if not args.token:
        print("Thiếu --token hoặc biến môi trường INGEST_TOKEN", file=sys.stderr)
        return 2
    rng = random.Random(args.seed)
    if args.file:
        events = load_events(args.file)
    else:
        events = [generate_event(args.track, rng) for _ in range(args.generate or 100)]
    batch_size = max(1, min(args.batch, MAX_BATCH))
    sent = accepted = 0
    for i in range(0, len(events), batch_size):
        batch = [dict(e, ts=e.get("ts") or now_iso()) for e in events[i : i + batch_size]]
        if not args.file:
            for e in batch:
                e["ts"] = now_iso()
        try:
            result = post_batch(args.url, args.token, args.track, batch)
        except urllib.error.HTTPError as exc:
            print(f"HTTP {exc.code}: {exc.read().decode('utf-8', 'replace')[:300]}", file=sys.stderr)
            return 1
        except urllib.error.URLError as exc:
            print(f"Không kết nối được {args.url}: {exc.reason}", file=sys.stderr)
            return 1
        sent += len(batch)
        accepted += int(result.get("accepted", 0))
        rejected = result.get("rejected") or []
        print(f"gửi {sent}/{len(events)} – accepted {result.get('accepted')} rejected {len(rejected)}")
        for r in rejected[:5]:
            print(f"  bị từ chối #{r.get('index')}: {r.get('reason')}")
        time.sleep(len(batch) / max(args.rate, 0.1))
    print(f"Xong: {accepted}/{sent} sự kiện được nhận")
    return 0


if __name__ == "__main__":
    sys.exit(main())
