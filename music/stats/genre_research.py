"""새 장르 음악 채널 시장 분석 (읽기만, Jacob 12/26 "장르 시장 분석 먼저").
장르별로 최근 3개월 올라온 긴 영상(20분+) 상위 50개를 미국·영국 기준으로 모아
조회수, 채널 구독자, 채널 개설일(새 채널 여부), 제목, 썸네일을 저장.
결과: genres/genres.json, genres/thumbs/<genre>_<n>.jpg"""
import datetime as dt, json, statistics, sys, urllib.request
from pathlib import Path
import requests
sys.path.insert(0, "hub")
import youtube

H = {"Authorization": f"Bearer {youtube.token()}"}
Y = youtube.YT
now = dt.datetime.utcnow()
after = (now - dt.timedelta(days=92)).strftime("%Y-%m-%dT00:00:00Z")
new_since = (now - dt.timedelta(days=183)).date().isoformat()  # 6개월 안에 만든 채널 = 새 채널
GENRES = {
    "lofi": "lofi hip hop beats to study",
    "synthwave": "synthwave retrowave mix",
    "classical_piano": "classical piano music for studying",
    "ambient_sleep": "ambient sleep music",
    "deep_house": "chill deep house mix",
    "phonk": "phonk mix",
    "city_pop": "city pop playlist",
    "epic_orchestral": "epic orchestral cinematic music",
    "fantasy_celtic": "celtic fantasy medieval music",
    "acoustic_guitar": "acoustic guitar instrumental relaxing",
    "workout_edm": "workout music mix gym",
    "rnb_soul": "r&b soul playlist",
    "bossa_nova": "bossa nova playlist",
    "spa_meditation": "meditation spa music",
}
out_dir = Path("genres"); (out_dir / "thumbs").mkdir(parents=True, exist_ok=True)
res = {"asof": now.date().isoformat(), "published_after": after[:10], "new_channel_since": new_since, "genres": {}}
for g, q in GENRES.items():
    vids = {}
    for region in ("US", "GB"):
        r = requests.get(Y + "/search", headers=H, timeout=30, params={
            "part": "snippet", "q": q, "type": "video", "videoDuration": "long", "publishedAfter": after,
            "order": "viewCount", "maxResults": 50, "regionCode": region, "relevanceLanguage": "en"}).json()
        if "error" in r:
            print(g, region, "ERR", r["error"].get("message"), file=sys.stderr); continue
        for i in r.get("items", []):
            vids.setdefault(i["id"]["videoId"], region)
    ids = list(vids)
    rows = []
    for k in range(0, len(ids), 50):
        vs = requests.get(Y + "/videos", headers=H, timeout=30, params={
            "part": "snippet,statistics,contentDetails", "id": ",".join(ids[k:k + 50])}).json().get("items", [])
        cids = list({v["snippet"]["channelId"] for v in vs})
        chs = {}
        for m in range(0, len(cids), 50):
            for c in requests.get(Y + "/channels", headers=H, timeout=30, params={
                    "part": "statistics,snippet", "id": ",".join(cids[m:m + 50])}).json().get("items", []):
                chs[c["id"]] = c
        for v in vs:
            c = chs.get(v["snippet"]["channelId"], {})
            st = c.get("statistics", {})
            rows.append({"id": v["id"], "title": v["snippet"]["title"], "published": v["snippet"]["publishedAt"][:10],
                         "views": int(v["statistics"].get("viewCount", 0)), "duration": v["contentDetails"]["duration"],
                         "channel": v["snippet"]["channelTitle"], "channel_id": v["snippet"]["channelId"],
                         "subs": int(st.get("subscriberCount", 0) or 0), "channel_videos": int(st.get("videoCount", 0) or 0),
                         "channel_since": c.get("snippet", {}).get("publishedAt", "")[:10],
                         "thumb": v["snippet"]["thumbnails"].get("high", {}).get("url")})
    rows.sort(key=lambda x: -x["views"])
    views = [x["views"] for x in rows]
    new = [x for x in rows if x["channel_since"] >= new_since]
    newch = {}
    for x in new:
        b = newch.setdefault(x["channel"], {"channel": x["channel"], "since": x["channel_since"], "subs": x["subs"],
                                            "videos": x["channel_videos"], "best_views": 0, "best_title": ""})
        if x["views"] > b["best_views"]:
            b["best_views"], b["best_title"] = x["views"], x["title"]
    res["genres"][g] = {
        "query": q, "videos": len(rows),
        "median_views": int(statistics.median(views)) if views else 0,
        "top10_median": int(statistics.median(views[:10])) if views else 0,
        "over_100k": sum(1 for v in views if v >= 100000),
        "channels": len({x["channel"] for x in rows}),
        "median_subs": int(statistics.median([x["subs"] for x in rows])) if rows else 0,
        "new_channel_videos": len(new),
        "new_channels": sorted(newch.values(), key=lambda b: -b["best_views"])[:8],
        "top": rows[:15],
    }
    for n, x in enumerate(rows[:4], 1):
        try:
            (out_dir / "thumbs" / f"{g}_{n}.jpg").write_bytes(urllib.request.urlopen(x["thumb"], timeout=30).read())
        except Exception:
            pass
    print(g, len(rows), res["genres"][g]["median_views"], len(new), file=sys.stderr)
(out_dir / "genres.json").write_text(json.dumps(res, ensure_ascii=False, indent=1))
