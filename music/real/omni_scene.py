"""AI 장면 만들기 (Gemini Omni Flash, 텍스트 → 영상). 결과: <out>/<id>.mp4
사용: python music/real/omni_scene.py scenes.json <out>
scenes.json = [{"id": "ai_whiskey", "prompt": "..."}]
'cinema' 화면(가운데 2.39:1 띠)에 주인공이 잘리지 않게 구도를 지시합니다 (Jacob 12/16: 위스키 잔·남산타워가 잘림)."""
import base64, json, os, sys, time, urllib.error, urllib.request

KEY = os.environ["LYRIA_API_KEY"]
BASE = "https://generativelanguage.googleapis.com/v1beta"
MODEL = os.environ.get("OMNI_MODEL", "gemini-omni-1.1-flash")
FRAME = ("Cinematic widescreen composition for a 2.39:1 crop: keep the main subject fully inside the middle band of "
         "the frame with generous space above and below, nothing important near the top or bottom edges. "
         "Locked-off tripod camera, very slow subtle motion only (gentle light flicker, steam, rain, snow or water "
         "shimmer) so the shot can loop seamlessly. Shallow depth of field, warm premium film look, 35mm. "
         "No people, no hands, no text, no logos. Ambient silence, no music, no dialogue.")


def call(body):
    req = urllib.request.Request(f"{BASE}/interactions", json.dumps(body).encode(),
                                 {"Content-Type": "application/json", "x-goog-api-key": KEY})
    return json.load(urllib.request.urlopen(req, timeout=900))


def download(uri, dst):
    fid = uri.rstrip("/").split("files/")[-1].split(":")[0]
    for _ in range(60):
        st = json.load(urllib.request.urlopen(urllib.request.Request(f"{BASE}/files/{fid}", headers={"x-goog-api-key": KEY})))
        if st.get("state") == "ACTIVE":
            break
        time.sleep(5)
    req = urllib.request.Request(f"{BASE}/files/{fid}:download?alt=media", headers={"x-goog-api-key": KEY})
    open(dst, "wb").write(urllib.request.urlopen(req, timeout=600).read())


def make(scene, out):
    body = {"model": MODEL, "input": f"{scene['prompt']} {FRAME}", "background": False, "store": True,  # uri로 받으려면 store=true 필요
            "stream": False, "response_format": {"type": "video", "aspect_ratio": "16:9", "resolution": "720p",  # 1080p도 720p를 늘린 것이라 720p로 받고 우리가 키움 (비용 절반)
                                                 "delivery": "uri"}}
    r = call(body)
    dst = os.path.join(out, scene["id"] + ".mp4")
    for st in r.get("steps", []):
        for c in st.get("content") or []:
            if c.get("type") == "video":
                if c.get("data"):
                    open(dst, "wb").write(base64.b64decode(c["data"]))
                    return dst
                if c.get("uri"):
                    download(c["uri"], dst)
                    return dst
    raise RuntimeError("no video: " + json.dumps(r)[:600])


if __name__ == "__main__":
    scenes = json.load(open(sys.argv[1]))
    out = sys.argv[2]
    os.makedirs(out, exist_ok=True)
    for sc in scenes:
        try:
            print("OK", make(sc, out), flush=True)
        except urllib.error.HTTPError as e:
            print("HTTP", e.code, sc["id"], e.read().decode()[:500], flush=True)
