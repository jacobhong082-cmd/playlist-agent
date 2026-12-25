"""회차에 필요한 Pexels·Pixabay 영상을 받습니다. 사용: python music/real/fetch_clips.py <회차.json> <폴더>
Pixabay 장면은 번호 앞에 px가 붙어요 (예: px337459, PIXABAY_API_KEY 필요)."""
import json, os, sys, urllib.parse, urllib.request
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent))
from make_samples import download  # noqa: E402

ep = json.load(open(sys.argv[1]))
out = Path(sys.argv[2]); out.mkdir(parents=True, exist_ok=True)
UA = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0 Safari/537.36"}


def pixabay(cid, p):
    key = os.environ.get("PIXABAY_API_KEY", "").strip()
    if not key:
        return False
    try:
        u = "https://pixabay.com/api/videos/?" + urllib.parse.urlencode({"key": key, "id": cid[2:]})
        h = json.load(urllib.request.urlopen(urllib.request.Request(u, headers=UA), timeout=60))["hits"][0]["videos"]
        v = next(x for x in (h.get("medium"), h.get("large")) if x and x.get("url") and x.get("width", 0) >= 1920)
        p.write_bytes(urllib.request.urlopen(urllib.request.Request(v["url"], headers=UA), timeout=300).read())
        return p.stat().st_size > 100000
    except Exception as e:
        print("pixabay fail", cid, e)
        return False


bad = []
for cid in dict.fromkeys(s["clip"] for s in ep["songs"] if s.get("clip")):
    p = out / f"{cid}.mp4"
    if p.exists() and p.stat().st_size > 100000:
        continue
    if not (pixabay(cid, p) if str(cid).startswith("px") else download(cid, p)):
        bad.append(cid)
print("missing clips:", bad)
