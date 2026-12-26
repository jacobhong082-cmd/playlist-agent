"""확정 얼굴을 참고 사진으로 넣어 쇼츠 장면 사진을 그려요 (무료 klein).
환경 변수: IMG_URL, IMG_KEY, ASSETS (yessa-assets 폴더)"""
import base64, io, json, os, sys, time, urllib.error, urllib.request
from pathlib import Path
from PIL import Image

HERE = Path(__file__).parent
CFG = json.loads((HERE / "scenes.json").read_text())
ASSETS = Path(os.environ["ASSETS"])
OUT = Path("out/scenes"); OUT.mkdir(parents=True, exist_ok=True)


def ref_b64(name: str) -> str:
    im = Image.open(ASSETS / "faces" / f"{name}.jpg").convert("RGB")
    im.thumbnail((1024, 1024))
    b = io.BytesIO(); im.save(b, "JPEG", quality=90)
    return base64.b64encode(b.getvalue()).decode()


def draw(s: dict) -> bytes:
    body = json.dumps({"model": os.environ.get("SCENE_MODEL", "klein"), "prompt": s["prompt"],
                       "width": s.get("width", 768), "height": s.get("height", 1344),
                       "images": [ref_b64(r) for r in s.get("refs", [])][:4]}).encode()
    last = ""
    for i in range(3):
        req = urllib.request.Request(os.environ["IMG_URL"].rstrip("/"), body,
                                     {"Content-Type": "application/json", "x-key": os.environ["IMG_KEY"], "User-Agent": "yessa-scene"})
        try:
            with urllib.request.urlopen(req, timeout=180) as r:
                j = json.loads(r.read())
            if j.get("image"):
                return base64.b64decode(j["image"])
            last = str(j)[:300]
        except urllib.error.HTTPError as e:
            last = f"{e.code} {e.read().decode(errors='ignore')[:300]}"
            if "4006" in last or "flagged" in last:
                break
        except Exception as e:
            last = str(e)
        time.sleep(5 * (i + 1))
    raise RuntimeError(last)


ok = 0
for s in CFG["scenes"]:
    p = OUT / f"{CFG['episode']}_{s['id']}.jpg"
    try:
        p.write_bytes(draw(s)); ok += 1
        print(f"  {p.name} ✓")
    except RuntimeError as e:
        print(f"  {s['id']} 실패: {e}")
sys.exit(0 if ok else 1)
