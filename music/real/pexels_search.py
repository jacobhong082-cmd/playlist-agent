"""Pexels 무료 영상 후보 찾기 (API 키 없이 검색 페이지에서 영상 번호만 모음).
사용: python music/real/pexels_search.py "<검색어>" ... > found.json"""
import json, os, re, sys, urllib.parse, urllib.request

UA = "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/605.1.15 (KHTML, like Gecko) Version/17.0 Safari/605.1.15"
out = {}
KEY = os.environ.get("PEXELS_API_KEY", "").strip()
for q in sys.argv[1:]:
    if KEY:  # 무료 Pexels API (검색 페이지는 403으로 막힘, 12/23)
        try:
            u = "https://api.pexels.com/videos/search?" + urllib.parse.urlencode(
                {"query": q, "orientation": "landscape", "size": "large", "per_page": 40})
            j = json.load(urllib.request.urlopen(urllib.request.Request(u, headers={"Authorization": KEY, "User-Agent": UA}), timeout=60))
            out[q] = [{"id": str(v["id"]), "url": v.get("url"), "w": v.get("width"), "h": v.get("height"),
                       "sec": v.get("duration"), "pic": v.get("image")} for v in j.get("videos", [])]
            print(q, "API OK", len(out[q]), file=sys.stderr)
        except Exception as e:
            print(q, "API FAIL", e, file=sys.stderr)
            out[q] = []
        continue
    url = "https://www.pexels.com/search/videos/" + urllib.parse.quote(q) + "/?orientation=landscape"
    try:
        req = urllib.request.Request(url, headers={"User-Agent": UA, "Accept-Language": "en-US,en;q=0.9"})
        html = urllib.request.urlopen(req, timeout=60).read().decode("utf-8", "ignore")
        ids = list(dict.fromkeys(re.findall(r"/video/[a-z0-9-]*?-(\d{6,9})/", html)))
        print(q, "OK", len(html), len(ids), file=sys.stderr)
        out[q] = ids[:40]
    except Exception as e:
        print(q, "FAIL", e, file=sys.stderr)
        out[q] = []
print(json.dumps(out, ensure_ascii=False, indent=1))
