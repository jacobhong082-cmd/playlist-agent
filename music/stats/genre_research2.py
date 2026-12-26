"""새 장르 시장 분석 2차 (읽기만, Jacob 12/26 "조금만 더 시장 조사").
- 크리스마스·연말 영상 제외, 최근 6개월, 미국·영국
- 후보 3개 장르의 세부 장르별 비교
- 최근 6개월 안에 만든 채널: 최근 영상 30개의 평균·중간 조회수, 한 달 구독자 증가, 나라, 설명에 AI 언급
결과: genres2/genres2.json"""
import datetime as dt, json, re, statistics, sys
from pathlib import Path
import requests
sys.path.insert(0, "hub")
import youtube

H = {"Authorization": f"Bearer {youtube.token()}"}
Y = youtube.YT
now = dt.datetime.now(dt.timezone.utc)
after = (now - dt.timedelta(days=183)).strftime("%Y-%m-%dT00:00:00Z")
new_since = (now - dt.timedelta(days=183)).date().isoformat()
HOLI = re.compile(r"christmas|xmas|holiday|santa|noel|new year|halloween|thanksgiving|크리스마스", re.I)
SUB = {
    "house": {"jazz house": "jazz house mix", "chill house": "chill house mix relax", "deep house night": "deep house night drive mix",
              "lounge": "lounge music chill bar", "tropical house": "tropical house relax mix", "afro house": "afro house mix"},
    "piano": {"study piano": "piano music for studying focus", "classical study": "classical music for studying",
              "dark academia": "dark academia classical playlist", "ghibli piano": "ghibli piano relaxing", "sad piano": "sad piano music"},
    "fantasy": {"celtic": "celtic fantasy music", "tavern": "medieval tavern music", "nordic": "nordic viking music",
                "cozy fantasy": "cozy fantasy ambience music", "elven": "elven fantasy music"},
}
res = {"asof": now.date().isoformat(), "after": after[:10], "groups": {}}
yt_get = lambda path, **p: requests.get(Y + path, headers=H, timeout=30, params=p).json()


def search(q):
    ids = {}
    for region in ("US", "GB"):
        r = yt_get("/search", part="snippet", q=q, type="video", videoDuration="long", publishedAfter=after,
                   order="viewCount", maxResults=50, regionCode=region, relevanceLanguage="en")
        if "error" in r:
            print(q, region, "ERR", r["error"].get("message"), file=sys.stderr); continue
        for i in r.get("items", []):
            ids.setdefault(i["id"]["videoId"], 1)
    return list(ids)


def videos(ids):
    out = []
    for k in range(0, len(ids), 50):
        out += yt_get("/videos", part="snippet,statistics,contentDetails", id=",".join(ids[k:k + 50])).get("items", [])
    return out


def channels(cids):
    out = {}
    for k in range(0, len(cids), 50):
        for c in yt_get("/channels", part="snippet,statistics,contentDetails", id=",".join(cids[k:k + 50])).get("items", []):
            out[c["id"]] = c
    return out


def channel_detail(c):
    up = c["contentDetails"]["relatedPlaylists"]["uploads"]
    items = yt_get("/playlistItems", part="contentDetails", playlistId=up, maxResults=30).get("items", [])
    vs = videos([i["contentDetails"]["videoId"] for i in items])
    views = [int(v["statistics"].get("viewCount", 0)) for v in vs]
    since = dt.date.fromisoformat(c["snippet"]["publishedAt"][:10])
    months = max((now.date() - since).days / 30.4, 0.5)
    subs = int(c["statistics"].get("subscriberCount", 0) or 0)
    desc = (c["snippet"].get("description", "") + " " + " ".join(v["snippet"].get("description", "")[:400] for v in vs[:5]))
    return {"channel": c["snippet"]["title"], "since": since.isoformat(), "country": c["snippet"].get("country"),
            "subs": subs, "subs_per_month": int(subs / months), "videos": int(c["statistics"].get("videoCount", 0)),
            "recent_avg_views": int(statistics.mean(views)) if views else 0,
            "recent_median_views": int(statistics.median(views)) if views else 0,
            "holiday_share": round(sum(1 for v in vs if HOLI.search(v["snippet"]["title"])) / max(len(vs), 1), 2),
            "mentions_ai": bool(re.search(r"\bAI\b|artificial intelligence|suno|udio|ai-generated|ai generated", desc)),
            "says_no_ai": bool(re.search(r"no ai|not ai|human[- ]made|without ai", desc, re.I)),
            "sample_titles": [v["snippet"]["title"] for v in vs[:3]]}


for grp, subs in SUB.items():
    G = {}
    for name, q in subs.items():
        vs = [v for v in videos(search(q)) if not HOLI.search(v["snippet"]["title"])]
        chs = channels(list({v["snippet"]["channelId"] for v in vs}))
        rows = []
        for v in vs:
            c = chs.get(v["snippet"]["channelId"], {})
            rows.append({"title": v["snippet"]["title"], "views": int(v["statistics"].get("viewCount", 0)),
                         "published": v["snippet"]["publishedAt"][:10], "duration": v["contentDetails"]["duration"],
                         "channel": v["snippet"]["channelTitle"], "cid": v["snippet"]["channelId"],
                         "subs": int(c.get("statistics", {}).get("subscriberCount", 0) or 0),
                         "since": c.get("snippet", {}).get("publishedAt", "")[:10], "country": c.get("snippet", {}).get("country")})
        rows.sort(key=lambda x: -x["views"])
        v_ = [x["views"] for x in rows]
        newc = {}
        for x in rows:
            if x["since"] >= new_since and x["cid"] not in newc and len(newc) < 5:
                newc[x["cid"]] = channel_detail(chs[x["cid"]])
        countries = {}
        for x in rows[:40]:
            countries[x["country"] or "?"] = countries.get(x["country"] or "?", 0) + 1
        G[name] = {"query": q, "videos": len(rows), "median_views": int(statistics.median(v_)) if v_ else 0,
                   "top10_median": int(statistics.median(v_[:10])) if v_ else 0,
                   "over_100k": sum(1 for v in v_ if v >= 100000), "over_1m": sum(1 for v in v_ if v >= 1000000),
                   "median_subs": int(statistics.median([x["subs"] for x in rows])) if rows else 0,
                   "new_channel_share": round(sum(1 for x in rows if x["since"] >= new_since) / max(len(rows), 1), 2),
                   "countries_top40": dict(sorted(countries.items(), key=lambda t: -t[1])[:6]),
                   "new_channels": list(newc.values()), "top": rows[:8]}
        print(grp, name, len(rows), G[name]["median_views"], len(newc), file=sys.stderr)
    res["groups"][grp] = G
Path("genres2").mkdir(exist_ok=True)
Path("genres2/genres2.json").write_text(json.dumps(res, ensure_ascii=False, indent=1))
