# rerun 2026-12-27 after quota reset
"""YESSA 시청자 유입 경로 분석 (읽기만, Jacob 12/26 "뭘로 시청자들을 유입시킬지 분석").
유입 후보(주제)별로 쇼츠를 두 가지로 모아요.
1) 최신순: 최근 60일 쇼츠를 올린 '최근 6개월 안에 만든 채널'을 넓게 모아, 각 채널의 최근 쇼츠(2주 넘은 것)
   중간 조회수로 성공/실패 비율을 셈 (생존자 편향 방지).
2) 조회수순: 최근 90일 상위 쇼츠 (천장이 어디인지, 제목 패턴 참고용).
결과: out/yessa_hooks.json"""
import datetime as dt, json, re, statistics, sys
from pathlib import Path
import requests
sys.path.insert(0, "hub")
import youtube

H = {"Authorization": f"Bearer {youtube.token()}"}
Y = youtube.YT
now = dt.datetime.now(dt.timezone.utc)
after60 = (now - dt.timedelta(days=60)).strftime("%Y-%m-%dT00:00:00Z")
after90 = (now - dt.timedelta(days=90)).strftime("%Y-%m-%dT00:00:00Z")
new_since = (now - dt.timedelta(days=183)).date().isoformat()
old_cut = (now - dt.timedelta(days=14)).isoformat()
HOLI = re.compile(r"christmas|xmas|holiday|santa|new year|halloween", re.I)
G = {
    "trainee_story": ["kpop trainee life", "kpop trainee story", "idol trainee day in my life"],
    "ai_idol": ["ai kpop idol", "ai girl group", "virtual kpop idol"],
    "ai_story_series": ["ai short drama episode", "ai animated story part 1", "ai cinematic story series"],
    "kpop_dance": ["kpop dance cover", "kpop dance challenge", "kpop dance practice"],
    "korea_culture": ["korea culture shock foreigner", "living in korea", "foreigner in korea"],
    "kpop_funny": ["kpop idols funny moments", "kpop funny", "kpop idol reaction"],
    "kpop_audition": ["kpop audition", "kpop survival show", "kpop debut evaluation"],
}
get = lambda path, **p: requests.get(Y + path, headers=H, timeout=30, params=p).json()
quota_err = []
res = {"asof": now.date().isoformat(), "method": __doc__, "groups": {}}
for g, qs in G.items():
    cids = set()
    for q in qs:
        r = get("/search", part="snippet", q=q, type="video", videoDuration="short", publishedAfter=after60,
                order="date", maxResults=50, regionCode="US", relevanceLanguage="en")
        if "error" in r:
            quota_err.append(f"{g}/{q}: {r['error'].get('message')}"); continue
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
                     "titles": [v["snippet"]["title"] for v in vs[:3]]})
    med = [r["median"] for r in rows]
    # 조회수순 상위 (천장)
    top = []
    r = get("/search", part="snippet", q=qs[0], type="video", videoDuration="short", publishedAfter=after90,
            order="viewCount", maxResults=25, regionCode="US", relevanceLanguage="en")
    if "error" in r:
        quota_err.append(f"{g}/top: {r['error'].get('message')}")
    ids = [i["id"]["videoId"] for i in r.get("items", [])]
    if ids:
        vs = get("/videos", part="snippet,statistics", id=",".join(ids)).get("items", [])
        cmap = {}
        cl = list({v["snippet"]["channelId"] for v in vs})
        for c in get("/channels", part="statistics,snippet", id=",".join(cl)).get("items", []):
            cmap[c["id"]] = c
        for v in vs:
            c = cmap.get(v["snippet"]["channelId"], {})
            top.append({"title": v["snippet"]["title"], "channel": v["snippet"]["channelTitle"],
                        "views": int(v["statistics"].get("viewCount", 0)),
                        "subs": int(c.get("statistics", {}).get("subscriberCount", 0) or 0),
                        "channel_since": c.get("snippet", {}).get("publishedAt", "")[:10]})
        top.sort(key=lambda x: -x["views"])
    res["groups"][g] = {
        "queries": qs, "channels_seen": len(chs), "new_channels_checked": len(rows),
        "median_of_medians": int(statistics.median(med)) if med else 0,
        "share_ge_1k": round(sum(m >= 1000 for m in med) / max(len(med), 1), 2),
        "share_ge_10k": round(sum(m >= 10000 for m in med) / max(len(med), 1), 2),
        "share_one_hit": round(sum(1 for r in rows if r["best"] >= 100000 and r["median"] < 2000) / max(len(rows), 1), 2),
        "best_new": sorted(rows, key=lambda r: -r["median"])[:8],
        "top_recent": top[:12],
        "top_median": int(statistics.median([t["views"] for t in top])) if top else 0,
    }
    print(g, len(chs), len(rows), res["groups"][g]["median_of_medians"], res["groups"][g]["share_ge_1k"], res["groups"][g]["share_ge_10k"], file=sys.stderr)
res["errors"] = quota_err
Path("out").mkdir(exist_ok=True)
Path("out/yessa_hooks.json").write_text(json.dumps(res, ensure_ascii=False, indent=1))
print("errors:", quota_err[:5], file=sys.stderr)
