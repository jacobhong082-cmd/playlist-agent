"""승인 버튼을 누르면 실행: 만들어 둔 회차 영상을 유튜브에 올리고 텔레그램으로 알려 줍니다.
사용: python music/upload_episode.py <영상 폴더> <choice>
비밀값 GOOGLE_CLIENT_ID / GOOGLE_CLIENT_SECRET / GOOGLE_REFRESH_TOKEN 이 없으면 '연결 필요'라고 알려 줍니다."""
import json, os, sys
sys.path.insert(0, "hub_main/hub")
import secretary as s  # noqa: E402

folder, choice = sys.argv[1], sys.argv[2]
if choice == "drop":
    s.notify("playlist", "이번 영상은 버렸어요", "다음 회차를 기다려 주세요.")
    sys.exit(0)
if choice == "redo":
    s.notify("playlist", "다시 만들기 접수", "Claude가 곡과 장면을 바꿔 새로 만들어 보낼게요.")
    sys.exit(0)
if not all(os.environ.get(k, "").strip() for k in ("GOOGLE_CLIENT_ID", "GOOGLE_CLIENT_SECRET", "GOOGLE_REFRESH_TOKEN")):
    s.notify("playlist", "승인 접수 · 유튜브 연결이 아직 필요해요",
             "영상은 보관함에 잘 있어요. 유튜브 연결 설정을 마치면 바로 올릴게요.", level="urgent")
    sys.exit(0)
import youtube  # noqa: E402
meta = json.load(open(f"{folder}/meta.json"))
# 15분 넘는 영상은 채널 '중급 기능'(전화 인증)이 켜져야 올라감. 안 켜져 있으면 유튜브가 바로 삭제함.
import requests  # noqa: E402
_st = requests.get(youtube.YT + "/channels", params={"part": "status", "mine": "true"},
                   headers={"Authorization": f"Bearer {youtube.token()}"}, timeout=30).json()["items"][0]["status"]
if _st.get("longUploadsStatus") != "allowed":
    s.notify("playlist", "올리기 보류 · 채널 전화 인증이 필요해요",
             "15분 넘는 영상은 유튜브 '중급 기능'을 켜야 올라가요.\nStudio → 설정 → 채널 → 기능 사용 자격 → 2. 중급 기능 → 전화 인증\n인증 후 승인 버튼을 다시 누르면 올릴게요.", level="urgent")
    print("longUploadsStatus =", _st.get("longUploadsStatus"), "→ upload skipped")
    sys.exit(0)
# 같은 제목 영상이 이미 채널에 있으면 다시 올리지 않음 (승인 카드를 다시 눌러도 중복 업로드 방지)
_h = {"Authorization": f"Bearer {youtube.token()}"}
_up = requests.get(youtube.YT + "/channels", params={"part": "contentDetails", "mine": "true"}, headers=_h,
                   timeout=30).json()["items"][0]["contentDetails"]["relatedPlaylists"]["uploads"]
_items = requests.get(youtube.YT + "/playlistItems", params={"part": "snippet", "playlistId": _up, "maxResults": 50},
                      headers=_h, timeout=30).json().get("items", [])
_same = [i["snippet"]["resourceId"]["videoId"] for i in _items if i["snippet"]["title"].strip() == meta["title"].strip()]
if _same:
    s.notify("playlist", "이미 올라간 영상이에요 · 다시 올리지 않았어요", f"https://youtu.be/{_same[0]}\n같은 제목 영상이 채널에 이미 있어서 중복 업로드를 막았어요.")
    print("already uploaded", _same, "→ skip")
    sys.exit(0)
if "qc" in meta and not meta["qc"].get("pass"):  # 자동 검수에 불합격한 영상은 올리지 않음
    s.notify("playlist", "올리기 보류 · 자동 검수 불합격", "\n".join(meta["qc"].get("errors", [])), level="urgent")
    sys.exit(0)
assert meta.get("ai") is True and meta.get("made_for_kids") is False, "AI 표시/아동용 설정 확인 실패"
vid = youtube.upload(f"{folder}/video.mp4", title=meta["title"], description=meta["description"],
                     tags=meta.get("tags") or ["late night jazz", "jazz playlist", "whiskey jazz", "city night", "Seoul night",
                           "relaxing jazz", "work music"],
                     thumbnail=f"{folder}/thumb.jpg", category="10", language="en",
                     privacy=None if os.environ.get("PUBLISH_AT") else (os.environ.get("YT_PRIVACY") or None),
                     publish_at=os.environ.get("PUBLISH_AT") or None)  # 예약 공개: 비공개로 올린 뒤 그 시각에 자동 공개
print("uploaded", vid)
extra = ""
if getattr(youtube.upload, "thumbnail_error", None):
    extra = "\n⚠️ 썸네일은 못 넣었어요: 채널 전화 인증(youtube.com/verify)을 한 번 해 주시면 다음부터 자동으로 들어가요."
s.notify("playlist", "유튜브에 올렸어요 🎉", f"https://youtu.be/{vid}\n고정 댓글(곡 목록)과 하트는 유튜브 앱에서 직접 눌러 주세요." + extra)
print("uploaded", vid)
