"""Draw game art with the free Cloudflare Workers AI worker (same worker as YESSA). Output -> out/game-art/*.png"""
import base64, json, os, time, urllib.request, urllib.error, pathlib
cfg = json.load(open("game-art/prompts.json"))
out = pathlib.Path("out/game-art"); out.mkdir(parents=True, exist_ok=True)
url, key = os.environ["IMG_URL"].rstrip("/"), os.environ["IMG_KEY"]
for i, it in enumerate(cfg["items"]):
    body = json.dumps({"prompt": it["prompt"], "seed": 1000 + i, "model": it.get("model", cfg["model"]),
                       "width": cfg["width"], "height": cfg["height"]}).encode()
    for t in range(3):
        try:
            req = urllib.request.Request(url, body, {"Content-Type": "application/json", "x-key": key, "User-Agent": "game-art"})
            with urllib.request.urlopen(req, timeout=120) as r:
                j = json.loads(r.read())
            if j.get("image"):
                (out / f"{it['name']}.png").write_bytes(base64.b64decode(j["image"])); print("ok", it["name"]); break
            print("no image", str(j)[:200])
        except urllib.error.HTTPError as e:
            print("http", e.code, e.read().decode(errors="ignore")[:200])
        except Exception as e:
            print("err", e)
        time.sleep(5 * (t + 1))
