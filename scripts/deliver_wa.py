#!/usr/bin/env python3
"""
Menyusun pesan pelajaran WhatsApp terstruktur dari docs/lessons/day-XX.json
dan mengirimkannya beserta kartu infografis PNG ke Grup WhatsApp melalui:
  - Mode "n8n" (default): POST ke n8n Webhook (`https://n8n.kanshi.biz.id/webhook/hanzi-daily-lesson`)
    yang meneruskan gambar + caption ke WAHA menggunakan kredensial terenkripsi di n8n.
  - Mode "waha": POST langsung ke endpoint `/api/sendImage` WAHA.
"""

from __future__ import annotations

import argparse
import base64
import json
import os
import urllib.error
import urllib.request
from pathlib import Path

ROOT_DIR = Path(__file__).resolve().parent.parent


def load_env(env_path: Path) -> dict:
    cfg = {}
    if env_path.exists():
        for raw_line in env_path.read_text(encoding="utf-8").splitlines():
            line = raw_line.strip()
            if not line or line.startswith("#") or "=" not in line:
                continue
            k, v = line.split("=", 1)
            cfg[k.strip()] = v.strip().strip('"').strip("'")
    for k, v in os.environ.items():
        if k in {
            "DELIVERY_MODE",
            "N8N_WEBHOOK_URL",
            "WAHA_BASE_URL",
            "WAHA_API_KEY",
            "WAHA_SESSION",
            "WA_GROUP_ID",
            "WIDGET_BASE_URL",
        }:
            cfg[k] = v
    return cfg


def build_wa_caption(lesson: dict, widget_base_url: str) -> str:
    """
    Menyusun caption ringkas & tajam (< 1024 karakter agar aman di semua engine WAHA/WhatsApp)
    yang melengkapi Kartu Infografis PNG di atasnya tanpa mengulang isi poster secara berlebihan.
    """
    day = int(lesson["day"])
    padded = f"{day:02d}"
    level = lesson.get("level", "HSK")
    title = lesson["title"]

    rev = lesson["review"]
    rev_tag = "1️⃣ *Pemanasan:*" if rev.get("is_warmup") else "1️⃣ *Review Kemarin:*"
    letters = ["A", "B", "C", "D"]
    opts_inline = "  ".join(
        [f"*{letters[i]}.* {o['char']}" for i, o in enumerate(rev["options"][:4])]
    )
    rev_ans = next(
        (f"{letters[i]}. {o['char']}" for i, o in enumerate(rev["options"][:4]) if o.get("is_correct")),
        "",
    )

    lines = [
        f"🏮 *HANZI MIRIP #{padded}* ({level}) — *{title}*",
        "",
        f"{rev_tag} {rev['question']}",
        f"👉 {opts_inline}",
        "",
        "2️⃣ *Materi Hari Ini:*",
        "Lihat bedah goresan & jembatan keledai pada kartu gambar di atas! 👆",
        f"🎯 _{lesson.get('golden_rule', '')}_",
        "",
        "3️⃣ *Tes Pemakaian Kalimat:*",
    ]

    ans_parts = []
    for idx, q in enumerate(lesson["usage_quiz"], start=1):
        opts_slash = "/".join(q["choices"])
        lines.append(f"*{idx}.* {q['sentence_prefix']}【？】{q['sentence_suffix']} ({opts_slash})")
        lines.append(f"   _{q['translation']}_")
        ans_parts.append(f"{idx}={q['answer']}")

    widget_url = f"{widget_base_url.rstrip('/')}/?day={day}"
    lines.extend(
        [
            "",
            "🎮 *Widget Overlay, Audio 🔊 & Kanvas Tulis:*",
            widget_url,
            "." + ("\n." * 4),
            f"🔑 *Kunci:* Review: *{rev_ans}* | Kalimat: *{', '.join(ans_parts)}*",
        ]
    )

    return "\n".join(lines)


def post_json(url: str, payload: dict, headers: dict | None = None) -> dict:
    req_headers = {"Content-Type": "application/json", "Accept": "application/json"}
    if headers:
        req_headers.update(headers)
    data = json.dumps(payload, ensure_ascii=False).encode("utf-8")
    req = urllib.request.Request(url, data=data, headers=req_headers, method="POST")
    try:
        with urllib.request.urlopen(req, timeout=45) as resp:
            raw = resp.read().decode("utf-8", errors="replace")
            return {"status": resp.status, "body": json.loads(raw) if raw.strip().startswith("{") else raw}
    except urllib.error.HTTPError as e:
        err_body = e.read().decode("utf-8", errors="replace")
        raise RuntimeError(f"HTTP {e.code} dari {url}: {err_body}") from e


def main():
    parser = argparse.ArgumentParser(description="Kirim pelajaran Hanzi Mirip harian ke Grup WhatsApp")
    parser.add_argument("--day", type=int, required=True, help="Nomor hari yang akan dikirim")
    parser.add_argument("--dry-run", action="store_true", help="Tampilkan preview pesan & payload tanpa mengirim")
    parser.add_argument("--use-url-only", action="store_true", help="Gunakan URL gambar GitHub Pages tanpa base64")
    args = parser.parse_args()

    cfg = load_env(ROOT_DIR / ".env")
    mode = cfg.get("DELIVERY_MODE", "n8n").lower()
    widget_base = cfg.get("WIDGET_BASE_URL", "https://akechi001.github.io/hanzi-mirip-harian")
    session = cfg.get("WAHA_SESSION", "default")
    chat_id = cfg.get("WA_GROUP_ID", "")

    padded = f"{args.day:02d}"
    lesson_path = ROOT_DIR / "docs" / "lessons" / f"day-{padded}.json"
    card_path = ROOT_DIR / "docs" / "cards" / f"day-{padded}.png"

    if not lesson_path.exists():
        raise FileNotFoundError(f"File materi belum ada: {lesson_path}")
    if not card_path.exists():
        raise FileNotFoundError(f"Kartu PNG belum dirender: {card_path}")

    lesson = json.loads(lesson_path.read_text(encoding="utf-8"))
    caption = build_wa_caption(lesson, widget_base)
    card_url = f"{widget_base.rstrip('/')}/cards/day-{padded}.png"

    if args.use_url_only:
        file_obj = {"mimetype": "image/png", "filename": f"day-{padded}.png", "url": card_url}
    else:
        b64 = base64.b64encode(card_path.read_bytes()).decode("ascii")
        file_obj = {"mimetype": "image/png", "filename": f"day-{padded}.png", "data": b64}

    if args.dry_run:
        print("=== PREVIEW CAPTION WHATSAPP ===")
        print(caption)
        print("\n=== RINGKASAN PAYLOAD ===")
        print(
            json.dumps(
                {
                    "mode": mode,
                    "day": args.day,
                    "session": session,
                    "chatId": chat_id or "<BELUM_DIISI_DI_ENV>",
                    "card_path": str(card_path),
                    "card_bytes": card_path.stat().st_size,
                    "card_public_url": card_url,
                    "caption_length": len(caption),
                },
                ensure_ascii=False,
                indent=2,
            )
        )
        return

    if not chat_id or chat_id.startswith("120363000000000"):
        raise RuntimeError(
            "WA_GROUP_ID belum dikonfigurasi di file .env! Isi ID grup WhatsApp tujuan (contoh: 120363xxxxxx@g.us)."
        )

    if mode == "n8n":
        webhook_url = cfg.get("N8N_WEBHOOK_URL", "https://n8n.kanshi.biz.id/webhook/hanzi-daily-lesson")
        payload = {
            "day": args.day,
            "session": session,
            "chatId": chat_id,
            "caption": caption,
            "file": file_obj,
        }
        res = post_json(webhook_url, payload)
        print(f"OK [n8n -> WAHA]: Terkirim ke {chat_id} -> {res}")
    elif mode == "waha":
        base_url = cfg.get("WAHA_BASE_URL", "http://localhost:3000").rstrip("/")
        api_key = cfg.get("WAHA_API_KEY", "")
        headers = {"X-Api-Key": api_key} if api_key else {}
        payload = {
            "session": session,
            "chatId": chat_id,
            "file": file_obj,
            "caption": caption,
        }
        res = post_json(f"{base_url}/api/sendImage", payload, headers=headers)
        print(f"OK [WAHA Direct]: Terkirim ke {chat_id} -> {res}")
    else:
        raise ValueError(f"DELIVERY_MODE tidak dikenal: {mode}")


if __name__ == "__main__":
    main()
