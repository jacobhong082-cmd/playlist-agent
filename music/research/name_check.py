"""채널 이름 후보마다 유튜브 채널 검색 상위 5개 (이름·구독자·영상 수)를 보여줍니다. 결과: out/names.md"""
import json, os, sys
import requests
sys.path.insert(0, "hub")
import youtube  # noqa: E402

H = {"Authorization": f"Bearer {youtube.token()}"}
names = json.load(open("music/research/names.json"))["names"]
md = ["# 채널 이름 중복 확인\n"]
for n in names:
    r = requests.get(youtube.YT + "/search", headers=H, timeout=30,
                     params={"part": "id", "q": n, "type": "channel", "maxResults": 5})
    r.raise_for_status()
    ids = [i["id"]["channelId"] for i in r.json().get("items", [])]
    ch = requests.get(youtube.YT + "/channels", headers=H, timeout=30,
                      params={"part": "snippet,statistics", "id": ",".join(ids)}).json().get("items", []) if ids else []
    md.append(f"\n## {n}\n")
    for c in ch:
        s = c["statistics"]
        md.append(f"- {c['snippet']['title']} | 구독 {int(s.get('subscriberCount', 0)):,} | 영상 {s.get('videoCount')} | {c['snippet'].get('customUrl', '')}")
    print(n, len(ch), flush=True)
os.makedirs("out", exist_ok=True)
open("out/names.md", "w").write("\n".join(md) + "\n")
