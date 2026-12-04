#!/usr/bin/env python3
"""
Memperbarui docs/lessons/manifest.json dan opsional menandai hari selesai di data/state.json
setelah materi berhasil dikirim ke Grup WhatsApp.
"""

import argparse
import json
from datetime import datetime
from pathlib import Path

ROOT_DIR = Path(__file__).resolve().parent.parent
STATE_PATH = ROOT_DIR / "data" / "state.json"
LESSONS_DIR = ROOT_DIR / "docs" / "lessons"
MANIFEST_PATH = LESSONS_DIR / "manifest.json"


def sync_manifest() -> dict:
    lesson_files = sorted(
        [p for p in LESSONS_DIR.glob("day-*.json") if p.name != "manifest.json"],
        key=lambda p: int(p.stem.split("-")[1]),
    )
    entries = []
    latest_day = 0
    for lf in lesson_files:
        data = json.loads(lf.read_text(encoding="utf-8"))
        d = int(data["day"])
        latest_day = max(latest_day, d)
        entries.append(
            {
                "day": d,
                "title": data["title"],
                "subtitle": data.get("subtitle", ""),
                "level": data.get("level", ""),
                "file": f"lessons/{lf.name}",
            }
        )
    manifest = {"latest_day": latest_day, "lessons": entries}
    MANIFEST_PATH.write_text(json.dumps(manifest, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return manifest


def mark_completed(day: int):
    lesson_path = LESSONS_DIR / f"day-{day:02d}.json"
    if not lesson_path.exists():
        raise FileNotFoundError(f"Materi belum ada: {lesson_path}")
    lesson = json.loads(lesson_path.read_text(encoding="utf-8"))
    state = json.loads(STATE_PATH.read_text(encoding="utf-8"))

    today_str = datetime.now().strftime("%Y-%m-%d")
    state["last_completed_day"] = max(int(state.get("last_completed_day", 0)), day)
    state["last_sent_date"] = today_str
    state["yesterday_summary"] = {
        "day": day,
        "title": lesson["title"],
        "chars": [c["char"] for c in lesson.get("characters", [])],
        "golden_rule": lesson.get("golden_rule", ""),
    }
    history = state.get("history", [])
    if not any(h.get("day") == day for h in history):
        history.append({"day": day, "title": lesson["title"], "sent_at": datetime.now().isoformat(timespec="seconds")})
    state["history"] = history[-90:]  # simpan 90 log terakhir agar file tetap ramping
    STATE_PATH.write_text(json.dumps(state, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(f"OK: State diperbarui -> last_completed_day={state['last_completed_day']} ({today_str})")


def main():
    parser = argparse.ArgumentParser(description="Sinkronisasi manifest.json dan update state.json")
    parser.add_argument("--sync-manifest", action="store_true", help="Perbarui docs/lessons/manifest.json")
    parser.add_argument("--complete-day", type=int, help="Tandai nomor hari ini sudah terkirim ke WA")
    args = parser.parse_args()

    if args.sync_manifest:
        m = sync_manifest()
        print(f"OK: Manifest diperbarui ({len(m['lessons'])} edisi, terbaru Hari #{m['latest_day']})")
    if args.complete_day is not None:
        sync_manifest()
        mark_completed(args.complete_day)


if __name__ == "__main__":
    main()
