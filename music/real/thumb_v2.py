"""새 썸네일 (Jacob 12/22): 검은 여백 없이 장면을 꽉 채우고, 밝게, 큰 제목.
예전 썸네일은 시네마 화면(띠·여백 포함)에서 잘라 그림이 작고 어두웠음.
사용: python music/real/thumb_v2.py <episode.json> <clips_dir> <out_dir>
"""
import json
import subprocess
import sys
from pathlib import Path

from PIL import Image, ImageDraw, ImageFilter, ImageFont, ImageStat

FONTS = Path(__file__).parent.parent / "fonts"
W, H = 1280, 720
# 밝고 따뜻하게: 장면 그대로 + 밝기·채도 조금 올리기 (비네트·필름 질감 없음)
LOOK = {
    "xmas": "eq=brightness=0.06:gamma=1.18:saturation=1.18,colorbalance=rs=0.06:bs=-0.06:rm=0.04:bm=-0.04",
    "normal": "eq=brightness=0.05:gamma=1.15:saturation=1.12,colorbalance=rs=0.03:bs=-0.02",
}
TEXT = {  # 큰 제목, 작은 한 줄
    "ep01": ("Seoul Night Jazz", "1 HOUR  ·  WHISKEY & CITY LIGHTS"),
    "ep02": ("Christmas Coffee Shop", "1 HOUR  ·  SNOWY NIGHT JAZZ"),
    "ep03": ("Christmas by the Fireplace", "3 HOURS  ·  COZY WINTER JAZZ"),
    "ep05": ("Christmas Morning Coffee", "1 HOUR  ·  BOSSA NOVA & JAZZ"),
}


def frame(clip: Path, t: float, look: str, out: Path) -> Path:
    vf = f"scale={W}:{H}:force_original_aspect_ratio=increase,crop={W}:{H},{look}"
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-ss", str(t), "-i", str(clip), "-frames:v", "1", "-vf", vf, str(out)],
                   check=True)
    return out


def spaced(d, xy, text, font, fill, gap):
    x, y = xy
    for ch in text:
        d.text((x, y), ch, font=font, fill=fill)
        x += d.textlength(ch, font=font) + gap


def render(src: Path, title: str, sub: str, out: Path):
    img = Image.open(src).convert("RGBA")
    ov = Image.new("RGBA", img.size, (0, 0, 0, 0))
    d = ImageDraw.Draw(ov)
    for y in range(H // 2, H):  # 아래쪽만 살짝 어둡게 (글씨 읽히게), 위는 밝게 그대로
        a = int(185 * ((y - H // 2) / (H // 2)) ** 1.4)
        d.line([(0, y), (W, y)], fill=(10, 6, 4, a))
    img = Image.alpha_composite(img, ov)
    size = 92
    f = ImageFont.truetype(str(FONTS / "DMSerifDisplay-normal.ttf"), size)
    while ImageDraw.Draw(img).textlength(title, font=f) > W - 140:
        size -= 4
        f = ImageFont.truetype(str(FONTS / "DMSerifDisplay-normal.ttf"), size)
    sh = Image.new("RGBA", img.size, (0, 0, 0, 0))
    ImageDraw.Draw(sh).text((72, H - 214), title, font=f, fill=(0, 0, 0, 200))
    img = Image.alpha_composite(img, sh.filter(ImageFilter.GaussianBlur(8)))
    d = ImageDraw.Draw(img)
    d.text((70, H - 218), title, font=f, fill=(255, 244, 228, 255))
    d.line([(72, H - 60), (112, H - 60)], fill=(255, 214, 160, 230), width=2)
    spaced(d, (128, H - 72), sub, ImageFont.truetype(str(FONTS / "Montserrat-Medium.ttf"), 22), (255, 226, 190, 240), 2)
    img.convert("RGB").save(out, quality=92)


SUB = {"xmas": "CHRISTMAS JAZZ", "cafe": "CAFE JAZZ & BOSSA", "night": "NIGHT JAZZ"}


def texts(ep: dict, total: float | None = None) -> tuple:
    """썸네일 큰 제목·작은 줄: ep의 thumb_title/thumb_sub가 있으면 그것, 없으면 자동."""
    if ep.get("id") in TEXT and not ep.get("thumb_title"):
        return TEXT[ep["id"]]
    title = ep.get("thumb_title") or " ".join(w.capitalize() for w in ep.get("thumb_line1", "").split())
    sub = ep.get("thumb_sub")
    if not sub:
        h = max(1, round((total or 3600) / 3600))
        sub = f"{h} HOUR{'S' if h > 1 else ''}  ·  " + SUB.get(ep.get("genre", ""), "SMOOTH JAZZ")
    return title, sub


def make(ep: dict, clip: Path, out: Path, total: float | None = None, t: float = 3) -> Path:
    """영상 만들 때 쓰는 기본 썸네일 (Jacob 12/22 '앞으로도 이런 식으로')."""
    look = LOOK["xmas" if ep.get("genre") == "xmas" else "normal"]
    src = frame(clip, t, look, out.with_name("thumb_src_v2.png"))
    render(src, *texts(ep, total), out)
    return out


def brightest(clips: list, clips_dir: Path, look: str, tmp: Path):
    best = None
    for cid in clips:
        p = clips_dir / f"{cid}.mp4"
        if not p.exists():
            continue
        try:
            fr = frame(p, 3, look, tmp / f"c_{cid}.png")
        except subprocess.CalledProcessError:
            continue
        m = sum(ImageStat.Stat(Image.open(fr).convert("L")).mean)
        if best is None or m > best[0]:
            best = (m, cid, fr)
    return best


if __name__ == "__main__":
    ep = json.load(open(sys.argv[1]))
    clips_dir, out = Path(sys.argv[2]), Path(sys.argv[3])
    out.mkdir(parents=True, exist_ok=True)
    eid = ep["id"]
    look = LOOK["xmas" if ep.get("genre") == "xmas" else "normal"]
    title, sub = texts(ep)
    songs = ep.get("songs") or ep.get("tracks")
    main = ep.get("thumb_clip") or songs[0]["clip"]
    render(frame(clips_dir / f"{main}.mp4", 3, look, out / "a.png"), title, sub, out / f"{eid}_A.jpg")
    b = brightest(list(dict.fromkeys(s["clip"] for s in songs if s["clip"] != main)), clips_dir, look, out)
    if b:
        render(b[2], title, sub, out / f"{eid}_B.jpg")
        print("B clip", b[1])
