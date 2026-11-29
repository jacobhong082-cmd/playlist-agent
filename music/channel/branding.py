"""채널 배너(2560x1440, 글자는 가운데 1546x423 안전 영역) + 프로필(800x800) 시안.
사용: python music/channel/branding.py out/   (Pexels 무료 영상의 한 장면 사용)"""
import subprocess, sys, urllib.request
from pathlib import Path
from PIL import Image, ImageDraw, ImageFilter, ImageFont, ImageEnhance

OUT = Path(sys.argv[1]); OUT.mkdir(parents=True, exist_ok=True)
FONTS = Path(__file__).resolve().parents[1] / "fonts"
KO = "/usr/share/fonts/opentype/noto/NotoSerifCJK-Regular.ttc"
UA = "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124 Safari/537.36"
SCENES = {"A": ("37522118", 4), "B": ("32986328", 4), "C": ("38035115", 3)}  # 노을 한강 / 밤 한강 항공 / 밤 다리 불빛


def frame(cid, t):
    mp4 = OUT / f"{cid}.mp4"
    if not mp4.exists():
        for url in (f"https://www.pexels.com/download/video/{cid}/", f"https://www.pexels.com/download/video/{cid}/?h=1080"):
            try:
                req = urllib.request.Request(url, headers={"User-Agent": UA, "Referer": "https://www.pexels.com/"})
                data = urllib.request.urlopen(req, timeout=180).read()
                if len(data) > 100000:
                    mp4.write_bytes(data); break
            except Exception as e:
                print("fail", url, e)
    png = OUT / f"{cid}.png"
    subprocess.run(["ffmpeg", "-y", "-v", "error", "-ss", str(t), "-i", str(mp4), "-frames:v", "1", str(png)], check=True)
    return Image.open(png).convert("RGB")


def cover(img, w, h):
    s = max(w / img.width, h / img.height)
    img = img.resize((round(img.width * s), round(img.height * s)), Image.LANCZOS)
    x, y = (img.width - w) // 2, (img.height - h) // 2
    return img.crop((x, y, x + w, y + h))


def text_c(d, xy, s, font, fill, shadow=True):
    if shadow:
        d.text((xy[0] + 3, xy[1] + 3), s, font=font, fill=(0, 0, 0, 140), anchor="mm")
    d.text(xy, s, font=font, fill=fill, anchor="mm")


for key, (cid, t) in SCENES.items():
    base = frame(cid, t)
    W, H = 2560, 1440
    b = cover(base, W, H)
    b = ImageEnhance.Brightness(b).enhance(0.82)
    ov = Image.new("RGBA", (W, H), (0, 0, 0, 0)); d = ImageDraw.Draw(ov)
    d.rectangle((0, H // 2 - 260, W, H // 2 + 260), fill=(8, 10, 20, 95))  # 글자 뒤 은은한 띠
    ov = ov.filter(ImageFilter.GaussianBlur(40)); d = ImageDraw.Draw(ov)
    text_c(d, (W / 2, H / 2 - 70), "Yunseul Coffee", ImageFont.truetype(str(FONTS / "DMSerifDisplay-italic.ttf"), 150), (255, 240, 220, 255))
    text_c(d, (W / 2, H / 2 + 40), "Seoul night jazz  ·  café bossa nova  ·  cozy seasonal playlists",
           ImageFont.truetype(str(FONTS / "DMSerifDisplay-normal.ttf"), 50), (245, 225, 195, 235))
    text_c(d, (W / 2, H / 2 + 120), "윤슬 — light glittering on the water   |   new playlists every Tue & Fri",
           ImageFont.truetype(KO, 38), (230, 210, 180, 215))
    Image.alpha_composite(b.convert("RGBA"), ov).convert("RGB").save(OUT / f"banner_{key}.jpg", quality=92)

    # 프로필: 장면을 원형 안에 + 가운데 '윤슬'
    p = cover(base, 800, 800)
    p = ImageEnhance.Brightness(p).enhance(0.7)
    ov = Image.new("RGBA", (800, 800), (0, 0, 0, 0)); d = ImageDraw.Draw(ov)
    d.ellipse((150, 150, 650, 650), fill=(8, 10, 20, 120))
    ov = ov.filter(ImageFilter.GaussianBlur(30)); d = ImageDraw.Draw(ov)
    text_c(d, (400, 370), "윤슬", ImageFont.truetype(KO, 190), (255, 240, 220, 255))
    text_c(d, (400, 520), "Yunseul Coffee", ImageFont.truetype(str(FONTS / "DMSerifDisplay-italic.ttf"), 64), (245, 225, 195, 240))
    Image.alpha_composite(p.convert("RGBA"), ov).convert("RGB").save(OUT / f"profile_{key}.jpg", quality=92)

# 미리보기 한 장: 폰에서 보이는 모양 (배너 가운데 + 원형 프로필)
prev = Image.new("RGB", (1600, 1500), (250, 250, 250)); d = ImageDraw.Draw(prev)
for i, key in enumerate(SCENES):
    bn = Image.open(OUT / f"banner_{key}.jpg").crop((507, 508, 2053, 931)).resize((1100, 301))
    pf = Image.open(OUT / f"profile_{key}.jpg").resize((300, 300))
    m = Image.new("L", (300, 300), 0); ImageDraw.Draw(m).ellipse((0, 0, 300, 300), fill=255)
    y = 40 + i * 480
    d.text((40, y), key, fill=(0, 0, 0), font=ImageFont.truetype(KO, 60))
    prev.paste(bn, (120, y)); prev.paste(pf, (1260, y), m)
prev.save(OUT / "preview.jpg", quality=88)
print("done")
