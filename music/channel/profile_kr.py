"""프로필 시안: 배너 A(노을 한강) 장면 + 한국적인 무료 글씨체 5종으로 '윤슬' + 작은 뜻 풀이.
branding.py 다음에 실행 (out/37522118.png 사용). 글씨체는 워크플로가 Google Fonts(OFL, 상업 사용 무료)에서 받아 둠.
사용: python music/channel/profile_kr.py out/ kfonts/"""
import sys
from pathlib import Path
from PIL import Image, ImageDraw, ImageEnhance, ImageFont

OUT, KF = Path(sys.argv[1]), Path(sys.argv[2])
EN = Path(__file__).resolve().parents[1] / "fonts"
FONTS = [  # (번호, 파일, 크기, 이름)  K1~K5(나눔붓·송명·고운바탕·연성·동해독도)는 1차 시안
    ("K6", "NanumPenScript-Regular.ttf", 250, "나눔손글씨 펜"),
    ("K7", "HiMelody-Regular.ttf", 210, "하이멜로디"),
    ("K8", "Dokdo-Regular.ttf", 230, "독도"),
    ("K9", "Diphylleia-Regular.ttf", 190, "산하엽"),
    ("K10", "NanumMyeongjo-ExtraBold.ttf", 190, "나눔명조"),
    ("K11", "GrandifloraOne-Regular.ttf", 200, "능소화"),
]
base = Image.open(OUT / "37522118.png").convert("RGB")
s = 800 / min(base.size)
base = base.resize((round(base.width * s), round(base.height * s)), Image.LANCZOS)
x, y = (base.width - 800) // 2, (base.height - 800) // 2
base = ImageEnhance.Brightness(base.crop((x, y, x + 800, y + 800))).enhance(0.5)


def t(d, xy, s, f, fill):
    d.text((xy[0] + 3, xy[1] + 3), s, font=f, fill=(0, 0, 0, 150), anchor="mm")
    d.text(xy, s, font=f, fill=fill, anchor="mm")


names = []
for key, fn, size, _ in FONTS:
    p = KF / fn
    if not p.exists():
        print("font missing", fn); continue
    ov = Image.new("RGBA", (800, 800), (8, 10, 20, 50)); d = ImageDraw.Draw(ov)
    t(d, (400, 320), "윤슬", ImageFont.truetype(str(p), size), (255, 240, 220, 255))
    t(d, (400, 478), "Yunseul Coffee", ImageFont.truetype(str(EN / "DMSerifDisplay-italic.ttf"), 60), (245, 225, 195, 240))
    t(d, (400, 548), "yun·seul — sunlight glittering on water", ImageFont.truetype(str(EN / "DMSerifDisplay-italic.ttf"), 30), (235, 215, 185, 220))
    Image.alpha_composite(base.convert("RGBA"), ov).convert("RGB").save(OUT / f"profile_{key}.jpg", quality=92)
    names.append(key)

# 미리보기: 폰처럼 원형으로 (큰 것 + 실제 채널 크기 작은 것)
prev = Image.new("RGB", (2040, 520), (250, 250, 250)); pd = ImageDraw.Draw(prev)
lab = ImageFont.truetype("/usr/share/fonts/opentype/noto/NotoSansCJK-Bold.ttc", 30)
for i, key in enumerate(names):
    for sz, oy in ((300, 20), (90, 380)):
        m = Image.new("L", (sz, sz)); ImageDraw.Draw(m).ellipse((0, 0, sz, sz), fill=255)
        prev.paste(Image.open(OUT / f"profile_{key}.jpg").resize((sz, sz), Image.LANCZOS), (30 + i * 335 + (300 - sz) // 2, oy), m)
    pd.text((180 + i * 335, 345), key, font=lab, fill=(30, 30, 30), anchor="mm")
prev.save(OUT / "profile_kr_preview.jpg", quality=90)
print("done", names)
