"""동화 그림책 일러스트를 무료 FLUX(klein)로 그려요. 기존 그림을 참고 사진으로 넣어 화풍을 맞춰요.
이미 그린 장면은 건너뛰고, 무료 사용량이 끝나면 멈춰요(다음 날 다시 돌리면 이어서 그려요).
환경 변수: IMG_URL, IMG_KEY, OUT (그림이 쌓이는 폴더)"""
import base64, io, json, os, sys, time, urllib.error, urllib.request
from pathlib import Path
from PIL import Image

HERE = Path(__file__).parent
CFG = json.loads((HERE / "scenes.json").read_text())
OUT = Path(os.environ["OUT"]); OUT.mkdir(parents=True, exist_ok=True)


def ref_path(name):
    for p in (OUT / f"{name}.jpg", HERE / "refs" / f"{name}.jpg"):
        if p.exists():
            return p


def ref_b64(p):
    im = Image.open(p).convert("RGB")
    im = im.resize((448, 448), Image.LANCZOS)   # 참고 사진은 512보다 작게
    b = io.BytesIO(); im.save(b, "JPEG", quality=92)
    return base64.b64encode(b.getvalue()).decode()


ENGINE = CFG.get("engine", "klein")   # "gemini" = 유료 Gemini (Jacob 승인 2027-01-01, 20장 약 1,200원)
PRE = "g_" if ENGINE == "gemini" else ""


def gemini_refs(s):
    # 같은 이야기의 1번 장면을 참고로 넣어 인물·화풍을 맞춰요
    tale = s["id"].rstrip("0123456789")
    if "grefs" in s:
        return s["grefs"]
    if s["id"].endswith("1"):
        return []
    first = next(x for x in CFG["scenes"] if x["id"] == f"{tale}1")
    return [f"g_{tale}1_v{first['gv']}" if first.get("gv") else f"g_{tale}1"]


def draw_gemini(s):
    refs = [OUT / f"{r}.jpg" for r in gemini_refs(s)]
    if any(not p.exists() for p in refs):
        return None
    prompt = s["prompt"].format(**CFG.get("hair", {}))
    text = ("Children's picture book illustration. " + CFG["style"] + " Scene: " + prompt +
            (" Keep the same characters, faces, clothes and watercolor style as the reference image." if refs else ""))
    parts = [{"inlineData": {"mimeType": "image/jpeg", "data": ref_b64(p)}} for p in refs] + [{"text": text}]
    body = json.dumps({"contents": [{"parts": parts}],
                       "generationConfig": {"responseModalities": ["IMAGE"], "imageConfig": {"aspectRatio": "1:1"}}}).encode()
    url = "https://generativelanguage.googleapis.com/v1beta/models/gemini-2.5-flash-image:generateContent"
    last = ""
    for i in range(3):
        req = urllib.request.Request(url, body, {"Content-Type": "application/json", "x-goog-api-key": os.environ["GEMINI_IMG_KEY"]})
        try:
            with urllib.request.urlopen(req, timeout=180) as r:
                j = json.loads(r.read())
            for part in j["candidates"][0]["content"]["parts"]:
                if part.get("inlineData"):
                    return base64.b64decode(part["inlineData"]["data"])
            last = str(j)[:300]
        except urllib.error.HTTPError as e:
            last = f"{e.code} {e.read().decode(errors='ignore')[:300]}"
        except Exception as e:
            last = str(e)
        time.sleep(5 * (i + 1))
    raise RuntimeError(last)


def draw(s):
    if ENGINE == "gemini":
        return draw_gemini(s)
    refs = [ref_path(r) for r in s["refs"]]
    if None in refs:
        return None   # 참고할 그림이 아직 없음 → 다음에
    prompt = s["prompt"].format(**CFG.get("hair", {}))
    body = json.dumps({"model": "klein", "prompt": prompt + " " + CFG["style"],
                       "width": 1024, "height": 1024,
                       **({"images": [ref_b64(p) for p in refs][:4]} if refs else {})}).encode()
    last = ""
    for i in range(3):
        req = urllib.request.Request(os.environ["IMG_URL"].rstrip("/"), body,
                                     {"Content-Type": "application/json", "x-key": os.environ["IMG_KEY"], "User-Agent": "kdp-art"})
        try:
            with urllib.request.urlopen(req, timeout=180) as r:
                j = json.loads(r.read())
            if j.get("image"):
                return base64.b64decode(j["image"])
            last = str(j)[:300]
        except urllib.error.HTTPError as e:
            last = f"{e.code} {e.read().decode(errors='ignore')[:300]}"
        except Exception as e:
            last = str(e)
        if any(w in last for w in ("4006", "neuron", "quota", "limit", "flagged", "3030")):
            break
        time.sleep(5 * (i + 1))
    raise RuntimeError(last)


MAX = int(os.environ.get("MAX_IMAGES", "24" if ENGINE == "gemini" else "6"))   # 하루 무료 몫(약 1만 뉴런)을 넘지 않게
made = 0
for s in CFG["scenes"]:
    if made >= MAX:
        break
    p = OUT / ((f"g_{s['id']}_v{s['gv']}.jpg" if s.get('gv') else f"g_{s['id']}.jpg") if PRE else (f"{s['id']}_v{s['v']}.jpg" if s.get("v") else f"{s['id']}.jpg"))
    if p.exists():
        continue
    try:
        img = draw(s)
    except RuntimeError as e:
        print(f"  {s['id']} 멈춤: {e}")
        if "flagged" in str(e) or "3030" in str(e):
            continue
        break
    if img is None:
        print(f"  {s['id']} 참고 그림 대기"); continue
    if PRE:  # Gemini 그림은 크기가 제각각이라 1024로 맞춰 저장
        im = Image.open(io.BytesIO(img)).convert('RGB'); b = io.BytesIO(); im.save(b, 'JPEG', quality=93); img = b.getvalue()
    p.write_bytes(img); made += 1
    print(f"  {s['id']} ✓")
left = [s["id"] for s in CFG["scenes"] if not (OUT / ((f"g_{s['id']}_v{s['gv']}.jpg" if s.get('gv') else f"g_{s['id']}.jpg") if PRE else (f"{s['id']}_v{s['v']}.jpg" if s.get("v") else f"{s['id']}.jpg"))).exists()]
print(f"이번에 {made}장, 남은 장면 {len(left)}: {left}")
