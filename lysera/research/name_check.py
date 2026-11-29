"""LYSERA 이름 후보 중복 확인: 그룹 이름은 채널 검색 상위 5 + 'X kpop' 영상 조회수 상위 5, 멤버 이름은 'kpop idol X' 영상 상위 5."""
import json, os, sys
import requests
sys.path.insert(0, "hub")
import youtube  # noqa: E402

H = {"Authorization": f"Bearer {youtube.token()}"}
cfg = json.load(open("lysera/research/names.json"))


def vids(q):
    r = requests.get(youtube.YT + "/search", headers=H, timeout=30,
                     params={"part": "id", "q": q, "type": "video", "maxResults": 5, "order": "relevance"})
    r.raise_for_status()
    ids = [i["id"]["videoId"] for i in r.json().get("items", [])]
    if not ids:
        return []
    return [f"- {x['snippet']['title']} | {x['snippet']['channelTitle']} | 조회 {int(x['statistics'].get('viewCount', 0)):,} | {x['snippet']['publishedAt'][:10]}"
            for x in requests.get(youtube.YT + "/videos", headers=H, timeout=30, params={
                "part": "snippet,statistics", "id": ",".join(ids)}).json().get("items", [])]


def chans(q):
    r = requests.get(youtube.YT + "/search", headers=H, timeout=30, params={"part": "id", "q": q, "type": "channel", "maxResults": 5})
    r.raise_for_status()
    ids = [i["id"]["channelId"] for i in r.json().get("items", [])]
    if not ids:
        return []
    return [f"- {c['snippet']['title']} | 구독 {int(c['statistics'].get('subscriberCount', 0)):,} | 영상 {c['statistics'].get('videoCount')}"
            for c in requests.get(youtube.YT + "/channels", headers=H, timeout=30, params={
                "part": "snippet,statistics", "id": ",".join(ids)}).json().get("items", [])]


md = ["# LYSERA 이름 중복 확인\n"]
for n in cfg["groups"]:
    md += [f"\n## 그룹 {n}\n\n채널:"] + chans(n) + ["\n영상 (" + n + " kpop):"] + vids(n + " kpop")
    print(n, flush=True)
for n in cfg["members"]:
    md += [f"\n## 멤버 {n}\n\n영상 (kpop idol {n}):"] + vids("kpop idol " + n)
    print(n, flush=True)
os.makedirs("out", exist_ok=True)
open("out/names.md", "w").write("\n".join(md) + "\n")
