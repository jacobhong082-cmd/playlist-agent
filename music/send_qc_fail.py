"""자동 검수에 불합격했을 때: 승인 버튼 없이 이유만 텔레그램으로 알립니다.
사용: python music/send_qc_fail.py <완성본 폴더> <실행 기록 주소>"""
import json
import sys

sys.path.insert(0, "hub_main/hub")
import secretary as s  # noqa: E402

meta = json.load(open(f"{sys.argv[1]}/meta.json"))
errors = (meta.get("qc") or {}).get("errors") or ["검수 결과가 없어요"]
s.notify("playlist", f"[{meta['id']}] 자동 검수 불합격 · 올리지 않았어요",
         meta["title"] + "\n\n" + "\n".join("• " + e for e in errors)
         + "\n\nClaude에게 '검수 불합격 고쳐 줘'라고 말씀해 주세요.",
         level="urgent", link=sys.argv[2] if len(sys.argv) > 2 else None)
