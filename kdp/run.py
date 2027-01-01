"""KDP 출간 에이전트 — 매주 책 1권을 만들어 비서실 텔레그램 봇으로 결재받고, 올릴 파일과 문구를 보냅니다.

흐름 (Jacob은 버튼만 누름):
  1) weekly   일요일 아침: 지난 책을 아직 안 올렸으면 다시 물어보고, 아니면 계획표(plan.json)의 다음 책을 만듦
              → 미리보기 사진 + [✅ 올리기] [🔁 다시 만들기] [❌ 버리기]
  2) choice   버튼 결과 처리
              approve → 속지 PDF·표지 PDF·등록 문구를 텔레그램으로 보내고 [✅ KDP에 올렸음] [⏰ 나중에] 질문
              redo    → 무늬·격자를 새로 섞어 다시 만들고 다시 물어봄
              drop    → 이 책은 건너뜀
              posted  → 출간 기록 (주간 성적표의 로열티 계산에 쓰임)
쓰는 법:
  python kdp/run.py weekly
  python kdp/run.py choice --book taste-of-korea-1 --redo 0 --choice approve
  python kdp/run.py build --book taste-of-korea-1 --out /tmp/x      (텔레그램 없이 파일만)
"""
from __future__ import annotations

import argparse
import hashlib
import json
import re
import sys
import time
from pathlib import Path

HERE = Path(__file__).parent
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(HERE.parent / "hub"))

import books                       # noqa: E402
import secretary as s              # noqa: E402

AGENT = "kdp"
WORKFLOW = "kdp-book.yml"
OUT = Path("/tmp/kdp-out")
STATE = "kdp_books"


def spec_of(book_id: str) -> dict:
    return json.loads((HERE / "wordbanks" / f"{book_id}.json").read_text())


def plan() -> list[str]:
    return json.loads((HERE / "plan.json").read_text())["order"]


def held() -> dict:
    """보류한 책: 매주 다시 묻지도, 새로 만들지도 않음"""
    p = json.loads((HERE / "plan.json").read_text())
    return {**p.get("hold", {}), **p.get("in_chat", {})}   # 채팅으로 이미 전달한 책도 텔레그램으로 다시 묻지 않음


def load_state():
    data, sha = s.state_get(STATE, {})
    return data or {}, sha


def save_state(data, sha, msg):
    s.state_put(STATE, data, sha, msg)


def mark(book_id: str, **fields):
    data, sha = load_state()
    rec = data.get(book_id, {})
    rec.update(fields)
    data[book_id] = rec
    save_state(data, sha, f"KDP 기록: {book_id} {', '.join(fields)}")


def build(book_id: str, redo: int, out: Path | None = None) -> tuple[dict, Path]:
    spec = spec_of(book_id)
    seed = int(hashlib.sha1(spec["id"].encode()).hexdigest()[:6], 16) + redo * 7919   # 같은 책·같은 판이면 늘 같은 결과
    out = out or OUT / f"{book_id}-r{redo}"
    info = books.make_book(spec, out, seed=seed)
    return info, out


def contents_text(spec: dict, info: dict, lst: dict) -> str:
    """이 책에 무엇이 들어가는지 한눈에 (Jacob 이 내용이 적절한지 판단할 수 있게)."""
    lines = [f"📖 {lst['title']}", lst.get("subtitle", ""), f"시리즈: {lst.get('series', '')} #{lst.get('series_no', 1)}", ""]
    if spec.get("themes"):
        lines.append(f"🔤 단어찾기 {len(spec['themes'])}개 주제 (주제 · 들어가는 단어)")
        for n, t in enumerate(spec["themes"], 1):
            words = ", ".join(f"{en.title()}({ko})" for en, ko in t["words"])
            lines.append(f"{n}. {t['title']} {t.get('ko', '')}: {words}")
        lines.append("")
    if spec.get("coloring"):
        lines.append(f"🎨 색칠 {len(spec['coloring'])}장")
        lines.append(", ".join((c.get("ko") or c.get("kind", "")) + (f"({c['en']})" if c.get("en") else "") for c in spec["coloring"]))
        lines.append("")
    if spec.get("designs"):
        d = spec["designs"]
        lines.append(f"🎨 색칠 무늬 {len(d) if isinstance(d, list) else d}장 (한 면 인쇄)")
        lines.append("")
    lines.append("📝 아마존 설명")
    lines.append(re.sub(r"<[^>]+>", " ", lst["description"]).replace("  ", " ").strip())
    lines.append("")
    lines.append("🔎 키워드: " + " · ".join(lst["keywords"]))
    return "\n".join(lines)


def show_contents(book_id: str, spec: dict, info: dict, lst: dict, out: Path):
    """승인 버튼 전에 '시안 자체'를 보냄: 표지+속지 사진 앨범, 책 내용 목록 (PDF 2개는 ask(files=)가 보냄).
    모두 승인 요청에 묶여서, 다시 알림이 올 때도 같이 와요."""
    _, chat = s._auth()
    pics = sorted((out / "pages").glob("*.jpg"))
    if not chat:
        print("(텔레그램 설정 없음) 사진", len(pics), "장")
        print(contents_text(spec, info, lst))
        return
    if pics:
        media, files = [], {}
        for i, p in enumerate(pics[:10]):
            name = f"f{i}"
            files[name] = p
            cap = "표지 (앞·책등·뒤)" if p.name.startswith("00") else f"{int(p.stem[1:])}쪽"
            media.append({"type": "photo", "media": f"attach://{name}", "caption": cap})
        try:
            r = s._send_routed(AGENT, "sendMediaGroup", {"media": json.dumps(media), "disable_notification": "true"},
                               file=files, timeout=300)
            for m in r.get("result", []):
                s._MEDIA.append({"chat": m.get("chat", {}).get("id"), "mid": m.get("message_id")})
        except Exception as e:  # 앨범이 안 되면 한 장씩
            print("(앨범 전송 실패, 한 장씩:", e, ")")
            for p in pics[:6]:
                s.send(AGENT, "sendPhoto", {"caption": p.stem, "disable_notification": "true"}, file=("photo", str(p)))
    text = contents_text(spec, info, lst)
    for i in range(0, len(text), 3800):
        r = s.send(AGENT, "sendMessage", {"text": text[i:i + 3800], "disable_notification": "true"})
        res = r.get("result", {})
        s._MEDIA.append({"chat": res.get("chat", {}).get("id"), "mid": res.get("message_id")})


def ask_approval(book_id: str, redo: int):
    info, out = build(book_id, redo)
    spec = spec_of(book_id)
    lst = json.loads((out / "listing.json").read_text())
    kind = "퍼즐북" if info["kind"] == "wordsearch" else "컬러링북"
    extra = f"퍼즐 {info.get('puzzles')}개 · 단어 {info.get('words')}개" if info["kind"] == "wordsearch" \
        else f"무늬 {info.get('designs')}개 (한 면 인쇄)"
    body = (f"{spec['title']}\n{kind} · {info['pages']}쪽 · {extra}\n"
            f"정가 ${lst['price_usd']} → 1권당 약 ${lst['royalty_estimate_usd']} (추정)")
    if redo:
        body += f"\n🔁 {redo}번째 다시 만든 판"
    show_contents(book_id, spec, info, lst, out)
    key = s.ask(AGENT, f"kdp-{book_id}-r{redo}", "이번 주 책, 올릴까요?", body,
                files=[(str(out / "interior.pdf"), f"📖 속지 전체 ({info['pages']}쪽) · 눌러서 넘겨 보세요"),
                       (str(out / "cover.pdf"), "📕 표지 (뒤 · 책등 · 앞)")],
                photo=str(out / "preview.png"), checks=[tuple(c) for c in info["checks"]],
                on_choice={"workflow": WORKFLOW, "inputs": {"book": book_id, "redo": str(redo)}})
    mark(book_id, status="asked", redo=redo, asked=time.strftime("%Y-%m-%d"), fingerprint=info["fingerprint"])
    print("승인 요청 보냄:", key)


def send_doc(path: Path, caption: str):
    s.send_doc(AGENT, str(path), caption)


def _c(v) -> str:
    """톡 누르면 복사되는 글씨 (텔레그램 회색 코드 글씨)."""
    return f"<code>{s.esc(v)}</code>"


def deliver(book_id: str, redo: int):
    info, out = build(book_id, redo)
    lst = json.loads((out / "listing.json").read_text())
    s.notify(AGENT, f"📦 '{lst['title']}' 올릴 준비 끝",
             "아래 파일 2개를 길게 눌러 '파일에 저장' 해 두고, 문구는 회색 글씨를 톡 눌러 복사 → KDP 칸에 붙여넣기 하세요.\n"
             "안내서: KDP 화면 순서 = Details → Content → Pricing", level="normal")
    send_doc(out / "interior.pdf", f"① 속지 (Manuscript) · {info['pages']}쪽")
    send_doc(out / "cover.pdf", f"② 표지 (Cover) · 책등 {info['cover']['spine_in']}인치")
    # 칸마다 말풍선 하나씩 보내면 너무 많아서: 한 메시지에 모으고, 회색 글씨를 톡 누르면 복사되게
    tag = s._tag(AGENT)
    sheet = [f"{tag} · <b>KDP 입력 문구</b> (회색 글씨를 톡 → 복사)",
             "", "<b>① Details</b>",
             f"제목 Title: {_c(lst['title'])}",
             f"부제 Subtitle: {_c(lst['subtitle'])}",
             f"시리즈 Series: {_c(lst['series'])} · 번호 {_c(lst.get('series_no', 1))}",
             f"저자 Author: {_c(lst['author'])}",
             "설명 Description: 바로 다음 메시지",
             "키워드 7칸 (한 칸에 하나씩):"]
    sheet += [f"{i}. {_c(k)}" for i, k in enumerate(lst["keywords"], 1)]
    sheet += ["카테고리 3개 (검색해서 고르기):"] + [f"· {s.esc(c)}" for c in lst["categories"]]
    sheet += [f"Low-content: {s.esc(lst['low_content'])} · 성인 내용: {s.esc(lst['adult_content'])}",
              "", "<b>② Content</b>",
              f"인쇄 옵션: {s.esc(lst['trim'])}",
              "AI 질문 답:", s.esc(lst["ai_answer"]),
              "", "<b>③ Pricing</b>",
              f"가격 Amazon.com: {_c(lst['price_usd'])}",
              f"Expanded Distribution: {s.esc(lst['expanded_distribution'])}"]
    s.send_text(AGENT, "\n".join(sheet))
    desc = f"{tag} · <b>설명 Description</b> (상자를 톡 → 전체 복사)\n<pre>{s.esc(lst['description'])}</pre>"
    if len(desc) > 4000:  # 너무 길면 그냥 글로 (길게 눌러 복사)
        s.send_text(AGENT, lst["description"], html=False)
    else:
        s.send_text(AGENT, desc)
    s.ask(AGENT, f"kdp-{book_id}-posted", f"'{lst['title']}' KDP에 올리셨나요?",
          "'Publish' 까지 눌렀으면 ✅, 'Save as Draft' 로 저장만 했으면 📝 를 눌러 주세요. 심사는 보통 72시간이에요.",
          buttons=KDP_BUTTONS, confirm=True,
          on_choice={"workflow": WORKFLOW, "inputs": {"book": book_id, "redo": str(redo)}})
    mark(book_id, status="delivered", redo=redo, delivered=time.strftime("%Y-%m-%d"),
         pages=info["pages"], price=lst["price_usd"], royalty=lst["royalty_estimate_usd"])


# Publish 까지 = posted · 초안 저장만 = draft (알림 멈춤, 파일 고칠 때까지) · 나중에 = 다음 일요일 다시
KDP_BUTTONS = [("✅ Publish 눌렀어", "posted"), ("📝 초안만 저장", "draft"), ("⏰ 나중에", "later")]
WAITING = ("delivered", "delivered_waiting")       # 일요일마다 '아직 안 올리셨나요?' 다시 물음
PARKED = ("posted", "dropped", "draft_saved") + WAITING  # 새로 만들지 않음


def handle_choice(book_id: str, redo: int, choice: str):
    if choice == "approve":
        deliver(book_id, redo)
    elif choice == "resend":   # 같은 판을 시안과 함께 다시 물어봄 (승인 카드 형식이 바뀌었을 때 등)
        ask_approval(book_id, redo)
    elif choice == "redo":
        ask_approval(book_id, redo + 1)
    elif choice == "drop":
        mark(book_id, status="dropped")
        s.notify(AGENT, "❌ 이 책은 건너뛸게요", book_id, kind="result")
    elif choice == "posted":
        mark(book_id, status="posted", posted=time.strftime("%Y-%m-%d"))
        s.notify(AGENT, "✅ 출간 기록했어요", "아마존에 보이기까지 보통 72시간이에요. 3일 뒤 일요일 점검 때 확인 알림을 드릴게요.", kind="result")
    elif choice == "draft":
        mark(book_id, status="draft_saved", draft_saved=time.strftime("%Y-%m-%d"))
        s.notify(AGENT, "📝 초안 저장으로 기록했어요", "이 책 '아직 안 올리셨나요?' 알림은 멈출게요. "
                 "파일을 고쳐서 다시 보내 드릴 때 그때 Publish 하시면 돼요.", kind="result")
    elif choice == "later":
        mark(book_id, status="delivered_waiting")
        s.notify(AGENT, "⏰ 알겠어요", "다음 일요일에 다시 여쭤볼게요. 파일과 문구는 위 메시지에 그대로 있어요.", kind="result")


def weekly():
    data, _ = load_state()
    today = time.strftime("%Y-%m-%d")
    # 올렸다고 한 지 3일 넘은 책 → 아마존에서 보이는지 확인 부탁 (한 번만)
    for bid, rec in data.items():
        if rec.get("status") == "posted" and not rec.get("live_checked") and rec.get("posted", today) < today:
            s.notify(AGENT, "🔎 아마존 확인 부탁", f"'{spec_of(bid)['title']}' 이 KDP Bookshelf 에서 'LIVE' 인지 봐 주세요. "
                     "'In review' 면 조금 더 기다리고, 'Action required' 면 메일 내용을 Claude에게 보내 주세요.", kind="result")
            mark(bid, live_checked=today)
    # 받아 두고 아직 안 올린 책이 있으면 새 책 대신 그 책을 다시 물어봄
    for bid, rec in data.items():
        if rec.get("status") in WAITING and bid not in held() and s.alert_on("remind_pending"):
            s.close_pending(prefix=f"kdp-{bid}-posted")  # 지난주 같은 질문 카드는 정리 (같은 책 카드가 쌓이지 않게)
            s.ask(AGENT, f"kdp-{bid}-posted-{today}", f"'{spec_of(bid)['title']}' 아직 안 올리셨나요?",
                  "지난번 보낸 파일·문구로 올리면 돼요. Publish 까지 눌렀으면 ✅, 초안 저장만 했으면 📝",
                  buttons=KDP_BUTTONS, confirm=True,
                  attach_from=f"kdp-{bid}-r{rec.get('redo', 0)}",
                  on_choice={"workflow": WORKFLOW, "inputs": {"book": bid, "redo": str(rec.get("redo", 0))}})
            return
    todo = [b for b in plan() if data.get(b, {}).get("status") not in PARKED and b not in held()]
    asked = [b for b in todo if data.get(b, {}).get("status") == "asked"]
    if asked:
        print("결재 대기 중인 책이 있어 새로 만들지 않음:", asked[0])
        return
    if not todo and json.loads((HERE / "plan.json").read_text()).get("upcoming"):
        print("이번 주 공장에서 만들 책 없음 (다음 책은 Claude 스레드에서 준비 중)")
        return
    if not todo:
        s.notify(AGENT, "📚 다음 책 재료가 떨어졌어요", "계획표의 책을 모두 만들었어요. Claude에게 '다음 KDP 책 만들어 줘'라고 해 주세요.",
                 level="urgent")
        return
    ask_approval(todo[0], 0)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("step", choices=["weekly", "choice", "build"])
    ap.add_argument("--book")
    ap.add_argument("--redo", type=int, default=0)
    ap.add_argument("--choice")
    ap.add_argument("--out")
    a = ap.parse_args()
    try:
        if a.step == "weekly":
            weekly()
        elif a.step == "choice":
            handle_choice(a.book, a.redo, a.choice)
        else:
            info, out = build(a.book, a.redo, Path(a.out) if a.out else None)
            print(json.dumps(info, ensure_ascii=False), out)
    except Exception as e:  # 실패는 비서실로 (소리 나는 알림 + 다시 실행 버튼)
        s.fail(AGENT, f"KDP 책 ({a.step})", f"{type(e).__name__}: {e}", retry=("playlist-agent", WORKFLOW))
        raise


if __name__ == "__main__":
    main()
