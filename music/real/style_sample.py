"""화면 스타일 시안: 회차의 곡 3개를 15초씩 이어 실제 장면으로 45초짜리 영상을 만듭니다 (1080p 원본 화질).
사용: PLAYLIST_STYLE=cinema python music/real/style_sample.py <episode.json> <곡 폴더> <장면 폴더> <out>"""
import json, subprocess, sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
import real_video as rv  # noqa: E402

ep = json.load(open(sys.argv[1]))
songs, clips, out = Path(sys.argv[2]), Path(sys.argv[3]), Path(sys.argv[4])
out.mkdir(parents=True, exist_ok=True)
picks = [s for s in ep["songs"] if (songs / f"{s['slug']}.mp3").exists()][1:4]
# 장면 바꿔 끼우기 (AI 장면 시안용): CLIP_OVERRIDE='["ai_whiskey","ai_namsan"]' → 앞 곡들부터 차례로
import os
for s, cid in zip(picks, json.loads(os.environ.get("CLIP_OVERRIDE", "[]"))):
    s["clip"] = cid
SEG, CF = 17.0, 3.0
ins, fc = [], []
for i, s in enumerate(picks):
    ins += ["-ss", "40", "-t", str(SEG), "-i", str(songs / f"{s['slug']}.mp3")]
chain, last = [], "[0:a]"
for i in range(1, len(picks)):
    chain.append(f"{last}[{i}:a]acrossfade=d={CF}:c1=qsin:c2=qsin[a{i}]")
    last = f"[a{i}]"
subprocess.run(["ffmpeg", "-y", "-v", "error", *ins, "-filter_complex", ";".join(chain), "-map", last,
                "-c:a", "aac", "-b:a", "256k", str(out / "audio.m4a")], check=True)
tracks, starts, t = [], [], 0.0
for i, s in enumerate(picks):
    starts.append(t)
    tracks.append({"clip": s["clip"], "title": s["title"], "dur": SEG})
    t += SEG - CF
total = t + CF
rv.build({**ep, "thumb_clip": None}, tracks, starts, total, out, clips, CF)
print("sample", out / "video.mp4", total)
