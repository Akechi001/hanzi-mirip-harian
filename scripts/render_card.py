#!/usr/bin/env python3
"""
Merender kartu infografis harian Hanzi Mirip (1080x1350 px) menggunakan Google Chrome Headless.
Menyimpan hasil PNG ke docs/cards/day-XX.png (untuk CDN GitHub Pages & WAHA URL) serta output/cards/day-XX.png.
"""

import argparse
import html
import json
import subprocess
import tempfile
from pathlib import Path

ROOT_DIR = Path(__file__).resolve().parent.parent
CHROME_BIN = "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome"


def build_card_html(lesson: dict) -> str:
    day = lesson["day"]
    level = html.escape(lesson.get("level", "HSK"))
    title = html.escape(lesson["title"])
    subtitle = html.escape(lesson.get("subtitle", ""))
    golden_rule = html.escape(lesson.get("golden_rule", ""))
    chars = lesson["characters"]
    count = len(chars)

    if count == 2:
        grid_cols = "1fr 1fr"
        hanzi_size = "168px"
        box_size = "210px"
    elif count == 3:
        grid_cols = "1fr 1fr 1fr"
        hanzi_size = "136px"
        box_size = "174px"
    else:
        grid_cols = "1fr 1fr"
        hanzi_size = "112px"
        box_size = "144px"

    cards_html = []
    for item in chars:
        ch = html.escape(item["char"])
        pinyin = html.escape(item["pinyin"])
        meaning = html.escape(item["meaning"])
        key_feature = html.escape(item.get("key_feature", ""))
        mnemonic = html.escape(item.get("mnemonic", ""))
        accent = html.escape(item.get("accent", "#2563eb"))

        ex_parts = []
        for ex in item.get("examples", [])[:2]:
            w = html.escape(ex["word"])
            p = html.escape(ex["pinyin"])
            m = html.escape(ex["meaning"])
            ex_parts.append(
                f'<div class="ex-row"><span class="ex-word">{w}</span> '
                f'<span class="ex-pin">({p})</span> — <span class="ex-mean">{m}</span></div>'
            )
        examples_block = "".join(ex_parts)

        cards_html.append(f"""
        <div class="char-card" style="border-top: 7px solid {accent};">
          <div class="char-top">
            <div class="mizige" style="width:{box_size}; height:{box_size}; border-color:{accent}55;">
              <svg class="mizige-lines" viewBox="0 0 100 100" preserveAspectRatio="none">
                <line x1="50" y1="0" x2="50" y2="100" stroke="{accent}" stroke-opacity="0.22" stroke-dasharray="3,3" stroke-width="1"/>
                <line x1="0" y1="50" x2="100" y2="50" stroke="{accent}" stroke-opacity="0.22" stroke-dasharray="3,3" stroke-width="1"/>
                <line x1="0" y1="0" x2="100" y2="100" stroke="{accent}" stroke-opacity="0.13" stroke-dasharray="3,3" stroke-width="1"/>
                <line x1="100" y1="0" x2="0" y2="100" stroke="{accent}" stroke-opacity="0.13" stroke-dasharray="3,3" stroke-width="1"/>
              </svg>
              <span class="hanzi-glyph" style="font-size:{hanzi_size}; color:#1c1917;">{ch}</span>
            </div>
            <div class="pinyin-badge" style="background:{accent}18; color:{accent};">{pinyin}</div>
            <div class="meaning-title">{meaning}</div>
          </div>

          <div class="feature-pill" style="background:{accent}12; border-left: 4px solid {accent};">
            {key_feature}
          </div>

          <div class="mnemonic-text">
            <strong>💡 Trik Ingat:</strong> {mnemonic}
          </div>

          <div class="examples-box">
            <div class="ex-header">CONTOH KATA</div>
            {examples_block}
          </div>
        </div>
        """)

    cards_joined = "\n".join(cards_html)

    return f"""<!DOCTYPE html>
<html lang="id">
<head>
<meta charset="UTF-8">
<style>
  * {{ box-sizing: border-box; margin: 0; padding: 0; }}
  html, body {{
    width: 1080px;
    height: 1350px;
    overflow: hidden;
    background: #faf7f2;
    color: #1c1917;
    font-family: -apple-system, BlinkMacSystemFont, "SF Pro Display", "Helvetica Neue", Arial, sans-serif;
  }}
  .canvas {{
    width: 1080px;
    height: 1350px;
    padding: 48px 52px;
    display: flex;
    flex-direction: column;
    justify-content: space-between;
    background:
      radial-gradient(circle at 92% 8%, rgba(217, 119, 6, 0.08) 0%, transparent 40%),
      radial-gradient(circle at 8% 92%, rgba(37, 99, 235, 0.08) 0%, transparent 40%),
      #faf7f2;
  }}
  .header {{
    display: flex;
    align-items: center;
    justify-content: space-between;
    border-bottom: 2px solid #e7e0d6;
    padding-bottom: 24px;
  }}
  .badge-row {{
    display: flex;
    align-items: center;
    gap: 12px;
    margin-bottom: 10px;
  }}
  .day-pill {{
    background: #1c1917;
    color: #faf7f2;
    font-size: 20px;
    font-weight: 700;
    padding: 6px 16px;
    border-radius: 999px;
    letter-spacing: 0.4px;
  }}
  .level-pill {{
    background: #e7e0d6;
    color: #44403c;
    font-size: 19px;
    font-weight: 700;
    padding: 6px 15px;
    border-radius: 999px;
  }}
  .series-tag {{
    font-size: 19px;
    font-weight: 600;
    color: #78716c;
  }}
  .main-title {{
    font-size: 54px;
    font-weight: 800;
    letter-spacing: -0.5px;
    color: #1c1917;
    line-height: 1.15;
    font-family: "Songti SC", "STSong", "Hiragino Sans GB", serif;
  }}
  .sub-title {{
    font-size: 24px;
    font-weight: 600;
    color: #57534e;
    margin-top: 6px;
  }}
  .stamp {{
    width: 86px;
    height: 86px;
    border: 3px solid #b91c1c;
    border-radius: 14px;
    color: #b91c1c;
    display: flex;
    flex-direction: column;
    align-items: center;
    justify-content: center;
    font-family: "Songti SC", "STHeiti", serif;
    font-weight: 800;
    font-size: 26px;
    line-height: 1.15;
    transform: rotate(-4deg);
    background: rgba(185, 28, 28, 0.04);
    flex-shrink: 0;
  }}
  .cards-grid {{
    display: grid;
    grid-template-columns: {grid_cols};
    gap: 24px;
    flex: 1;
    margin: 28px 0;
    align-items: stretch;
  }}
  .char-card {{
    background: #ffffff;
    border-radius: 24px;
    padding: 26px 22px;
    box-shadow: 0 10px 28px rgba(28, 25, 23, 0.06);
    border: 1px solid #ede7dd;
    display: flex;
    flex-direction: column;
    justify-content: space-between;
  }}
  .char-top {{
    display: flex;
    flex-direction: column;
    align-items: center;
    text-align: center;
  }}
  .mizige {{
    position: relative;
    border: 2px solid #d6d3d1;
    border-radius: 16px;
    background: #fffdf9;
    display: flex;
    align-items: center;
    justify-content: center;
    margin-bottom: 14px;
  }}
  .mizige-lines {{
    position: absolute;
    inset: 0;
    width: 100%;
    height: 100%;
  }}
  .hanzi-glyph {{
    position: relative;
    z-index: 2;
    font-family: "Songti SC", "STSong", "Kaiti SC", "Hiragino Sans GB", "STHeiti", serif;
    font-weight: 600;
    line-height: 1;
  }}
  .pinyin-badge {{
    font-size: 26px;
    font-weight: 800;
    padding: 4px 18px;
    border-radius: 999px;
    margin-bottom: 8px;
  }}
  .meaning-title {{
    font-size: 26px;
    font-weight: 800;
    color: #1c1917;
    line-height: 1.2;
  }}
  .feature-pill {{
    padding: 11px 14px;
    border-radius: 10px;
    font-size: 19px;
    font-weight: 700;
    color: #292524;
    line-height: 1.35;
    margin: 14px 0 10px;
  }}
  .mnemonic-text {{
    font-size: 19px;
    line-height: 1.45;
    color: #44403c;
    flex: 1;
  }}
  .examples-box {{
    margin-top: 14px;
    padding-top: 12px;
    border-top: 1.5px dashed #e7e0d6;
  }}
  .ex-header {{
    font-size: 14px;
    font-weight: 800;
    letter-spacing: 1px;
    color: #a8a29e;
    margin-bottom: 6px;
  }}
  .ex-row {{
    font-size: 18px;
    line-height: 1.45;
    color: #292524;
  }}
  .ex-word {{
    font-family: "Songti SC", "Hiragino Sans GB", "STHeiti", serif;
    font-weight: 700;
    font-size: 21px;
  }}
  .ex-pin {{
    color: #78716c;
  }}
  .golden-box {{
    background: #1c1917;
    color: #faf7f2;
    border-radius: 22px;
    padding: 24px 30px;
    display: flex;
    align-items: center;
    gap: 20px;
  }}
  .golden-icon {{
    font-size: 40px;
    flex-shrink: 0;
  }}
  .golden-label {{
    font-size: 16px;
    font-weight: 800;
    text-transform: uppercase;
    letter-spacing: 1.2px;
    color: #fbbf24;
    margin-bottom: 4px;
  }}
  .golden-text {{
    font-size: 22px;
    font-weight: 600;
    line-height: 1.4;
    color: #f5f5f4;
  }}
</style>
</head>
<body>
  <div class="canvas">
    <div class="header">
      <div>
        <div class="badge-row">
          <span class="day-pill">HARI #{day:02d}</span>
          <span class="level-pill">{level}</span>
          <span class="series-tag">Seri Bedah Hanzi Mirip • 形近字</span>
        </div>
        <div class="main-title">{title}</div>
        <div class="sub-title">{subtitle}</div>
      </div>
      <div class="stamp">形近<br/>辨析</div>
    </div>

    <div class="cards-grid">
      {cards_joined}
    </div>

    <div class="golden-box">
      <div class="golden-icon">🎯</div>
      <div>
        <div class="golden-label">Kunci Pembeda Utama</div>
        <div class="golden-text">{golden_rule}</div>
      </div>
    </div>
  </div>
</body>
</html>
"""


def render_card(day: int) -> Path:
    lesson_path = ROOT_DIR / "docs" / "lessons" / f"day-{day:02d}.json"
    if not lesson_path.exists():
        raise FileNotFoundError(f"Materi tidak ditemukan: {lesson_path}")

    lesson = json.loads(lesson_path.read_text(encoding="utf-8"))
    html_content = build_card_html(lesson)

    docs_cards_dir = ROOT_DIR / "docs" / "cards"
    out_cards_dir = ROOT_DIR / "output" / "cards"
    docs_cards_dir.mkdir(parents=True, exist_ok=True)
    out_cards_dir.mkdir(parents=True, exist_ok=True)

    target_png = docs_cards_dir / f"day-{day:02d}.png"
    backup_png = out_cards_dir / f"day-{day:02d}.png"

    with tempfile.NamedTemporaryFile("w", suffix=".html", delete=False, encoding="utf-8") as tmp:
        tmp.write(html_content)
        tmp_html_path = Path(tmp.name)

    try:
        cmd = [
            CHROME_BIN,
            "--headless=new",
            "--disable-gpu",
            "--hide-scrollbars",
            "--force-device-scale-factor=1",
            "--window-size=1080,1350",
            f"--screenshot={target_png}",
            f"file://{tmp_html_path}",
        ]
        subprocess.run(cmd, check=True, capture_output=True, text=True)
        backup_png.write_bytes(target_png.read_bytes())
    finally:
        tmp_html_path.unlink(missing_ok=True)

    print(f"OK: Kartu infografis berhasil dibuat -> {target_png} ({target_png.stat().st_size} bytes)")
    return target_png


def main():
    parser = argparse.ArgumentParser(description="Render kartu PNG Hanzi Mirip Harian")
    parser.add_argument("--day", type=int, required=True, help="Nomor hari (misal: 1)")
    args = parser.parse_args()
    render_card(args.day)


if __name__ == "__main__":
    main()
