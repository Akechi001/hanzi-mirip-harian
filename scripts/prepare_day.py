#!/usr/bin/env python3
"""
Menyiapkan konteks kurikulum harian TANPA BATAS (infinite daily progression).
- Menentukan nomor hari berikutnya (`next_day = last_completed_day + 1`).
- Mengambil materi kemarin (`day - 1`) sebagai bahan wajib Soal Review Kemarin.
- Mengecek apakah `next_day` sudah ada di antrean `data/curriculum.json`:
  * Jika ada, gunakan topik tersebut.
  * Jika sisa antrean <= 5 hari ATAU `next_day` melebihi antrean awal, menginstruksikan AI Agent
    untuk men-generate pasangan/keluarga Hanzi mirip (形近字 / 形声字) baru yang BELUM PERNAH dipakai
    (dicek terhadap daftar `used_chars_sets`) sehingga pelajaran berjalan tiap hari tanpa henti selamanya.
"""

import json
from datetime import datetime
from pathlib import Path

ROOT_DIR = Path(__file__).resolve().parent.parent
STATE_PATH = ROOT_DIR / "data" / "state.json"
CURRICULUM_PATH = ROOT_DIR / "data" / "curriculum.json"
LESSONS_DIR = ROOT_DIR / "docs" / "lessons"


def main():
    state = json.loads(STATE_PATH.read_text(encoding="utf-8"))
    curriculum = json.loads(CURRICULUM_PATH.read_text(encoding="utf-8"))

    today_str = datetime.now().strftime("%Y-%m-%d")
    last_day = int(state.get("last_completed_day", 0))
    next_day = last_day + 1

    # Kumpulkan seluruh kombinasi karakter yang sudah ada agar tidak pernah duplikat
    by_day = {int(item["day"]): item for item in curriculum}
    used_groups = ["/".join(item["chars"]) for item in curriculum]
    used_individual_chars = sorted({ch for item in curriculum for ch in item["chars"]})

    yesterday_lesson = None
    if last_day >= 1:
        y_path = LESSONS_DIR / f"day-{last_day:02d}.json"
        if y_path.exists():
            y_data = json.loads(y_path.read_text(encoding="utf-8"))
            yesterday_lesson = {
                "day": y_data["day"],
                "title": y_data["title"],
                "characters": [
                    {
                        "char": c["char"],
                        "pinyin": c["pinyin"],
                        "meaning": c["meaning"],
                        "key_feature": c.get("key_feature", ""),
                    }
                    for c in y_data.get("characters", [])
                ],
                "golden_rule": y_data.get("golden_rule", ""),
            }

    max_queued_day = max(by_day.keys()) if by_day else 0
    remaining_queue = max_queued_day - next_day

    today_topic = by_day.get(next_day)
    needs_curriculum_refill = remaining_queue < 5 or today_topic is None

    # Tentukan progresi level otomatis untuk hari > 60 (tanpa batas!)
    if next_day <= 15:
        suggested_level = "HSK 1-2"
    elif next_day <= 45:
        suggested_level = "HSK 2-3"
    elif next_day <= 90:
        suggested_level = "HSK 4"
    elif next_day <= 180:
        suggested_level = "HSK 5"
    elif next_day <= 300:
        suggested_level = "HSK 6"
    else:
        suggested_level = "HSK 6-9 / Mahir"

    report = {
        "today_date": today_str,
        "already_sent_today": state.get("last_sent_date") == today_str,
        "next_day": next_day,
        "lesson_file_target": f"docs/lessons/day-{next_day:02d}.json",
        "card_file_target": f"docs/cards/day-{next_day:02d}.png",
        "today_topic_from_queue": today_topic,
        "needs_curriculum_expansion": needs_curriculum_refill,
        "expansion_instruction": (
            f"Antrean kurikulum tersisa {max(0, remaining_queue)} hari. Tambahkan minimal 10 paket pasangan/trio "
            f"Hanzi mirip (形近字) baru setingkat {suggested_level} ke data/curriculum.json yang BELUM ADA di `used_groups`!"
            if needs_curriculum_refill
            else "Antrean kurikulum masih cukup, tidak perlu isi ulang hari ini."
        ),
        "yesterday_for_review_quiz": yesterday_lesson,
        "total_queued_days": len(curriculum),
        "used_groups": used_groups,
        "total_unique_chars_in_queue": len(used_individual_chars),
    }
    print(json.dumps(report, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
