"""새 장르 3차 더블체크 (읽기만, Jacob 12/26 "더블 체크 한 번만 더").
잘 된 영상만 보면 성공한 채널만 보이는 문제(생존자 편향)를 막으려고,
최신순 검색으로 '최근 6개월 안에 만든 채널'을 넓게 모은 뒤
각 채널의 최근 영상(2주 넘은 것) 중간 조회수로 성공·실패 비율을 셈.
결과: genres3/genres3.json"""
import datetime as dt, json, re, statistics, sys
from pathlib import Path
import requests
sys.path.insert(0, "hub")
import youtube

H = {"Authorization": f"Bearer {youtube.token()}"}
Y = youtube.YT
now = dt.datetime.now(dt.timezone.utc)
after = (now - dt.timedelta(days=60)).strftime("%Y-%m-%dT00:00:00Z")
new_since = (now - dt.timedelta(days=183)).date().isoformat()
old_cut = (now - dt.timedelta(days=14)).isoformat()
HOLI = re.compile(r"christmas|xmas|holiday|santa|new year|halloween", re.I)
G = {
    "focus_study": ["deep focus music for studying", "study music piano cello", "music for deep work concentration"],
    "cozy_fantasy": ["cozy fantasy music ambience", "celtic medieval music relaxing", "fantasy cottage ambience music"],
    "house": ["jazz house mix", "chill house mix", "deep house mix relax"],
    "cafe_jazz_now": ["coffee shop jazz music", "night jazz relaxing", "cafe jazz playlist"],
}
get = lambda path, **p: requests.get(Y + path, headers=H, timeout=30, params=p).json()
res = {"asof": now.date().isoformat(), "genres": {}}
for g, qs in G.items():
    cids = set()
    for q in qs:
        r = get("/search", part="snippet", q=q, type="video", videoDuration="long", publishedAfter=after,
                order="date", maxResults=50, regionCode="US", relevanceLanguage="en")
        if "error" in r:
            print(g, q, "ERR", r["error"].get("message"), file=sys.stderr); continue
        cids |= {i["snippet"]["channelId"] for i in r.get("items", [])}
    chs = []
    cl = list(cids)
    for k in range(0, len(cl), 50):
        chs += get("/channels", part="snippet,statistics,contentDetails", id=",".join(cl[k:k + 50])).get("items", [])
    new = [c for c in chs if c["snippet"]["publishedAt"][:10] >= new_since]
    rows = []
    for c in new:
        it = get("/playlistItems", part="contentDetails", playlistId=c["contentDetails"]["relatedPlaylists"]["uploads"], maxResults=30).get("items", [])
        ids = [i["contentDetails"]["videoId"] for i in it]
        vs = get("/videos", part="snippet,statistics", id=",".join(ids)).get("items", []) if ids else []
        vs = [v for v in vs if v["snippet"]["publishedAt"] < old_cut and not HOLI.search(v["snippet"]["title"])]
        if len(vs) < 3:
            continue
        views = sorted(int(v["statistics"].get("viewCount", 0)) for v in vs)
        rows.append({"channel": c["snippet"]["title"], "since": c["snippet"]["publishedAt"][:10],
                     "subs": int(c["statistics"].get("subscriberCount", 0) or 0), "n": len(views),
                     "median": int(statistics.median(views)), "best": views[-1],
                     "titles": [v["snippet"]["title"] for v in vs[:2]]})
    med = [r["median"] for r in rows]
    res["genres"][g] = {
        "new_channels_checked": len(rows),
        "median_of_medians": int(statistics.median(med)) if med else 0,
        "share_ge_1k": round(sum(m >= 1000 for m in med) / max(len(med), 1), 2),
        "share_ge_10k": round(sum(m >= 10000 for m in med) / max(len(med), 1), 2),
        "share_one_hit": round(sum(1 for r in rows if r["best"] >= 100000 and r["median"] < 2000) / max(len(rows), 1), 2),
        "top": sorted(rows, key=lambda r: -r["median"])[:8],
    }
    print(g, len(rows), res["genres"][g]["median_of_medians"], res["genres"][g]["share_ge_1k"], res["genres"][g]["share_ge_10k"], file=sys.stderr)
Path("genres3").mkdir(exist_ok=True)
Path("genres3/genres3.json").write_text(json.dumps(res, ensure_ascii=False, indent=1))
