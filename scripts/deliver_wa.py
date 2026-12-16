#!/usr/bin/env python3
"""
Menyusun paket 3-pesan harian WhatsApp yang kaya & interaktif:
  1. WA Poll: Kuis Review Kemarin (bisa langsung tap vote di WA)
  2. Kartu Infografis PNG + Caption singkat penarik perhatian
  3. Pesan Teks Mendalam: Asal-usul/Etimologi kuno, Jebakan pemakaian nyata & fakta budaya,
     Bonus buka radikal keluarga huruf, 3 Tes Kalimat, dan Link Widget Interaktif (untuk cek kunci jawaban).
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


def build_review_poll(lesson: dict) -> dict:
    day = int(lesson["day"])
    rev = lesson["review"]
    prefix = "🧠 PEMANASAN HARI #01: " if rev.get("is_warmup") else f"🧠 REVIEW HARI #{day - 1:02d}: "
    question = rev["question"].strip()
    poll_name = f"{prefix}{question}"
    if len(poll_name) > 250:
        poll_name = poll_name[:247] + "..."

    options = [o["char"] for o in rev["options"][:4]]
    return {
        "name": poll_name,
        "options": options,
        "multipleAnswers": False,
    }


def build_short_image_caption(lesson: dict) -> str:
    day = int(lesson["day"])
    padded = f"{day:02d}"
    level = lesson.get("level", "HSK")
    title = lesson["title"]
    subtitle = lesson.get("subtitle", "")
    return (
        f"🏮 *BEDAH HANZI MIRIP • HARI #{padded}* ({level})\n"
        f"*{title}* — _{subtitle}_\n\n"
        f"👇 _Malas download gambar? Langsung baca daftar Hanzi + Pinyin, contoh kata, & tes kalimat di pesan bawah!_"
    )


def format_bullet_block(value) -> list[str]:
    """Merapikan list poin atau teks menjadi daftar bullet yang lega dan mudah dipindai di layar HP."""
    if not value:
        return []
    if isinstance(value, list):
        out = []
        for item in value:
            text = str(item).strip()
            if not text:
                continue
            if not text.startswith(("•", "-", "▪", "▸")):
                text = f"• {text}"
            out.append(text)
        return out
    return [str(value).strip()]


def build_deep_dive_text(lesson: dict, widget_base_url: str) -> str:
    day = int(lesson["day"])
    padded = f"{day:02d}"
    level = lesson.get("level", "HSK")
    title = lesson["title"]
    deep = lesson.get("deep_dive", {})

    lines = [f"📖 *HANZI MIRIP HARI #{padded}: {title}* ({level})"]

    for c in lesson.get("characters", []):
        ch = c["char"]
        pinyin = c["pinyin"]
        meaning = c["meaning"]
        feat = c.get("key_feature", "")
        exs = " | ".join(
            [f"*{e['word']}* ({e['pinyin']}: {e['meaning']})" for e in c.get("examples", [])[:2]]
        )
        lines.append("")
        lines.append(f"🔹 *{ch}* ({pinyin}) — *{meaning}*")
        if feat:
            lines.append(f"   • Beda: {feat}")
        if exs:
            lines.append(f"   • Contoh: {exs}")

    golden = lesson.get("golden_rule", "")
    if golden:
        lines.extend(["", f"🎯 *Kunci Cepat:* {golden}"])

    trap_lines = format_bullet_block(deep.get("real_life_trap"))
    if trap_lines:
        lines.extend(["", "⚠️ *Jebakan Pemakaian Nyata:*", *trap_lines])

    rad_lines = format_bullet_block(deep.get("radical_unlock"))
    if rad_lines:
        lines.extend(["", "🔓 *Bonus Keluarga Huruf Lain:*", *rad_lines])

    lines.extend(["", "━━━━━━━━━━━━━━━━━━━━", "✍️ *TES PEMAKAIAN KALIMAT:*"])
    for idx, q in enumerate(lesson["usage_quiz"], start=1):
        opts_slash = "/".join(q["choices"])
        lines.append(f"*{idx}.* {q['sentence_prefix']}【？】{q['sentence_suffix']}  _({opts_slash})_")
        lines.append(f"   \"{q['translation']}\"")

    widget_url = f"{widget_base_url.rstrip('/')}/?day={day}"
    lines.extend(
        [
            "",
            "🎮 *Cek Kunci Jawaban & Pembahasan + Geser Overlay, Audio 🔊 & Kanvas Tulis:*",
            f"👉 {widget_url}",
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
    parser = argparse.ArgumentParser(description="Kirim WA Poll + Kartu PNG + Bedah Mendalam ke WhatsApp")
    parser.add_argument("--day", type=int, required=True, help="Nomor hari yang akan dikirim")
    parser.add_argument("--chat-id", type=str, default=None, help="Override tujuan chatId/groupId tanpa mengubah .env")
    parser.add_argument("--dry-run", action="store_true", help="Tampilkan preview 3 pesan tanpa mengirim")
    parser.add_argument("--use-url-only", action="store_true", help="Gunakan URL gambar GitHub Pages tanpa base64")
    args = parser.parse_args()

    cfg = load_env(ROOT_DIR / ".env")
    mode = cfg.get("DELIVERY_MODE", "n8n").lower()
    widget_base = cfg.get("WIDGET_BASE_URL", "https://akechi001.github.io/hanzi-mirip-harian")
    session = cfg.get("WAHA_SESSION", "waha_8018")
    chat_id = args.chat_id or cfg.get("WA_GROUP_ID", "")

    padded = f"{args.day:02d}"
    lesson_path = ROOT_DIR / "docs" / "lessons" / f"day-{padded}.json"
    card_path = ROOT_DIR / "docs" / "cards" / f"day-{padded}.png"

    if not lesson_path.exists():
        raise FileNotFoundError(f"File materi belum ada: {lesson_path}")
    if not card_path.exists():
        raise FileNotFoundError(f"Kartu PNG belum dirender: {card_path}")

    lesson = json.loads(lesson_path.read_text(encoding="utf-8"))
    poll_obj = build_review_poll(lesson)
    caption = build_short_image_caption(lesson)
    deep_text = build_deep_dive_text(lesson, widget_base)
    card_url = f"{widget_base.rstrip('/')}/cards/day-{padded}.png"

    if args.use_url_only:
        file_obj = {"mimetype": "image/png", "filename": f"day-{padded}.png", "url": card_url}
    else:
        b64 = base64.b64encode(card_path.read_bytes()).decode("ascii")
        file_obj = {"mimetype": "image/png", "filename": f"day-{padded}.png", "data": b64}

    if args.dry_run:
        print("=== PESAN 1: WA POLL (REVIEW KEMARIN) ===")
        print(json.dumps(poll_obj, ensure_ascii=False, indent=2))
        print("\n=== PESAN 2: CAPTION SINGKAT KARTU GAMBAR ===")
        print(caption)
        print("\n=== PESAN 3: BEDAH MENDALAM + TES KALIMAT + LINK WIDGET ===")
        print(deep_text)
        print(f"\n[Info] target={chat_id}, caption_len={len(caption)}, deep_text_len={len(deep_text)}")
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
            "poll": poll_obj,
            "caption": caption,
            "text": deep_text,
            "file": file_obj,
        }
        res = post_json(webhook_url, payload)
        print(f"OK [n8n -> WAHA]: Poll + Kartu + Bedah Mendalam terkirim ke {chat_id} -> {res}")
    elif mode == "waha":
        base_url = cfg.get("WAHA_BASE_URL", "http://localhost:3000").rstrip("/")
        api_key = cfg.get("WAHA_API_KEY", "")
        headers = {"X-Api-Key": api_key} if api_key else {}
        poll_res = post_json(
            f"{base_url}/api/sendPoll",
            {"session": session, "chatId": chat_id, "poll": poll_obj},
            headers=headers,
        )
        img_res = post_json(
            f"{base_url}/api/sendImage",
            {"session": session, "chatId": chat_id, "file": file_obj, "caption": caption},
            headers=headers,
        )
        txt_res = post_json(
            f"{base_url}/api/sendText",
            {"session": session, "chatId": chat_id, "text": deep_text, "linkPreview": False},
            headers=headers,
        )
        print(f"OK [WAHA Direct]: Terkirim ke {chat_id} -> poll={poll_res}, image={img_res}, text={txt_res}")
    else:
        raise ValueError(f"DELIVERY_MODE tidak dikenal: {mode}")


if __name__ == "__main__":
    main()
