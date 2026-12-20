"""Critter Logic(폰 게임) 배경음악을 Lyria로 만들기. 결과: out_game/<name>.mp3 (+ 원본 wav)"""
import base64, json, os, subprocess, sys, urllib.request, urllib.error

KEY = os.environ["GEMINI_API_KEY"]
URL = "https://generativelanguage.googleapis.com/v1beta/interactions"
MODEL = sys.argv[1] if len(sys.argv) > 1 else "lyria-3.5"
SONGS = {
    "critter_bouncy": "A 90-second instrumental background loop for a cute, cozy mobile puzzle game with animal characters. "
        "Bright and bouncy: ukulele strums, marimba and glockenspiel melody, pizzicato strings, soft hand claps, light shaker, "
        "warm round bass. 118 BPM, happy, playful, upbeat but not stressful, keeps you focused while thinking. "
        "Catchy simple original melody. Same energy from start to end, no intro or outro, no fade, so it loops seamlessly. "
        "Clean high-fidelity mix. Instrumental only, no vocals.",
    "critter_sunny": "A 90-second instrumental background loop for a cheerful casual puzzle game with cute animals. "
        "Sunny feel-good pop: acoustic guitar, whistling-style flute lead, xylophone, light funky drums, warm bass. "
        "112 BPM, joyful, friendly, relaxing and upbeat. Original catchy melody. Steady energy, no intro or outro, no fade, "
        "so it loops seamlessly. Clean high-fidelity mix. Instrumental only, no vocals.",
}
os.makedirs("out_game", exist_ok=True)
log = {}
for name, prompt in SONGS.items():
    for rf in ({"type": "audio", "mime_type": "audio/wav"}, None):
        body = {"model": MODEL, "input": prompt}
        if rf: body["response_format"] = rf
        req = urllib.request.Request(URL, json.dumps(body).encode(),
                                     {"Content-Type": "application/json", "x-goog-api-key": KEY})
        try:
            r = json.load(urllib.request.urlopen(req, timeout=600))
        except urllib.error.HTTPError as e:
            msg = e.read().decode()[:600]; print(name, bool(rf), "HTTP", e.code, msg); log[f"{name}/{bool(rf)}"] = msg; continue
        got = None
        for st in r.get("steps", []):
            for c in (st.get("content") or []):
                if c.get("type") == "audio" and c.get("data"):
                    ext = "wav" if "wav" in c.get("mime_type", "") else "mp3"
                    got = f"out_game/{name}_raw.{ext}"; open(got, "wb").write(base64.b64decode(c["data"]))
        if got:
            # 게임용: 스테레오 128kbps mp3, 소리 크기 맞춤
            subprocess.run(["ffmpeg", "-loglevel", "error", "-y", "-i", got, "-af", "loudnorm=I=-18:TP=-1.5",
                            "-ar", "44100", "-b:a", "128k", f"out_game/{name}.mp3"], check=True)
            print("OK", name); log[name] = "ok"; break
        log[f"{name}/{bool(rf)}"] = json.dumps(r)[:500]
json.dump(log, open("out_game/log.json", "w"), indent=1)
