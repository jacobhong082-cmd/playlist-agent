"""채널 수치·비교 보기 (읽기만, Jacob 승인 12/23).
- 우리 영상: 조회수, 시청 시간, 평균 시청 길이, 유입 경로, 국가, 노출·클릭률(API가 주면)
- 비교: 최근 올라온 비슷한 영상과 그 채널 구독자 수 (유튜브 검색)
결과: stats.json"""
import datetime as dt, json, sys
from pathlib import Path
import requests
sys.path.insert(0, "hub")
import youtube

H = {"Authorization": f"Bearer {youtube.token()}"}
A = "https://youtubeanalytics.googleapis.com/v2/reports"
end = dt.datetime.utcnow().date().isoformat()
out = {"asof": end}


def rep(**p):
    p.update({"ids": "channel==MINE", "startDate": "2026-12-01", "endDate": end})
    r = requests.get(A, headers=H, params=p, timeout=60)
    try:
        return {"status": r.status_code, "body": r.json()}
    except ValueError:
        return {"status": r.status_code, "body": r.text[:300]}


ch = requests.get(youtube.YT + "/channels", headers=H, params={"part": "contentDetails,statistics", "mine": "true"}).json()["items"][0]
out["channel"] = ch["statistics"]
out["per_video"] = rep(metrics="views,estimatedMinutesWatched,averageViewDuration,averageViewPercentage,subscribersGained",
                       dimensions="video", sort="-views", maxResults=20)
out["traffic"] = rep(metrics="views,estimatedMinutesWatched", dimensions="insightTrafficSourceType", sort="-views")
out["country"] = rep(metrics="views", dimensions="country", sort="-views", maxResults=10)
out["impressions"] = rep(metrics="impressions,impressionClickThroughRate", dimensions="video")

# 비교: 12/1 이후 올라온 비슷한 영상 (조회수·채널 구독자)
comp = []
for q in ["christmas jazz cafe", "seoul night jazz", "cozy coffee shop jazz", "night jazz whiskey"]:
    s = requests.get(youtube.YT + "/search", headers=H, timeout=30, params={
        "part": "snippet", "q": q, "type": "video", "videoDuration": "long", "publishedAfter": "2026-11-20T00:00:00Z",
        "order": "viewCount", "maxResults": 25}).json().get("items", [])
    vids = [i["id"]["videoId"] for i in s]
    if not vids:
        continue
    vs = requests.get(youtube.YT + "/videos", headers=H, timeout=30,
                      params={"part": "snippet,statistics,contentDetails", "id": ",".join(vids)}).json().get("items", [])
    chs = {c["id"]: c for c in requests.get(youtube.YT + "/channels", headers=H, timeout=30, params={
        "part": "statistics,snippet", "id": ",".join({v["snippet"]["channelId"] for v in vs})}).json().get("items", [])}
    for v in vs:
        c = chs.get(v["snippet"]["channelId"], {})
        comp.append({"q": q, "title": v["snippet"]["title"], "published": v["snippet"]["publishedAt"][:10],
                     "views": int(v["statistics"].get("viewCount", 0)), "duration": v["contentDetails"]["duration"],
                     "channel": v["snippet"]["channelTitle"], "subs": int(c.get("statistics", {}).get("subscriberCount", 0) or 0),
                     "channel_videos": int(c.get("statistics", {}).get("videoCount", 0) or 0),
                     "channel_since": c.get("snippet", {}).get("publishedAt", "")[:10]})
out["compare"] = comp
Path("stats.json").write_text(json.dumps(out, ensure_ascii=False, indent=1))
print("ok", len(comp))
