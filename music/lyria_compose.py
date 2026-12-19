"""회차의 곡들을 Google Lyria 3.5로 작곡 (Jacob 12/16: ACE-Step 음질 문제로 교체).

사용: python music/lyria_compose.py <episode.json> <out_dir> [이미 있는 곡 폴더]
- 각 곡: <out_dir>/<slug>.mp3 (wav로 받아서 320k mp3로 변환)
- reuse 곡(예전 ACE-Step 곡)도 새로 작곡: round2.json의 설명을 씀
- 곡 하나 약 $0.08. 실패한 곡은 6번까지 다시 시도 (사용량 제한이면 더 오래 기다림).
"""
import base64, json, os, subprocess, sys, time, urllib.error, urllib.request
from concurrent.futures import ThreadPoolExecutor

KEY = os.environ["LYRIA_API_KEY"]
URL = "https://generativelanguage.googleapis.com/v1beta/interactions"
MODEL = os.environ.get("LYRIA_MODEL", "lyria-3.5")
DROP = ("instrumental", "no vocals", "steady volume", "no sudden drops", "warm mellow mix", "soft high end",
        "no bells", "no chimes", "no cymbal crashes", "no glockenspiel")


XMAS_STYLE = ("Classic Christmas jazz in the style of 1960s holiday jazz records, festive holiday chord voicings, "
              "soft clean sleigh bells and a gentle celesta sparkle, cozy and heartwarming. "
              "Original melody, not an existing carol.")  # Jacob 12/16: '크리스마스 느낌으로'


def prompt_for(song: dict, genre: str = "") -> str:
    parts = [p.strip() for p in song.get("caption", "").split(",")]
    desc = ", ".join(p for p in parts if p and p not in DROP)
    extra = []
    if song.get("bpm"):
        extra.append(f"{song['bpm']} BPM")
    if song.get("keyscale"):
        extra.append(f"in {song['keyscale']}")
    style = XMAS_STYLE if genre == "xmas" else ""  # 유료 Lyria는 벨·비브라폰도 깨끗해서 다시 허용 (Jacob 12/19)
    return (f"A 3-minute instrumental piece titled \"{song['title']}\": {desc}. "
            f"{' '.join(extra)}. {style} Warm, smooth, high-fidelity studio recording with a soft, mellow high end "
            "and steady volume, no sudden drops. Instrumental only, no vocals.")


def compose(song: dict, out_dir: str, genre: str = "") -> str:
    dst = os.path.join(out_dir, song["slug"] + ".mp3")
    recitation = False
    body = {"model": MODEL, "input": prompt_for(song, genre), "response_format": {"type": "audio", "mime_type": "audio/wav"}}
    for attempt in range(1, 7):
        if attempt > 1 and recitation:  # 저작권 비슷하다고 막히면: 제목 빼고 '완전히 새 곡'으로 다시 (12/16 ep01_09)
            body["input"] = ("A completely original composition with a fresh, unfamiliar melody. "
                             + prompt_for({**song, "title": ""}, genre).replace(' titled ""', ""))
        try:
            req = urllib.request.Request(URL, json.dumps(body).encode(),
                                         {"Content-Type": "application/json", "x-goog-api-key": KEY})
            r = json.load(urllib.request.urlopen(req, timeout=900))
            data = next(c["data"] for st in r.get("steps", []) for c in (st.get("content") or [])
                        if c.get("type") == "audio" and c.get("data"))
            wav = dst[:-4] + ".wav"
            open(wav, "wb").write(base64.b64decode(data))
            subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", wav, "-c:a", "libmp3lame", "-b:a", "320k",
                            "-ar", "48000", dst], check=True)
            os.remove(wav)
            return f"OK {song['slug']}"
        except urllib.error.HTTPError as e:
            msg = e.read().decode()[:300]
            print(f"  {song['slug']} 시도 {attempt}: HTTP {e.code} {msg}", flush=True)
            if e.code == 400 and "recitation" in msg:
                recitation = True
                continue
            if e.code in (400, 401, 403):
                break
            if e.code == 429:
                time.sleep(60 * attempt)
        except Exception as e:  # noqa: BLE001
            print(f"  {song['slug']} 시도 {attempt}: {e}", flush=True)
        time.sleep(20 * attempt)
    return f"FAIL {song['slug']}"


def main():
    ep = json.load(open(sys.argv[1]))
    out_dir = sys.argv[2]
    have = sys.argv[3] if len(sys.argv) > 3 else ""
    os.makedirs(out_dir, exist_ok=True)
    extra = {s["slug"]: s for s in json.load(open("music/round2.json"))} if os.path.exists("music/round2.json") else {}
    todo = []
    for s in ep["songs"]:
        if have and os.path.exists(os.path.join(have, s["slug"] + ".mp3")):
            continue
        if "caption" not in s and s["slug"] in extra:
            s = {**extra[s["slug"]], **{k: v for k, v in s.items() if k != "reuse"}}
        todo.append(s)
    print(f"{len(todo)}곡 작곡 (약 ${len(todo) * 0.08:.2f})", flush=True)
    with ThreadPoolExecutor(4) as ex:
        res = list(ex.map(lambda s: compose(s, out_dir, ep.get("genre", "")), todo))
    for r in res:
        print(r)
    fails = [r for r in res if r.startswith("FAIL")]
    if fails:
        sys.exit(f"{len(fails)}곡 실패")


if __name__ == "__main__":
    main()
