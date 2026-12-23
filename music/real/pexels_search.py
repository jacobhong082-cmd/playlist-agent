"""Pexels 무료 영상 후보 찾기 (API 키 없이 검색 페이지에서 영상 번호만 모음).
사용: python music/real/pexels_search.py "<검색어>" ... > found.json"""
import json, re, sys, urllib.parse, urllib.request

UA = "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/605.1.15 (KHTML, like Gecko) Version/17.0 Safari/605.1.15"
out = {}
for q in sys.argv[1:]:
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
