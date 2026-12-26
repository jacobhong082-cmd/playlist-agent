"""YESSA 멤버 얼굴 후보 만들기 → 텔레그램 비서실에서 번호 버튼으로 고르기.

python yessa/faces/make.py preview              # 그림만 만들어 out/ 에 저장 (텔레그램 안 보냄, 점검용)
python yessa/faces/make.py all                  # 5명 후보를 만들어 멤버마다 고르기 카드 전송
python yessa/faces/make.py choice --member hajin --round 1 --choice 2   # 버튼 결과 처리

환경 변수: IMG_URL, IMG_KEY (yessa-img 워커), ASSETS (yessa-assets 브랜치를 꺼내 둔 폴더)
"""
from __future__ import annotations

import argparse
import base64
import json
import os
import shutil
import sys
import time
import urllib.error
import urllib.request
import zlib
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "hub"))
import secretary as s  # noqa: E402

CFG = json.loads((Path(__file__).parent / "members.json").read_text())
MEMBERS = {m["id"]: m for m in CFG["members"]}
ASSETS = Path(os.environ.get("ASSETS", ROOT / "out" / "yessa-assets"))
OUT = ROOT / "out"
FONT = ROOT / "hub" / "fonts" / "DMSerifDisplay-normal.ttf"
AGENT = "yessa"


# ---------------------------------------------------------------- 그림 만들기
# 좋은 모델부터 시도하고, 무료 하루 사용량이 다 되면 다음 모델로 (돈은 안 나가요)
MODELS = [m for m in (os.environ.get("IMG_MODELS") or ",".join(CFG.get("models") or ["flux2", "klein", "schnell"])).split(",") if m]
USED: dict = {}
BUDGET = [int(os.environ.get("MAX_NEW") or CFG.get("max_new_per_run") or 999)]  # 무료 하루 사용량 안에서만


def draw(prompt: str, seed: int, steps: int = 0) -> bytes:
    last = ""
    for model in list(MODELS):
        try:
            img = _draw(model, prompt, seed, steps)
            USED[model] = USED.get(model, 0) + 1
            return img
        except RuntimeError as e:
            last = str(e)
            if "NSFW" in last or "flagged" in last:  # 설명 문제: 모델은 그대로 두고 다른 표현으로 다시
                raise
            print(f"  ({model} 실패 → 다음 모델: {last[:120]})")
            MODELS.remove(model)  # 이번 실행에선 그 모델은 그만
    raise RuntimeError(f"그림을 못 만들었어요: {last}")


def _gemini(prompt: str) -> bytes:
    """유료 Gemini 그림 (한 장 약 $0.039). GEMINI_IMG_KEY 가 있을 때만."""
    key = os.environ["GEMINI_IMG_KEY"]
    model = os.environ.get("GEMINI_IMG_MODEL", "gemini-2.5-flash-image")
    url = f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent"
    w, h = CFG.get("width", 1024), CFG.get("height", 1024)
    ratio = "9:16" if h > w else ("16:9" if w > h else "1:1")
    body = json.dumps({"contents": [{"parts": [{"text": prompt}]}],
                       "generationConfig": {"responseModalities": ["IMAGE"],
                                            "imageConfig": {"aspectRatio": ratio}}}).encode()
    last = ""
    for i in range(3):
        req = urllib.request.Request(url, body, {"Content-Type": "application/json", "x-goog-api-key": key})
        try:
            with urllib.request.urlopen(req, timeout=180) as r:
                j = json.loads(r.read())
            for part in j["candidates"][0]["content"]["parts"]:
                if part.get("inlineData"):
                    return base64.b64decode(part["inlineData"]["data"])
            last = str(j)[:200]
        except urllib.error.HTTPError as e:
            last = f"{e.code} {e.read().decode(errors='ignore')[:200]}"
        except Exception as e:
            last = str(e)
        time.sleep(5 * (i + 1))
    raise RuntimeError(f"gemini: {last}")


def _draw(model: str, prompt: str, seed: int, steps: int) -> bytes:
    if model == "gemini":
        return _gemini(prompt)
    url, key = os.environ["IMG_URL"].rstrip("/"), os.environ["IMG_KEY"]
    body = json.dumps({"prompt": prompt, "seed": seed, "model": model,
                       "width": CFG.get("width", 1024), "height": CFG.get("height", 1024),
                       **({"steps": steps} if steps else {})}).encode()
    last = ""
    for i in range(3):
        req = urllib.request.Request(url, body, {"Content-Type": "application/json", "x-key": key,
                                                 "User-Agent": "yessa-faces"})
        try:
            with urllib.request.urlopen(req, timeout=120) as r:
                j = json.loads(r.read())
            if j.get("image"):
                return base64.b64decode(j["image"])
            last = str(j)[:200]
        except urllib.error.HTTPError as e:
            last = f"{e.code} {e.read().decode(errors='ignore')[:200]}"
            if "NSFW" in last or "flagged" in last:  # 안전 필터가 막으면 같은 설명으로 다시 해도 소용없음
                raise RuntimeError(last)
        except Exception as e:  # 막 올린 워커는 몇 초 걸릴 수 있어요
            last = str(e)
        time.sleep(5 * (i + 1))
    raise RuntimeError(f"{model}: {last}")


def snapshot(raw: bytes) -> bytes:
    """AI 그림 특유의 매끈함을 줄이기: 폰 사진처럼 약한 노이즈 + 살짝 낮은 화질로 다시 저장."""
    import io
    import random
    im = Image.open(io.BytesIO(raw)).convert("RGB")
    noise = Image.effect_noise(im.size, 10).convert("RGB")
    im = Image.blend(im, noise, 0.02)
    r, g, b = im.split()
    shift = random.Random(len(raw)).choice([-3, 0, 3])
    g = g.point(lambda v: max(0, min(255, v + shift)))
    im = Image.merge("RGB", (r, g, b))
    out = io.BytesIO()
    im.save(out, "JPEG", quality=82)
    return out.getvalue()


def seed_for(mid: str, rnd: int, n: int) -> int:
    return zlib.crc32(mid.encode()) % 90000 + rnd * 1000 + n


def candidates(mid: str, rnd: int) -> list[Path]:
    m = MEMBERS[mid]
    vary = CFG["variations"]
    d = ASSETS / "faces" / "candidates" / mid
    d.mkdir(parents=True, exist_ok=True)
    want = CFG.get("per_member", 4)
    paths = sorted(d.glob(f"r{rnd}_*.jpg"))
    tries = 0
    while len(paths) < want and tries < want * 3 and BUDGET[0] > 0:  # 안전 필터에 걸리면 다른 표정·조명으로 다시
        v = vary[(rnd * want + tries) % len(vary)] + ("" if tries < want else ", fully clothed, wholesome")
        tries += 1
        n = len(paths) + 1
        try:
            img = draw(f"{m['look']}, {v}. {CFG['style']}", seed_for(mid, rnd, n))
        except RuntimeError as e:
            print(f"  {mid} #{n} 다시 시도: {e}")
            continue
        p = d / f"r{rnd}_{n}.jpg"
        BUDGET[0] -= 1
        p.write_bytes(snapshot(img))
        print(f"  {mid} r{rnd} #{n} ✓ ({len(img) // 1024}KB)")
        paths.append(p)
    if len(paths) < min(2, want) and BUDGET[0] > 0:
        raise RuntimeError(f"{mid} 후보를 2장도 못 만들었어요")
    return paths


def sheet(mid: str, paths: list[Path], out: Path) -> Path:
    m = MEMBERS[mid]
    cell, pad, head = 600, 16, 110
    W = cell * 2 + pad * 3
    img = Image.new("RGB", (W, head + cell * 2 + pad * 3), (20, 18, 24))
    d = ImageDraw.Draw(img)
    big = ImageFont.truetype(str(FONT), 64)
    num = ImageFont.truetype(str(FONT), 54)
    d.text((pad + 6, 18), m["name"], font=big, fill=(255, 214, 230))
    for i, p in enumerate(paths[:4]):
        x = pad + (i % 2) * (cell + pad)
        y = head + pad + (i // 2) * (cell + pad)
        im = Image.open(p).convert("RGB").resize((cell, cell), Image.LANCZOS)
        img.paste(im, (x, y))
        d.rounded_rectangle((x + 14, y + 14, x + 90, y + 90), 16, fill=(255, 255, 255))
        d.text((x + 52, y + 50), str(i + 1), font=num, fill=(20, 18, 24), anchor="mm")
    out.parent.mkdir(parents=True, exist_ok=True)
    img.save(out, quality=90)
    return out


def lineup(picked: dict) -> Path:  # noqa: ARG001
    cell, pad = 400, 12
    ids = [m["id"] for m in CFG["members"]]
    img = Image.new("RGB", (cell * 5 + pad * 6, cell + pad * 2 + 80), (20, 18, 24))
    d = ImageDraw.Draw(img)
    f = ImageFont.truetype(str(FONT), 44)
    for i, mid in enumerate(ids):
        x = pad + i * (cell + pad)
        im = Image.open(ASSETS / "faces" / f"{mid}.jpg").convert("RGB").resize((cell, cell), Image.LANCZOS)
        img.paste(im, (x, pad))
        d.text((x + cell // 2, cell + pad + 42), MEMBERS[mid]["name"], font=f, fill=(255, 214, 230), anchor="mm")
    p = OUT / "yessa_lineup.jpg"
    img.save(p, quality=90)
    return p


# ---------------------------------------------------------------- 텔레그램
def ask_pick(mid: str, rnd: int, sheet_path: Path, n: int = 4) -> None:
    m = MEMBERS[mid]
    s.ask(AGENT, f"yessa-face-{mid}-r{rnd}", f"{m['name']} ({m['ko']}) 얼굴 고르기",
          f"{m['role']}\n마음에 드는 번호를 눌러 주세요. 다 별로면 🔁 (새 후보 4장)",
          photo=str(sheet_path),
          buttons=[(str(i), str(i)) for i in range(1, n + 1)] + [("🔁 다시", "redo")],
          on_choice={"workflow": "yessa-faces.yml", "inputs": {"member": mid, "round": str(rnd)}})


def picked_state() -> dict:
    d = ASSETS / "faces" / "picked"
    return {p.stem: json.loads(p.read_text()) for p in d.glob("*.json")} if d.exists() else {}


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("mode", choices=["preview", "all", "choice", "finish"])
    ap.add_argument("--member", default="")
    ap.add_argument("--round", type=int, default=1)
    ap.add_argument("--choice", default="")
    a = ap.parse_args()

    if a.mode in ("preview", "all"):
        only = [x for x in os.environ.get("ONLY", "").split(",") if x] or CFG.get("only") or []
        for mid in (only or MEMBERS):
            rnd = a.round
            paths = candidates(mid, rnd)
            if len(paths) < CFG.get("per_member", 4):
                print(f"  {mid}: {len(paths)}장 (나머지는 다음 실행에)")
                continue
            sp = sheet(mid, paths, OUT / f"sheet_{mid}_r{rnd}.jpg")
            if a.mode == "all":
                ask_pick(mid, rnd, sp, len(paths))
        print("사용한 모델:", USED)
        return

    if a.mode == "finish":
        finish()
        return

    mid, rnd, ch = a.member, a.round, a.choice
    if mid not in MEMBERS:
        raise SystemExit(f"모르는 멤버: {mid}")
    m = MEMBERS[mid]
    if ch == "redo":
        rnd += 1
        paths = candidates(mid, rnd)
        ask_pick(mid, rnd, sheet(mid, paths, OUT / f"sheet_{mid}_r{rnd}.jpg"), len(paths))
        return
    if not ch.isdigit():
        raise SystemExit(f"모르는 선택: {ch}")
    src = ASSETS / "faces" / "candidates" / mid / f"r{rnd}_{ch}.jpg"
    if not src.exists():
        raise SystemExit(f"후보 그림이 없어요: {src}")
    shutil.copy(src, ASSETS / "faces" / f"{mid}.jpg")
    pd = ASSETS / "faces" / "picked"
    pd.mkdir(parents=True, exist_ok=True)
    (pd / f"{mid}.json").write_text(json.dumps(
        {"round": rnd, "pick": int(ch), "seed": seed_for(mid, rnd, int(ch)), "at": time.strftime("%Y-%m-%d %H:%M")}))
    left = [MEMBERS[x]["name"] for x in MEMBERS if x not in picked_state()]
    s.notify(AGENT, f"{m['name']} 얼굴 확정 ({ch}번)",
             f"남은 멤버: {', '.join(left)}" if left else "다섯 명 모두 골랐어요",
             photo=str(ASSETS / "faces" / f"{mid}.jpg"))


def finish() -> bool:
    """다섯 명이 다 정해졌고 아직 단체 사진을 안 보냈으면 보냄. 보냈으면 True."""
    if len(picked_state()) < len(MEMBERS) or (ASSETS / "faces" / "lineup.jpg").exists():
        return False
    p = lineup(picked_state())
    shutil.copy(p, ASSETS / "faces" / "lineup.jpg")
    s.notify(AGENT, "🎉 YESSA 다섯 명 얼굴이 모두 정해졌어요",
             "다음은 이 얼굴로 시즌 1 첫 쇼츠 시안을 만들어 보낼게요.", level="urgent", photo=str(p))
    return True

if __name__ == "__main__":
    main()
