"""Google Lyria로 시험곡 만들기 (ACE-Step 음질 비교용). 결과: out_lyria/<name>_<model>.mp3|wav + log.json"""
import base64, json, os, sys, urllib.request, urllib.error

KEY = os.environ["GEMINI_API_KEY"]
URL = "https://generativelanguage.googleapis.com/v1beta/interactions"
SONGS = {
    "lyria_calm_xmas": "A 2-minute instrumental smooth jazz piece for a cozy Christmas evening in a cafe. "
        "Warm felt piano, soft upright bass, gentle brushed snare, mellow tenor saxophone. 72 BPM, relaxed, "
        "high-fidelity studio recording, warm and soft high end. Instrumental only, no vocals.",
    "lyria_upbeat_xmas": "A 2-minute instrumental upbeat Christmas jazz swing piece. Jazz piano trio with warm muted "
        "trumpet, walking upright bass, brushed drums. 118 BPM, joyful but smooth, high-fidelity studio recording. "
        "Instrumental only, no vocals.",
}
os.makedirs("out_lyria", exist_ok=True)
log = {}
for model in (sys.argv[1:] or ["lyria-3.5"]):
    for name, prompt in SONGS.items():
        for rf in ({"type": "audio", "mime_type": "audio/wav"}, None):
            body = {"model": model, "input": prompt}
            if rf: body["response_format"] = rf
            req = urllib.request.Request(URL, json.dumps(body).encode(),
                                         {"Content-Type": "application/json", "x-goog-api-key": KEY})
            try:
                r = json.load(urllib.request.urlopen(req, timeout=600))
            except urllib.error.HTTPError as e:
                msg = e.read().decode()[:600]; print(model, name, bool(rf), "HTTP", e.code, msg)
                log[f"{model}/{name}/{bool(rf)}"] = {"http": e.code, "msg": msg}; continue
            got = False
            for st in r.get("steps", []):
                for c in (st.get("content") or []):
                    if c.get("type") == "audio" and c.get("data"):
                        mime = c.get("mime_type", "")
                        fn = f"out_lyria/{name}_{model.replace('.', '')}.{'wav' if 'wav' in mime else 'mp3'}"
                        open(fn, "wb").write(base64.b64decode(c["data"])); got = True
                        print("OK", fn, mime, os.path.getsize(fn)); log[f"{model}/{name}"] = {"file": fn, "mime": mime}
            if got: break
            print("no audio", json.dumps(r)[:800]); log[f"{model}/{name}/{bool(rf)}"] = {"noaudio": json.dumps(r)[:800]}
json.dump(log, open("out_lyria/log.json", "w"), indent=1)
