"""LYSERA 시장 조사: 검색어마다 (1) 역대 조회수 상위 (2) 최근(recent_after 이후) 조회수 상위 영상 25개 + 채널 구독자 수.
결과: out/kpop_market.md, out/kpop_market.json"""
import json, os, re, sys
import requests
sys.path.insert(0, "hub")
import youtube  # noqa: E402

H = {"Authorization": f"Bearer {youtube.token()}"}
cfg = json.load(open("lysera/research/queries.json"))


def dur(s):
    m = re.match(r"PT(?:(\d+)H)?(?:(\d+)M)?(?:(\d+)S)?", s or "")
    h, mi, se = (int(x or 0) for x in m.groups()) if m else (0, 0, 0)
    return round(h * 3600 + mi * 60 + se)


def search(q, after=None):
    p = {"part": "id", "q": q, "type": "video", "order": "viewCount", "maxResults": 25, "relevanceLanguage": "en"}
    if after:
        p["publishedAfter"] = after
    r = requests.get(youtube.YT + "/search", headers=H, timeout=30, params=p)
    r.raise_for_status()
    ids = [i["id"]["videoId"] for i in r.json().get("items", [])]
    if not ids:
        return []
    v = requests.get(youtube.YT + "/videos", headers=H, timeout=30, params={
        "part": "snippet,statistics,contentDetails", "id": ",".join(ids)}).json().get("items", [])
    return sorted(({"title": x["snippet"]["title"], "channel": x["snippet"]["channelTitle"],
                    "channelId": x["snippet"]["channelId"],
                    "views": int(x["statistics"].get("viewCount", 0)),
                    "likes": int(x["statistics"].get("likeCount", 0) or 0),
                    "comments": int(x["statistics"].get("commentCount", 0) or 0),
                    "seconds": dur(x["contentDetails"]["duration"]),
                    "date": x["snippet"]["publishedAt"][:10], "id": x["id"],
                    "thumb": x["snippet"]["thumbnails"].get("high", {}).get("url", "")} for x in v),
                  key=lambda z: -z["views"])


out, chans = {}, set()
for q in cfg["queries"]:
    out[q] = {"all": search(q), "recent": search(q, cfg.get("recent_after"))}
    for k in ("all", "recent"):
        chans |= {z["channelId"] for z in out[q][k]}
    print(q, len(out[q]["all"]), len(out[q]["recent"]), flush=True)

subs = {}
cl = list(chans)
for i in range(0, len(cl), 50):
    for c in requests.get(youtube.YT + "/channels", headers=H, timeout=30, params={
            "part": "snippet,statistics", "id": ",".join(cl[i:i + 50])}).json().get("items", []):
        s = c["statistics"]
        subs[c["id"]] = {"name": c["snippet"]["title"], "subs": int(s.get("subscriberCount", 0) or 0),
                         "videos": int(s.get("videoCount", 0) or 0), "views": int(s.get("viewCount", 0) or 0),
                         "created": c["snippet"]["publishedAt"][:10], "country": c["snippet"].get("country", "")}

md = ["# LYSERA 시장 조사 (유튜브 공개 데이터)\n"]
for q, d in out.items():
    for k, label in (("all", "역대"), ("recent", "최근 " + cfg.get("recent_after", "")[:10] + " 이후")):
        md.append(f"\n## {q} — {label}\n\n| 조회수 | 좋아요 | 길이(초) | 날짜 | 채널(구독자) | 제목 |\n|---|---|---|---|---|---|")
        for z in d[k]:
            c = subs.get(z["channelId"], {})
            md.append(f"| {z['views']:,} | {z['likes']:,} | {z['seconds']} | {z['date']} | {z['channel']} ({c.get('subs', 0):,}) | {z['title'].replace('|', '/')} |")
md.append("\n## 채널 목록 (구독자 순)\n\n| 구독자 | 영상 수 | 총 조회수 | 개설 | 나라 | 채널 |\n|---|---|---|---|---|---|")
for c in sorted(subs.values(), key=lambda c: -c["subs"]):
    md.append(f"| {c['subs']:,} | {c['videos']:,} | {c['views']:,} | {c['created']} | {c['country']} | {c['name']} |")

os.makedirs("out", exist_ok=True)
json.dump({"videos": out, "channels": subs}, open("out/kpop_market.json", "w"), ensure_ascii=False, indent=1)
open("out/kpop_market.md", "w").write("\n".join(md) + "\n")
