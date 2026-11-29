"""유튜브 공개 데이터로 시장 조사: 검색어마다 조회수 많은 영상 상위 25개의 제목·채널·조회수·길이·올린 날짜.
결과: out/market.md (사람이 읽는 표) + out/market.json"""
import json, os, re, sys
import requests
sys.path.insert(0, "hub")
import youtube  # noqa: E402

t = youtube.token()
H = {"Authorization": f"Bearer {t}"}
qs = json.load(open("music/research/queries.json"))["queries"]


def dur(s):
    m = re.match(r"PT(?:(\d+)H)?(?:(\d+)M)?(?:(\d+)S)?", s or "")
    h, mi, se = (int(x or 0) for x in m.groups()) if m else (0, 0, 0)
    return h * 60 + mi + se / 60


out, md = {}, ["# 유튜브 시장 조사 (조회수 순 상위 25개)\n"]
for q in qs:
    r = requests.get(youtube.YT + "/search", headers=H, timeout=30, params={
        "part": "id", "q": q, "type": "video", "order": "viewCount", "maxResults": 25,
        "relevanceLanguage": "en"})
    r.raise_for_status()
    ids = [i["id"]["videoId"] for i in r.json().get("items", [])]
    v = requests.get(youtube.YT + "/videos", headers=H, timeout=30, params={
        "part": "snippet,statistics,contentDetails", "id": ",".join(ids)}).json().get("items", [])
    rows = sorted(({"title": x["snippet"]["title"], "channel": x["snippet"]["channelTitle"],
                    "views": int(x["statistics"].get("viewCount", 0)),
                    "minutes": round(dur(x["contentDetails"]["duration"])),
                    "date": x["snippet"]["publishedAt"][:10], "id": x["id"]} for x in v),
                  key=lambda z: -z["views"])
    out[q] = rows
    md.append(f"\n## {q}\n\n| 조회수 | 길이(분) | 날짜 | 채널 | 제목 |\n|---|---|---|---|---|")
    for z in rows:
        md.append(f"| {z['views']:,} | {z['minutes']} | {z['date']} | {z['channel']} | {z['title'].replace('|', '/')} |")
    print(q, len(rows), flush=True)

os.makedirs("out", exist_ok=True)
json.dump(out, open("out/market.json", "w"), ensure_ascii=False, indent=1)
open("out/market.md", "w").write("\n".join(md) + "\n")
