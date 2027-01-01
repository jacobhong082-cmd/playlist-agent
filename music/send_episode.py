"""완성된 회차를 텔레그램으로 미리보기 + 승인 버튼."""
import time
import json, sys
sys.path.insert(0, "hub_main/hub")
import secretary as s

out = sys.argv[1]
meta = json.load(open(f"{out}/meta.json"))
rel = sys.argv[2] if len(sys.argv) > 2 else ""
run_id = sys.argv[3] if len(sys.argv) > 3 else ""
_, chat = s._auth()
mins = meta["duration"] // 60
r = s.send("playlist", "sendVideo", {"caption": f"🎬 [{meta['id']}] 미리보기 (곡이 바뀌는 장면 위주) · 전체 {mins}분 · {len(meta['tracks'])}곡",
                       "supports_streaming": "true", "disable_notification": "true"},
         file=("video", f"{out}/preview.mp4"), timeout=180)
assert r.get("ok"), r
print("sent preview message_id", r["result"]["message_id"])
import os
if os.path.exists(f"{out}/scenes.jpg"):  # 곡별 장면 한 장 (번호 = 곡 순서)
    s.send("playlist", "sendPhoto", {"caption": f"🖼 [{meta['id']}] 곡별 장면 (번호 = 곡 순서)", "disable_notification": "true"},
           file=("photo", f"{out}/scenes.jpg"), timeout=120)
tracks = "\n".join(f"{t['start'] // 60}:{t['start'] % 60:02d} {t['title']}" for t in meta["tracks"])
body = f"🖼 이 사진 = 유튜브 썸네일 · 위 영상 = 미리보기\n{meta['title']}\n\n{tracks}"
if meta.get("check_note"):
    body = meta["check_note"] + "\n\n" + body
# Gemini(Lyria) 잔액 추정 (Jacob 1/2: 쓰고 남은 금액 알려주기)
try:
    import subprocess
    subprocess.run(["git", "fetch", "-q", "origin", "lyria-ledger"], check=True)
    L = json.loads(subprocess.run(["git", "show", "origin/lyria-ledger:ledger.json"], capture_output=True, text=True, check=True).stdout)
    mine = [e for e in L["entries"] if e.get("what", "").startswith(meta["id"] + " ")]
    made = sum(e.get("songs", 0) for e in mine)
    cost = sum(e["krw"] for e in mine)
    line = f"💳 이번 작곡 {made}곡 약 {cost:,}원 · Gemini 남은 잔액 추정 약 {L['balance_krw']:,}원"
    if L["balance_krw"] < 64 * L["krw_per_song"]:
        line += f"\n⚠️ 3시간 편(약 {64 * L['krw_per_song']:,}원)에는 모자라요. 충전이 필요해요"
    body += "\n\n" + line
except Exception as e:
    print("ledger skip", e)
if meta.get("missing"):
    body += f"\n\n⚠️ 빠진 곡: {', '.join(meta['missing'])}"
if rel:
    body += f"\n\n전체 영상: {rel}"
checks = [(meta.get("ai") is True, "AI 표시"), (meta.get("made_for_kids") is False, "아동용 아님"),
          (len(meta["tracks"]) >= 3, "챕터"), (mins >= 55, "1시간 분량")]
key = f"pl-{meta['id']}" + (f"-{run_id[-6:]}" if run_id else "")
if s.decision(key):  # 같은 회차를 다시 보낼 때: 이전 카드의 응답에 막히지 않도록 새 이름
    key += time.strftime("-%H%M")
# 몇 번째 회차·몇 번째 카드인지 맨 위에 (Jacob 12/9: "몇 번째인지 안 보여서 헷갈려")
try:
    log = s.state_get("asked_log", {})[0] or {}
except Exception:  # noqa: BLE001
    log = {}
prev = sum(1 for k0 in log if k0.startswith(f"pl-{meta['id']}-") and "-upl" not in k0)
ep_no = int(meta["id"][2:]) if meta["id"][2:].isdigit() else meta["id"]
nth = "처음 보내는 카드" if not prev else f"⚠️ 같은 회차 {prev + 1}번째 카드 (영상을 새로 만든 것)"
label = f"{ep_no}번째 영상 ({meta['id']}) · {mins}분 · {nth}"
# 예전 회차와 다른 점 (Jacob 12/10: 비슷해 보여서 승인하기 힘듦 → 새로운 정도를 숫자로)
try:
    from pathlib import Path
    me = json.load(open(f"music/episodes/{meta['id']}.json"))
    olds = [json.load(open(p)) for p in Path("music/episodes").glob("ep*.json") if p.stem != meta["id"]
            and p.stem[2:].isdigit() and meta["id"][2:].isdigit() and int(p.stem[2:]) < int(meta["id"][2:])]
    oc = {x.get("clip") for e in olds for x in e["songs"]}
    on = {x["title"] for e in olds for x in e["songs"]}
    n = len(me["songs"])
    nc = len({x.get("clip") for x in me["songs"] if x.get("clip") and x.get("clip") not in oc})
    nn = sum(1 for x in me["songs"] if x["title"] not in on)
    label += f"\n🆕 예전 회차에 없던 장면 {nc}개 · 새 곡 이름 {nn}/{n}"
except Exception as ex:  # noqa: BLE001
    print("(새로운 정도 계산 실패:", ex, ")")
body = label + "\n" + body
k = s.ask("playlist", key, f"[{meta['id']}] 새 플레이리스트 영상 어때요?", body[:900],
          photo=f"{out}/thumb.jpg", checks=checks,
          on_choice={"workflow": "upload.yml", "inputs": {"run_id": run_id, "episode": meta["id"]}} if run_id else None)
print("asked key", k)
