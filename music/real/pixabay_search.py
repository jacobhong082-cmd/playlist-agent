"""Pixabay 무료 영상 후보 찾기 (PIXABAY_API_KEY, Jacob 12/25 가입).
사용: python music/real/pixabay_search.py <out_dir> "<검색어>" ...
결과: <out_dir>/found.json (번호, 태그, 길이, 해상도, 원본 주소) + <out_dir>/pix/<id>.jpg 미리보기"""
import json, os, sys, urllib.parse, urllib.request
from pathlib import Path

UA = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0 Safari/537.36", "Accept": "application/json"}
KEY = os.environ.get("PIXABAY_API_KEY", "").strip()
out_dir = Path(sys.argv[1]); (out_dir / "pix").mkdir(parents=True, exist_ok=True)
found, seen = {}, set()
if not KEY:
    print("NO KEY", file=sys.stderr)
for q in sys.argv[2:]:
    if not KEY:
        break
    u = "https://pixabay.com/api/videos/?" + urllib.parse.urlencode(
        {"key": KEY, "q": q, "per_page": 50, "safesearch": "true", "min_width": 1920})
    try:
        j = json.load(urllib.request.urlopen(urllib.request.Request(u, headers=UA), timeout=60))
    except Exception as e:
        print(q, "FAIL", e, getattr(e, "read", lambda: b"")()[:200], file=sys.stderr); found[q] = []; continue
    rows = []
    for h in j.get("hits", []):
        v = h["videos"].get("large") or h["videos"].get("medium") or {}
        rows.append({"id": f"px{h['id']}", "tags": h.get("tags"), "sec": h.get("duration"),
                     "w": v.get("width"), "h": v.get("height"), "page": h.get("pageURL"),
                     "user": h.get("user"), "views": h.get("views")})
        if h["id"] not in seen and v.get("thumbnail"):
            seen.add(h["id"])
            try:
                (out_dir / "pix" / f"px{h['id']}.jpg").write_bytes(urllib.request.urlopen(urllib.request.Request(v["thumbnail"], headers=UA), timeout=60).read())
            except Exception:
                pass
    found[q] = rows
    print(q, "OK", j.get("totalHits"), len(rows), file=sys.stderr)
json.dump(found, open(out_dir / "found.json", "w"), ensure_ascii=False, indent=1)
