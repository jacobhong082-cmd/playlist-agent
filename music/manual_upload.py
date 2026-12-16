"""유튜브 API 심사 전: 승인하면 Jacob이 폰 유튜브 앱으로 직접 '공개' 업로드할 수 있게 재료를 텔레그램으로 보냄.
(API로 올린 영상은 심사 전엔 '비공개 잠금'이라 공개로 못 바꿈. 앱으로 직접 올린 영상은 제한 없음.)
사용: python music/manual_upload.py <영상 폴더> <다운로드 링크> [회차 ep01] [실행 번호]
마지막에 '올렸어 / 초안만 / 나중에' 버튼 카드를 보내서, 한 번 누르면 기록되고 알림이 멈춰요."""
import html, json, sys
sys.path.insert(0, "hub_main/hub")
import secretary as s

folder, link = sys.argv[1], sys.argv[2]
ep = sys.argv[3] if len(sys.argv) > 3 else "ep"
run = sys.argv[4] if len(sys.argv) > 4 else ""
meta = json.load(open(f"{folder}/meta.json"))
e = html.escape
tags = ", ".join(meta.get("tags") or [])

s.send_text("playlist", f"📲 <b>[{ep}] 폰으로 직접 공개 업로드하기</b> (API 심사 전이라 이렇게 해요)\n\n"
            f"1️⃣ 아래 링크를 눌러 영상을 받아요 (와이파이 추천, 큰 파일)\n{e(link)}\n"
            "   → 영상이 열리면 공유 버튼 → <b>비디오 저장</b> (사진 앱에 저장)\n"
            "   → 파일로 받아졌으면 '파일' 앱 → 다운로드 → 길게 눌러 공유 → <b>비디오 저장</b>\n"
            "2️⃣ 아래 썸네일 사진도 길게 눌러 <b>사진 저장</b>\n"
            "3️⃣ 유튜브 앱 → 아래 가운데 <b>＋</b> → <b>동영상</b> → 받은 영상 선택 → <b>다음</b>\n"
            "4️⃣ 제목·설명칸에 아래 글을 눌러 복사해서 붙여넣기\n"
            "5️⃣ 공개 범위 <b>공개</b> · 시청자층 <b>아동용 아님</b>\n"
            "6️⃣ <b>변경되거나 합성된 콘텐츠</b>(AI 표시) → <b>예</b> (음악을 AI로 만들었기 때문, 꼭 켜기)\n"
            "7️⃣ 업로드 후 유튜브 스튜디오 앱에서 이 영상 → 수정 → 썸네일 바꾸기, 태그 붙여넣기\n\n"
            "다 올리면 맨 아래 카드에서 <b>✅ 올렸어</b>만 눌러 주세요.", silent=False)
s.send_doc("playlist", f"{folder}/thumb.jpg", "🖼 썸네일 (길게 눌러 저장)")
s.send_text("playlist", f"📝 <b>제목</b> (눌러서 복사)\n<code>{e(meta['title'])}</code>")
desc = meta["description"]
for i in range(0, len(desc), 3500):  # 텔레그램 한 메시지 4096자 제한
    s.send_text("playlist", ("📝 <b>설명</b> (눌러서 복사)\n" if i == 0 else "📝 설명 이어서\n") + f"<code>{e(desc[i:i + 3500])}</code>")
if tags:
    s.send_text("playlist", f"🏷 <b>태그</b> (스튜디오 앱 → 태그칸)\n<code>{e(tags)}</code>")
# 확인 카드: 썸네일이 시안으로 붙음. 같은 회차를 다시 보내도 pl-epXX-upl 하나로 묶임 (중복 방지)
s.ask("playlist", f"pl-{ep}-upl" + (f"-{run}" if run else ""), f"[{ep}] '{meta['title'][:55]}' 유튜브에 올리셨나요?",
      "공개로 올렸으면 ✅, 비공개·초안으로만 올려 뒀으면 📝 (이틀 뒤 다시 여쭤요), 아직이면 ⏰ (내일 다시 여쭤요)",
      buttons=s.UPLOAD_BUTTONS, confirm=True, snooze={"later": 24, "draft": 48})
print("manual upload kit sent")
