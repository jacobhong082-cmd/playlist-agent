"""승인 카드용 장면 한 장: 곡마다 영상 가운데 장면 1컷을 번호와 함께 4열 격자로 붙입니다.
사용: python music/real/scene_grid.py <회차.json> <clips 폴더> <출력.jpg>"""
import json, subprocess, sys
from pathlib import Path
from PIL import Image, ImageDraw

ep = json.load(open(sys.argv[1]))
clips, out = Path(sys.argv[2]), Path(sys.argv[3])
W, H, COLS = 480, 270, 4
songs = ep["songs"]
rows = (len(songs) + COLS - 1) // COLS
sheet = Image.new("RGB", (COLS * W, rows * H), (15, 15, 15))
for i, s in enumerate(songs):
    src = clips / f"{s.get('clip')}.mp4"
    if not src.exists():
        continue
    d = float(subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", str(src)],
                             capture_output=True, text=True).stdout.strip() or 0)
    tmp = out.with_name(f"_g{i}.jpg")
    subprocess.run(["ffmpeg", "-y", "-v", "error", "-ss", f"{max(0.5, min(d, 24) / 2):.2f}", "-i", str(src), "-frames:v", "1",
                    "-vf", f"scale={W}:{H}:force_original_aspect_ratio=increase,crop={W}:{H}", str(tmp)])
    if tmp.exists():
        x, y = (i % COLS) * W, (i // COLS) * H
        sheet.paste(Image.open(tmp), (x, y))
        dr = ImageDraw.Draw(sheet)
        dr.rectangle([x, y, x + 34, y + 24], fill=(0, 0, 0))
        dr.text((x + 6, y + 5), f"{i + 1:02d}", fill=(255, 230, 160))
        tmp.unlink()
sheet.save(out, quality=82)
print("scene grid:", out)
