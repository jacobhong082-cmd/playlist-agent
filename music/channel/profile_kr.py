"""한국적인 프로필 시안 5종 (800x800, 원형으로 잘려 보임). 사용: python music/channel/profile_kr.py out/"""
import math, random, sys
from pathlib import Path
from PIL import Image, ImageDraw, ImageFilter, ImageFont

OUT = Path(sys.argv[1]); OUT.mkdir(parents=True, exist_ok=True)
FONTS = Path(__file__).resolve().parents[1] / "fonts"
KO_B = "/usr/share/fonts/opentype/noto/NotoSerifCJK-Bold.ttc"
KO = "/usr/share/fonts/opentype/noto/NotoSerifCJK-Regular.ttc"
S = 800
NAVY, GOLD, CREAM = (16, 22, 44), (226, 186, 110), (246, 238, 222)
random.seed(7)


def grad(top, bot):
    im = Image.new("RGB", (S, S)); d = ImageDraw.Draw(im)
    for y in range(S):
        t = y / S
        d.line([(0, y), (S, y)], fill=tuple(int(a + (b - a) * t) for a, b in zip(top, bot)))
    return im


def ripples(d, cx, y0, rows, width, color, seed=1):
    r = random.Random(seed)
    for i in range(rows):
        y = y0 + i * 18
        w = width * (1 - i / (rows + 2))
        x = cx - w / 2
        while x < cx + w / 2:
            L = r.randint(14, 46)
            a = r.randint(120, 255)
            d.line([(x, y), (min(x + L, cx + w / 2), y)], fill=color + (a,), width=r.choice([3, 4, 5]))
            x += L + r.randint(10, 30)


def ko(size, bold=False):
    return ImageFont.truetype(KO_B if bold else KO, size)


def en(size):
    return ImageFont.truetype(str(FONTS / "DMSerifDisplay-italic.ttf"), size)


# K1 달항아리: 밤하늘 + 달항아리 + 아래 금빛 윤슬
im = grad((10, 14, 32), (28, 36, 70)).convert("RGBA")
ov = Image.new("RGBA", (S, S)); d = ImageDraw.Draw(ov)
jar = Image.new("L", (S, S)); j = ImageDraw.Draw(jar)
j.ellipse((215, 150, 585, 500), fill=255)          # 몸통 (살짝 납작한 원)
j.rectangle((330, 128, 470, 175), fill=255)        # 입
j.rectangle((340, 480, 460, 520), fill=255)        # 굽
jar = jar.filter(ImageFilter.GaussianBlur(2))
glaze = Image.new("RGBA", (S, S), (244, 238, 224, 255))
gd = ImageDraw.Draw(glaze)
for k in range(60):  # 은은한 얼룩
    x, y = random.randint(220, 580), random.randint(150, 500)
    gd.ellipse((x, y, x + random.randint(20, 70), y + random.randint(10, 40)), fill=(232, 224, 205, 255))
glaze = glaze.filter(ImageFilter.GaussianBlur(12))
im.paste(glaze, (0, 0), jar)
glow = jar.filter(ImageFilter.GaussianBlur(40)).point(lambda v: v * 0.35)
im = Image.composite(Image.new("RGBA", (S, S), (255, 235, 200, 255)), im, glow)
im.paste(glaze, (0, 0), jar)
ripples(d, S / 2, 560, 6, 520, GOLD, 3)
d.text((S / 2, 700), "윤슬", font=ko(56, True), fill=CREAM + (235,), anchor="mm")
Image.alpha_composite(im, ov).convert("RGB").save(OUT / "kr1_moonjar.jpg", quality=92)

# K2 한지 + 붓글씨 느낌 '윤슬' + 붉은 낙관
paper = Image.new("RGB", (S, S), (240, 228, 204))
px = paper.load()
for y in range(S):
    for x in range(S):
        n = random.randint(-10, 10)
        r_, g_, b_ = px[x, y]; px[x, y] = (r_ + n, g_ + n, b_ + n)
pd = ImageDraw.Draw(paper)
for _ in range(400):  # 닥나무 섬유
    x, y = random.randint(0, S), random.randint(0, S); a = random.uniform(0, math.pi)
    L = random.randint(10, 40)
    pd.line([(x, y), (x + L * math.cos(a), y + L * math.sin(a))], fill=(222, 206, 176), width=1)
paper = paper.filter(ImageFilter.GaussianBlur(0.6))
d = ImageDraw.Draw(paper)
d.text((S / 2 - 30, S / 2 - 40), "윤슬", font=ko(250, True), fill=(30, 26, 24), anchor="mm")
d.rectangle((560, 470, 660, 570), fill=(178, 34, 34))
d.text((610, 520), "커피", font=ko(36, True), fill=(250, 235, 220), anchor="mm")
d.text((S / 2 - 30, 640), "Yunseul Coffee", font=en(52), fill=(80, 64, 50), anchor="mm")
paper.save(OUT / "kr2_hanji.jpg", quality=92)

# K3 청자: 비취색 + 흰 '윤슬' + 물결무늬 (상감 느낌)
im = grad((120, 170, 150), (78, 128, 112)).convert("RGBA")
ov = Image.new("RGBA", (S, S)); d = ImageDraw.Draw(ov)
for i in range(7):  # 상감 물결 선
    y = 520 + i * 26
    pts = [(x, y + 8 * math.sin(x / 38 + i)) for x in range(120, 681, 6)]
    d.line(pts, fill=(236, 244, 236, 170), width=3)
d.ellipse((180, 180, 620, 620), outline=(236, 244, 236, 200), width=4)
d.text((S / 2, 360), "윤슬", font=ko(190, True), fill=(250, 252, 248, 255), anchor="mm")
d.text((S / 2, 470), "Yunseul Coffee", font=en(54), fill=(236, 244, 236, 235), anchor="mm")
Image.alpha_composite(im, ov).convert("RGB").save(OUT / "kr3_celadon.jpg", quality=92)

# K4 한옥 지붕 + 보름달 + 강물 윤슬
im = grad((8, 12, 30), (30, 34, 66)).convert("RGBA")
ov = Image.new("RGBA", (S, S)); d = ImageDraw.Draw(ov)
moon = Image.new("RGBA", (S, S)); md = ImageDraw.Draw(moon)
md.ellipse((470, 110, 640, 280), fill=(250, 226, 170, 255))
im = Image.alpha_composite(im, moon.filter(ImageFilter.GaussianBlur(25)))
im = Image.alpha_composite(im, moon)
roof = [(60, 470)]
for x in range(60, 741, 10):  # 처마 곡선: 양 끝이 올라감
    t = (x - 400) / 340
    roof.append((x, 430 + 40 * (1 - t * t) - 25 * abs(t) ** 4))
roof += [(740, 470), (690, 470)]
body = [(110, 470), (690, 470), (690, 520), (110, 520)]
d.polygon([(130, 440), (400, 330), (670, 440)], fill=(6, 8, 18, 255))      # 지붕면
d.line(roof[1:-2], fill=(6, 8, 18, 255), width=26)                         # 처마
d.polygon(body, fill=(6, 8, 18, 255))
for x in range(170, 640, 90):  # 창살 불빛
    d.rectangle((x, 478, x + 50, 512), fill=(240, 190, 110, 230))
ripples(d, S / 2, 575, 6, 600, GOLD, 5)
d.text((S / 2, 715), "윤슬", font=ko(52, True), fill=CREAM + (235,), anchor="mm")
Image.alpha_composite(im, ov).convert("RGB").save(OUT / "kr4_hanok.jpg", quality=92)

# K5 오방색 테두리 + 커피잔 + 김이 물결로
im = Image.new("RGBA", (S, S), NAVY + (255,)); d = ImageDraw.Draw(im)
cols = [(28, 76, 150), (200, 40, 40), (232, 190, 60), (245, 242, 235), (20, 20, 20)]  # 청·적·황·백·흑
for k in range(40):
    d.arc((40, 40, 760, 760), k * 9, k * 9 + 9, fill=cols[k % 5], width=22)
d.rounded_rectangle((260, 380, 520, 560), radius=40, fill=CREAM)            # 잔
d.arc((480, 410, 590, 520), -90, 90, fill=CREAM, width=22)                  # 손잡이
d.ellipse((220, 560, 560, 600), fill=(220, 206, 180))                       # 받침
for i, x0 in enumerate((320, 390, 460)):  # 김 → 물결
    pts = [(x0 + 18 * math.sin(y / 22 + i), y) for y in range(200, 360, 4)]
    d.line(pts, fill=GOLD + (255,), width=8)
d.text((S / 2, 660), "윤슬", font=ko(56, True), fill=CREAM, anchor="mm")
im.convert("RGB").save(OUT / "kr5_obangsaek.jpg", quality=92)

# 미리보기: 원형으로 잘린 모습 5개
names = ["kr1_moonjar", "kr2_hanji", "kr3_celadon", "kr4_hanok", "kr5_obangsaek"]
prev = Image.new("RGB", (1650, 420), (250, 250, 250)); pd = ImageDraw.Draw(prev)
m = Image.new("L", (300, 300)); ImageDraw.Draw(m).ellipse((0, 0, 300, 300), fill=255)
for i, n in enumerate(names):
    prev.paste(Image.open(OUT / f"{n}.jpg").resize((300, 300)), (30 + i * 325, 30), m)
    pd.text((180 + i * 325, 375), f"K{i + 1}", font=ko(40, True), fill=(30, 30, 30), anchor="mm")
prev.save(OUT / "kr_preview.jpg", quality=90)
print("done")
