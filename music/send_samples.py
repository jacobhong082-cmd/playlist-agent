"""시험 곡을 텔레그램 오디오로 보내고, 느낌을 고르는 버튼을 붙임. (곡 = 시안, 승인 요청에 함께 묶임)
python music/send_samples.py [1|2]   1 = 첫 시험곡 2개, 2 = 2차 연주곡 3개"""
import sys
sys.path.insert(0, "hub_main/hub")
import secretary as s

ROUNDS = {
    "1": dict(key="pl-sample-feel-1", title="시험곡 2개 어땠어요?", body="들어보시고 눌러 주세요. 다음 곡들 만들 때 반영해요.",
              buttons=[("👍 좋아", "good"), ("🌙 더 잔잔하게", "calmer"), ("🎹 보컬 빼고", "novocal")],
              songs=[("samples/01_rain_on_the_window.mp3", "Rain on the Window", "감성 보컬 · 비 오는 창가 · 84 BPM"),
                     ("samples/02_last_bus_home.mp3", "Last Bus Home", "로파이 재즈 연주곡 · 막차 버스 · 78 BPM")]),
    "2": dict(key="pl-sample-feel-2", title="이번 연주곡들은 어땠어요?", body="한강 야경 · 노란 조명 · 위스키 느낌으로 만들었어요.",
              buttons=[("👍 좋아", "good"), ("🌙 더 잔잔하게", "calmer"), ("🎷 재즈 더 진하게", "jazzier")],
              songs=[("samples/r2_01_han_river_lights.mp3", "Han River Lights", "연주곡 · 한강 야경"),
                     ("samples/r2_02_amber_glass.mp3", "Amber Glass", "연주곡 · 노란 조명 · 위스키"),
                     ("samples/r2_03_after_midnight_bridge.mp3", "After Midnight Bridge", "연주곡 · 자정 넘은 다리")]),
}
r = ROUNDS[(sys.argv[1] if len(sys.argv) > 1 else "1").strip() or "1"]
if s.decision(r["key"]):  # 이미 답한 시험곡은 다시 보내지 않음
    print("already answered", r["key"], s.decision(r["key"]), "→ skip"); sys.exit(0)
for i, (path, title, desc) in enumerate(r["songs"], 1):
    res = s.send("playlist", "sendAudio", {"title": title, "performer": "AI 시험곡",
                                           "caption": f"🎵 시안 {i} · {desc}", "disable_notification": "true"},
                 file=("audio", path), timeout=120)
    assert res.get("ok"), res
    print("sent audio", i, "message_id", res["result"]["message_id"])
key = s.ask("playlist", r["key"], r["title"], r["body"], buttons=r["buttons"])
print("asked key", key)
