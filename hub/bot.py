"""
비서실 봇 — 5분마다 깨어나 텔레그램에서 눌린 버튼과 보낸 글을 처리합니다.

할 일:
  · 승인 버튼 → 결과 기록(state/decisions.json), 메시지에 결과 표시, 연결된 워크플로 실행
  · 실패 알림의 '🔁 지금 다시' → 해당 워크플로 다시 실행
  · 아래 고정 버튼: 📋 현황 / ⏳ 승인 대기 / 📊 성적표
  · 📚 판매 입력 → 숫자 버튼으로 이번 주 KDP 판매 권수 기록 (일요일 저녁엔 자동으로 물어봄)
  · 24시간 동안 답이 없는 승인 요청은 한 번만 다시 알림
보안: TELEGRAM_CHAT_ID 의 주인(Jacob)이 누른 것만 처리합니다.

AI 를 전혀 쓰지 않습니다 (토큰·비용 0).
"""
from __future__ import annotations

import json
import os
import re
import sys
import time
from datetime import datetime, timedelta, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
import secretary as s  # noqa: E402

KST = timezone(timedelta(hours=9))
DAYS = "월화수목금토일"
MENU = {"keyboard": [[{"text": "📋 현황"}, {"text": "⏳ 승인 대기"}],
                     [{"text": "📊 성적표"}, {"text": "📚 판매 입력"}]],
        "resize_keyboard": True, "is_persistent": True}
OWNER_REPO = s.HUB_REPO.split("/")[0]


def kst(ts) -> str:
    d = (datetime.fromtimestamp(ts, KST) if isinstance(ts, (int, float))
         else datetime.fromisoformat(ts.replace("Z", "+00:00")).astimezone(KST))
    return f"{d:%m/%d}({DAYS[d.weekday()]}) {d:%H:%M}"


def agents_config() -> list[dict]:
    return json.loads((Path(__file__).parent / "agents.json").read_text())["agents"]


def repo_token(repo: str) -> str:
    """같은 저장소는 기본 GITHUB_TOKEN, 다른 저장소(stock-agent)는 STOCK_ACTIONS_TOKEN."""
    if repo.split("/")[-1] == s.HUB_REPO.split("/")[-1]:
        return os.environ.get("GITHUB_TOKEN", "")
    return os.environ.get("STOCK_ACTIONS_TOKEN", "")


def dispatch(repo: str, workflow: str, inputs: dict | None = None) -> tuple[bool, str]:
    full = repo if "/" in repo else f"{OWNER_REPO}/{repo}"
    token = repo_token(full)
    if not token:
        return False, "이 저장소를 실행할 열쇠(STOCK_ACTIONS_TOKEN)가 아직 없어요"
    code, j = s._gh("POST", f"/repos/{full}/actions/workflows/{workflow}/dispatches",
                    {"ref": "main", "inputs": inputs or {}}, token=token)
    if code == 204:
        return True, "실행했어요"
    return False, f"실행 실패 ({code}): {str(j.get('message', j))[:120]}"


# ---------------------------------------------------------------- 현황
def latest_runs(repo: str, workflow: str, n: int = 1) -> list[dict]:
    full = repo if "/" in repo else f"{OWNER_REPO}/{repo}"
    token = repo_token(full)
    code, j = s._gh("GET", f"/repos/{full}/actions/workflows/{workflow}/runs?per_page={n}", token=token)
    return j.get("workflow_runs", []) if code == 200 else []


def status_text() -> str:
    now = datetime.now(KST)
    lines = [f"📋 <b>{now:%m/%d}({DAYS[now.weekday()]}) {now:%H:%M} 현황</b>"]
    group = None
    problems = 0
    for a in agents_config():
        if a.get("group") != group:
            group = a.get("group")
            lines.append(f"\n<b>{s.esc(group)}</b>")
        if a.get("paused"):
            lines.append(f"⏸ {s.esc(a['name'])} · 잠시 멈춤")
            continue
        if a.get("manual"):
            lines.append(f"✍️ {s.esc(a['name'])} · {s.esc(a['manual'])}")
            continue
        if not repo_token(a["repo"]) and "stock" in a["repo"]:
            # 비공개 저장소(주식)는 STOCK_ACTIONS_TOKEN 이 있어야 볼 수 있음 → 한 줄로만 안내
            if not any("주식 현황은" in l for l in lines):
                lines.append("🔑 주식 현황은 열쇠(STOCK_ACTIONS_TOKEN)를 넣으면 보여요. 알림은 지금도 정상으로 와요.")
            continue
        runs = latest_runs(a["repo"], a["workflow"])
        if not runs:
            lines.append(f"▫️ {s.esc(a['name'])} · 아직 기록 없음")
            continue
        r = runs[0]
        if r["status"] != "completed":
            icon, when = "⏳", "실행 중"
        else:
            icon = {"success": "✅", "failure": "🔴", "cancelled": "⚪️"}.get(r["conclusion"], "⚪️")
            when = kst(r["updated_at"])
            problems += r["conclusion"] == "failure"
        lines.append(f'{icon} <a href="{r["html_url"]}">{s.esc(a["name"])}</a> · {when}')
    pend = pending_items()
    lines.append(f"\n⏳ 승인 대기 {len(pend)}건 · {'🔴 문제 ' + str(problems) + '건' if problems else '🟢 모두 정상'}")
    lines.append("💸 쓴 돈 0원 (모두 무료 한도 안)")
    return "\n".join(lines)


DONE_CHOICES = {"approve", "posted"}


def group_of(key: str, item: dict | None = None) -> str:
    """같은 일(예: 같은 회차 ep01)의 승인 요청 묶음 이름. pl-ep01-071264 → pl-ep01"""
    return (item or {}).get("group") or re.sub(r"(-\d{4,})+$", "", key or "")


def group_done(decided: dict, group: str, except_key: str = "") -> str | None:
    """이 묶음에서 이미 승인(업로드)된 요청이 있으면 그 key."""
    for k, v in decided.items():
        if k != except_key and v.get("choice") in DONE_CHOICES and group_of(k) == group:
            return k
    return None


def close_siblings(key: str, group: str) -> int:
    """같은 묶음의 다른 승인 요청: 목록에서 지우고 텔레그램 카드의 버튼도 없앰 → 다시 안 옴."""
    n = 0
    for it in pending_items(clean=False):
        if it["key"] == key or group_of(it["key"], it) != group:
            continue
        s.state_delete(f"pending/{it['key']}", it["_sha"])
        n += 1
        if it.get("message_id"):
            dest = s.route(it.get("agent", "hub"))
            try:
                s.tg("editMessageReplyMarkup", {"chat_id": dest["chat_id"], "message_id": it["message_id"],
                                                "reply_markup": {"inline_keyboard": []}})
            except RuntimeError:
                pass
    if n:
        print(f"같은 묶음 {group} 의 다른 승인 요청 {n}건 정리")
    return n


def pending_items(clean: bool = True) -> list[dict]:
    code, j = s._gh("GET", f"/repos/{s.HUB_REPO}/contents/hub/state/pending?ref={s.HUB_BRANCH}")
    if code != 200 or not isinstance(j, list):
        return []
    out = []
    decided, _ = s.state_get("decisions", {})
    decided = decided or {}
    for f in j:
        if f["name"].endswith(".json"):
            data, sha = s.state_get(f"pending/{f['name'][:-5]}")
            if data:
                d = decided.get(data.get("key"))
                if clean and ((d and d.get("time", 0) >= data.get("asked", 0))  # 이미 누른 요청
                              or group_done(decided, group_of(data.get("key"), data), data.get("key"))):  # 같은 회차가 이미 승인됨
                    s.state_delete(f"pending/{f['name'][:-5]}", sha)
                    continue
                data["_sha"] = sha
                out.append(data)
    return sorted(out, key=lambda x: x.get("asked", 0))


def pending_text(items) -> str:
    if not items:
        return "⏳ 승인 대기 없음. 할 일이 없어요 🙌"
    lines = [f"⏳ <b>승인 대기 {len(items)}건</b>"]
    for it in items:
        lines.append(f"· {s._tag(it['agent'])} {s.esc(it['title'])} ({kst(it['asked'])})")
    lines.append("\n원래 메시지의 버튼을 누르거나, 아래 버튼으로 바로 처리하세요.")
    return "\n".join(lines)


# ---------------------------------------------------------------- 버튼 처리
def owner_ok(user_id) -> bool:
    _, chat = s._auth()
    return str(user_id) == chat


def mark_message(cb: dict, result_line: str) -> None:
    """누른 버튼을 없애고 메시지 끝에 결과를 붙임."""
    msg = cb.get("message") or {}
    chat, mid = msg.get("chat", {}).get("id"), msg.get("message_id")
    if not chat or not mid:
        return
    old = msg.get("text") if "text" in msg else msg.get("caption", "")
    # 원래 굵게 표시는 텔레그램이 돌려주지 않으므로, 결과 줄만 굵게
    new = s.esc(old or "") + f"\n\n<b>{s.esc(result_line)}</b>"
    try:
        if "text" in msg:
            s.tg("editMessageText", {"chat_id": chat, "message_id": mid, "text": new[:4000],
                                     "parse_mode": "HTML", "disable_web_page_preview": "true"})
        else:
            s.tg("editMessageCaption", {"chat_id": chat, "message_id": mid, "caption": new[:1000],
                                        "parse_mode": "HTML"})
    except RuntimeError as e:
        print(f"(메시지 수정 실패: {e})")


def record_decision(key: str, choice: str) -> dict | None:
    decisions, sha = s.state_get("decisions", {})
    decisions = decisions or {}
    decisions[key] = {"choice": choice, "time": time.time()}
    # 오래된 결정은 60일 뒤 정리
    cut = time.time() - 60 * 86400
    decisions = {k: v for k, v in decisions.items() if v.get("time", 0) > cut}
    s.state_put("decisions", decisions, sha, f"결정: {key} → {choice}")
    item, psha = s.state_get(f"pending/{key}")
    if item and psha:
        s.state_delete(f"pending/{key}", psha)
    return item


def answer(cb: dict, text: str) -> None:
    """버튼 누른 곳에 잠깐 뜨는 안내. 텔레그램은 몇 초 안에만 받아 주므로,
    5분마다 확인하는 방식에선 대부분 시간이 지나 거절돼요. 그래도 처리는 계속합니다."""
    try:
        s.tg("answerCallbackQuery", {"callback_query_id": cb["id"], "text": text[:190]})
    except RuntimeError:
        pass


def handle_callback(cb: dict) -> None:
    data = cb.get("data", "")
    if not owner_ok(cb.get("from", {}).get("id")):
        answer(cb, "주인만 누를 수 있어요")
        return
    parts = data.split("|")
    toast, result = "처리했어요", None
    if parts[0] == "g":  # 그룹 주제 설정 다시 확인
        answer(cb, "확인할게요")
        setup_group((cb.get("message") or {}).get("chat", {}).get("id"))
        return
    if parts[0] == "a" and len(parts) == 3:
        key, choice = parts[1], parts[2]
        label = s.CHOICE_LABEL.get(choice, choice)
        decided, _ = s.state_get("decisions", {})
        done_by = group_done(decided or {}, group_of(key), key) if choice in DONE_CHOICES else None
        if s.decision(key):
            toast = "이미 처리된 요청이에요"
        elif done_by:  # 같은 회차가 이미 승인·업로드됨 → 중복 업로드 막기
            toast = "같은 건이 이미 승인돼서 건너뛰어요"
            result = f"⏭ 이미 다른 카드에서 승인된 건이라 건너뜀 · {kst(time.time())}"
            item, psha = s.state_get(f"pending/{key}")
            if item and psha:
                s.state_delete(f"pending/{key}", psha)
        else:
            answer(cb, f"{label} 접수됐어요")
            toast = None
            item = record_decision(key, choice)
            result = f"{label} · {kst(time.time())}"
            if item is None:  # 정리된 지난 카드 → 아무 작업도 시작하지 않음
                result = f"⏭ 지난 카드라 처리하지 않았어요. 최신 카드에서 눌러 주세요 · {kst(time.time())}"
            if choice in DONE_CHOICES and item is not None:
                close_siblings(key, group_of(key, item))
            hrs = ((item or {}).get("snooze") or {}).get(choice)
            if hrs:
                snooze(item, choice, hrs)
                result += f" · {kst(time.time() + hrs * 3600)}에 다시 여쭐게요"
            oc = (item or {}).get("on_choice")
            if oc and oc.get("workflow"):
                ok, why = dispatch(oc.get("repo") or item.get("repo") or s.HUB_REPO, oc["workflow"],
                                   {**(oc.get("inputs") or {}), "choice": choice})
                result += " · 다음 단계 시작" if ok else f" · ⚠️ {why}"
    elif parts[0] == "r" and len(parts) == 3:
        answer(cb, "🔁 접수됐어요. 다시 실행할게요")
        toast = None
        ok, why = dispatch(parts[1], parts[2])
        result = ("🔁 다시 실행 시작 · " if ok else f"⚠️ {why} · ") + kst(time.time())
    elif parts[0] == "k" and len(parts) == 3:
        week, val = parts[1], parts[2]
        if val == "more":
            msg = cb.get("message") or {}
            s.tg("editMessageReplyMarkup", {"chat_id": msg.get("chat", {}).get("id"),
                                            "message_id": msg.get("message_id"),
                                            "reply_markup": {"inline_keyboard": kdp_keyboard(week, big=True)}})
            toast = "20권 이상"
        else:
            answer(cb, f"📚 {val}권 접수됐어요")
            toast = None
            save_kdp(week, int(val))
            result = f"📚 {week[5:].replace('-', '/')}~ 주 KDP {val}권 기록 완료"
            if send_weekly_once(week, "판매 입력 직후"):
                result += " · 📊 주간 성적표 만드는 중 (2~3분)"
    elif parts[0] == "x":
        result = "🔕 알겠어요. 오늘은 그대로 둘게요."
        toast = "오늘은 쉬어요"
    elif parts[0] == "p":  # 승인 대기 목록에서 바로 처리
        return handle_callback({**cb, "data": "a|" + "|".join(parts[1:])})
    if toast:
        answer(cb, toast)
    if result:
        mark_message(cb, result)


# ---------------------------------------------------------------- KDP 판매 (버튼으로)
def week_key(d: datetime | None = None) -> str:
    d = d or datetime.now(KST)
    return (d - timedelta(days=d.weekday())).strftime("%Y-%m-%d")


def kdp_keyboard(week: str, big: bool = False) -> list:
    nums = list(range(20, 100, 5)) + [100] if big else list(range(0, 20))
    rows = [[{"text": f"{n}" + ("+" if big and n == 100 else ""), "callback_data": f"k|{week}|{n}"}
             for n in nums[i:i + 5]] for i in range(0, len(nums), 5)]
    if not big:
        rows.append([{"text": "20권 이상 ▸", "callback_data": f"k|{week}|more"}])
    return rows


def ask_kdp(week: str | None = None) -> None:
    week = week or week_key()
    CTX.pop("route", None)
    reply(f"📚 <b>이번 주({week[5:].replace('-', '/')}~) KDP 몇 권 팔렸나요?</b>\n"
          "아래 링크(KDP 보고서)를 열어 '이번 주' 판매 권수를 보고 숫자를 눌러 주세요.\n"
          "👉 https://kdpreports.amazon.com/dashboard", buttons=kdp_keyboard(week))


def save_kdp(week: str, books: int) -> None:
    kdp, sha = s.state_get("kdp_sales", {})
    kdp = kdp or {}
    kdp[week] = {"books": books, "time": time.time()}
    s.state_put("kdp_sales", kdp, sha, f"KDP 판매 기록 {week}")


# ---------------------------------------------------------------- 글 처리
SALES = re.compile(r"^\s*판매\s*(\d+)\s*(?:권)?\s*(?:\$?\s*([\d.]+)\s*(?:달러|\$)?)?\s*$")


CTX: dict = {}  # 지금 처리 중인 메시지가 온 곳 (그룹의 어느 주제인지)


def here() -> dict:
    """답장 보낼 곳: 방금 누른 곳(그룹 주제 또는 1:1), 아니면 비서실 주제."""
    return dict(CTX.get("route") or s.route("hub"))


def reply(text: str, buttons=None, menu: bool = False) -> None:
    p = {"text": text[:4000], "parse_mode": "HTML", "disable_web_page_preview": "true"}
    if buttons:
        p["reply_markup"] = {"inline_keyboard": buttons}
    elif menu:
        p["reply_markup"] = MENU
    if CTX.get("route"):
        s.tg("sendMessage", {**p, **CTX["route"]})
    else:
        s.send("hub", "sendMessage", p)


# ---------------------------------------------------------------- 그룹 주제(Topics) 자동 만들기
TOPIC_HELLO = {
    "hub": "비서실 본부예요. 현황 · 승인 대기 · 성적표 · 실패 알림이 여기로 와요. 아래 메뉴 버튼을 써 주세요 👇",
    "kdp": "KDP 책 방이에요. 매주 새 책 승인, 올릴 파일과 문구가 여기로 와요.",
    "playlist": "플레이리스트 유튜브 방이에요. 곡·영상 승인과 업로드 소식이 여기로 와요.",
    "stock": "주식 방이에요. 시황 브리핑, 급변 알림, 모의 매매 소식이 여기로 와요.",
}


def _group_ask(chat_id, text: str) -> None:
    s.tg("sendMessage", {"chat_id": chat_id, "text": text, "parse_mode": "HTML",
                         "reply_markup": {"inline_keyboard": [[{"text": "🔄 했어요, 다시 확인", "callback_data": "g|setup"}]]}})


def setup_group(chat_id) -> bool:
    """Jacob 이 만든 그룹에 프로젝트별 색깔 주제를 만들고, 이후 모든 메시지를 거기로 보냄."""
    info = s.tg("getChat", {"chat_id": chat_id})["result"]
    if not info.get("is_forum"):
        _group_ask(chat_id, "🟢 <b>비서실</b>이에요!\n그룹 이름을 눌러 → 편집(연필) → <b>주제(Topics)</b> 를 켜 주세요. "
                            "그러면 프로젝트마다 색깔 방을 만들어 드릴게요.")
        return False
    t, sha = s.state_get("topics", {})
    t = t or {}
    threads = dict(t.get("threads") or {}) if str(t.get("chat")) == str(chat_id) else {}
    made = []
    try:
        for agent, (name, color) in s.TOPICS.items():
            if agent in threads:
                continue
            r = s.tg("createForumTopic", {"chat_id": chat_id, "name": name, "icon_color": color})["result"]
            threads[agent] = r["message_thread_id"]
            made.append(agent)
    except RuntimeError as e:
        print(f"(주제 만들기 실패: {e})")
        if threads:
            s.state_put("topics", {"chat": chat_id, "threads": threads, "partial": True}, sha, "비서실: 그룹 주제 일부")
        _group_ask(chat_id, "🟢 봇에게 권한이 조금 더 필요해요.\n그룹 이름 → 편집 → <b>관리자</b> → jacob_stock_bot → "
                            "<b>주제 관리</b> 를 켜고 저장해 주세요.")
        return False
    s.state_put("topics", {"chat": chat_id, "threads": threads, "time": time.time()}, sha, "비서실: 그룹 주제 연결")
    s._TOPICS_CACHE["v"] = {"chat": chat_id, "threads": threads}
    CTX.pop("route", None)
    for agent in made:
        p = {"chat_id": chat_id, "message_thread_id": threads[agent],
             "text": f"{s._tag(agent)}\n{TOPIC_HELLO.get(agent, '')}", "disable_notification": "true"}
        if agent == "hub":
            p["reply_markup"] = MENU
        s.tg("sendMessage", p)
    _, me = s._auth()
    try:
        s.tg("sendMessage", {"chat_id": me, "text": "✅ 이제부터 알림은 '비서실' 그룹의 색깔 방으로 가요.\n"
                                                  "🟢 비서실 · 🟡 KDP · 🟣 플레이리스트 · 🔵 주식\n이 1:1 방은 비상용으로만 써요."})
    except RuntimeError:
        pass
    print(f"그룹 주제 연결 완료: {threads}")
    return True


def maybe_setup(chat: dict, from_id) -> bool:
    """주인이 그룹에서 처음 말하거나 봇을 관리자로 올리면 자동 연결. 이미 연결된 그룹이면 False."""
    if chat.get("type") not in ("group", "supergroup") or not owner_ok(from_id):
        return False
    t = s.topics()
    if str(t.get("chat")) == str(chat.get("id")) and not t.get("partial"):
        return False
    setup_group(chat["id"])
    return True


def handle_text(msg: dict) -> None:
    if not owner_ok(msg.get("from", {}).get("id")):
        return
    chat = msg.get("chat", {})
    if msg.get("migrate_to_chat_id"):  # 주제를 켜면 그룹이 새 번호로 바뀜 → 새 번호 쪽에서 처리
        return
    if chat.get("type") in ("group", "supergroup"):
        if maybe_setup(chat, msg["from"]["id"]):
            return
        if not (msg.get("text") or "voice" in msg or "audio" in msg):
            return  # 입장·주제 생성 같은 안내 메시지는 무시
        CTX["route"] = {"chat_id": chat["id"],
                        **({"message_thread_id": msg["message_thread_id"]} if msg.get("is_topic_message") else {})}
    else:
        CTX["route"] = {"chat_id": chat.get("id")} if chat.get("id") else None
    if "voice" in msg or "audio" in msg:  # 🎤 음성 → 자비스
        import voice
        voice.handle(msg, sys.modules[__name__])
        return
    t = (msg.get("text") or "").strip()
    if t in ("/start", "/menu", "메뉴"):
        reply("🗂 <b>비서실</b>이에요. 모든 에이전트의 보고와 결재가 여기로 와요.\n"
              "글을 칠 필요 없이 아래 버튼만 누르면 돼요.", menu=True)
    elif "현황" in t:
        reply(status_text(), menu=True)
    elif "승인" in t:
        items = pending_items()
        kb = []
        for it in items[:8]:
            btns = it.get("buttons") or s.APPROVE_BUTTONS
            kb.append([{"text": f"{lab} · {it['title'][:14]}", "callback_data": f"p|{it['key']}|{ch}"}
                       for lab, ch in btns])
        reply(pending_text(items), buttons=kb or None)
    elif "판매" in t and not SALES.match(t):
        ask_kdp()
    elif "성적표" in t:
        ok, why = dispatch(s.HUB_REPO, "weekly-report.yml", {"mode": "now"})
        reply("📊 성적표를 만들고 있어요. 2~3분 뒤에 도착해요." if ok else f"⚠️ {why}")
    elif m := SALES.match(t):
        books, usd = int(m.group(1)), float(m.group(2)) if m.group(2) else None
        kdp, sha = s.state_get("kdp_sales", {})
        kdp = kdp or {}
        week = (datetime.now(KST) - timedelta(days=datetime.now(KST).weekday())).strftime("%Y-%m-%d")
        kdp[week] = {"books": books, "usd": usd, "time": time.time()}
        s.state_put("kdp_sales", kdp, sha, f"KDP 판매 기록 {week}")
        reply(f"📚 이번 주 KDP 판매 {books}권" + (f", ${usd:g}" if usd is not None else "") + " 기록했어요.")
    elif len(t) >= 2:  # 메뉴에 없는 말 → 자비스가 알아듣고 답 (말로 하는 것과 같음)
        import voice
        voice.handle(msg, sys.modules[__name__])
    else:
        reply("아래 버튼을 눌러 주세요 👇", menu=True)


def handle_member(m: dict) -> None:
    """봇이 그룹에 들어가거나 관리자가 됐을 때: 관리자면 바로 주제 만들기 시도."""
    if (m.get("new_chat_member") or {}).get("status") == "administrator":
        maybe_setup(m.get("chat", {}), (m.get("from") or {}).get("id"))


# ---------------------------------------------------------------- 일요일 = 그 주 마감
# GitHub 예약 실행은 몇 시간씩 늦어서, 항상 깨어 있는 비서실이 직접 시각을 봐요.
ASK_AT = (20, 0)      # 일요일 20:00 KST: KDP 판매 몇 권?
SEND_BY = (21, 30)    # 21:30 까지 답이 없으면 '입력 전' 으로 성적표 발송


def send_weekly_once(week: str, why: str) -> bool:
    w, sha = s.state_get("weekly", {})
    w = w or {}
    if w.get(week, {}).get("sent"):
        return False
    ok, msg = dispatch(s.HUB_REPO, "weekly-report.yml", {"mode": "now"})
    if ok:
        w.setdefault(week, {})["sent"] = time.time()
        s.state_put("weekly", w, sha, f"주간 성적표 발송 ({why})")
    print(f"주간 성적표 발송 ({why}): {msg}")
    return ok


def hub_alert_on(name: str) -> bool:
    return s.alert_on(name)


def sunday_close(now: datetime | None = None) -> None:
    if not hub_alert_on("sunday_close"):  # 비서실 방 알림 꺼짐
        return
    now = now or datetime.now(KST)
    if now.weekday() != 6 or (now.hour, now.minute) < ASK_AT:
        return
    week = week_key(now)
    w, sha = s.state_get("weekly", {})
    w = w or {}
    st = w.get(week, {})
    if not st.get("asked"):
        ask_kdp(week)
        st["asked"] = time.time()
        w[week] = st
        s.state_put("weekly", w, sha, "일요일 마감: KDP 판매 질문")
        return
    if not st.get("sent") and (now.hour, now.minute) >= SEND_BY:
        send_weekly_once(week, "21:30 자동")


# ---------------------------------------------------------------- 24시간 리마인드
def snooze(item: dict, choice: str, hrs: float) -> None:
    """'나중에'·'초안만' 같은 버튼 → N시간 뒤 같은 카드를 시안과 함께 한 번만 다시 보냄 (reminders.json)."""
    it = {k: v for k, v in item.items() if not k.startswith("_")}
    for _ in range(3):
        items, sha = s.state_get("reminders", [])
        items = [r for r in (items or []) if (r.get("reask") or {}).get("key") != it["key"]]  # 같은 카드는 하나만
        items.append({"at": time.time() + hrs * 3600, "agent": it.get("agent", "hub"),
                      "title": it.get("title", ""), "reask": it, "after": choice})
        if s.state_put("reminders", items, sha, f"다시 여쭐 예약: {it['key']} ({hrs}h)"):
            return


def send_due_reminders() -> None:
    """hub/state/reminders.json 에 적어 둔 '나중에 알려 줘'를 그 시각이 지나면 보냄 (토큰 0, 비서실이 깨어 있을 때마다 확인)."""
    items, sha = s.state_get("reminders", [])
    if not items:
        return
    now, keep, sent = time.time(), [], 0
    for it in items:
        if it.get("at", 0) <= now:
            try:
                if it.get("reask"):  # 미뤄 둔 확인 카드 다시 보내기 (그 사이 이미 눌렀으면 건너뜀)
                    item = it["reask"]
                    d = s.decision(item["key"])
                    if d and d != it.get("after"):
                        sent += 1  # 이미 다른 답을 눌렀음 → 예약만 지움
                        continue
                    head = ("📝 초안으로 두셨던 건이에요. 이제 올리셨나요?" if it.get("after") == "draft"
                            else "⏰ 말씀하신 대로 다시 여쭤요.")
                    msg = s.resend_ask(item, head)
                    s.register_pending({**item, "asked": time.time(), "reminded": True,
                                        "message_id": (msg or {}).get("message_id", item.get("message_id"))})
                    sent += 1
                    continue
                if not hub_alert_on("reminders"):  # 비서실 방 예약 알림 꺼짐 → 보내지 않고 지움
                    sent += 1
                    continue
                s.notify(it.get("agent", "hub"), it["title"], it.get("body", ""), level="urgent")
                sent += 1
                continue
            except Exception as e:
                print(f"(리마인더 전송 실패: {e})")
        keep.append(it)
    if sent:
        s.state_put("reminders", keep, sha, f"리마인더 {sent}건 보냄")
        print(f"리마인더 {sent}건 보냄")


def remind_pending() -> None:
    if not hub_alert_on("remind_pending"):  # 비서실 방 알림 꺼짐
        return
    for it in pending_items():
        if it.get("reminded") or time.time() - it.get("asked", 0) < 24 * 3600:
            continue
        m = re.search(r"\b(ep\d+)\b", it.get("key", ""))
        sent_at = time.strftime("%m/%d %H:%M", time.gmtime(it.get("asked", time.time()) + 9 * 3600))
        msg = s.resend_ask(it, (f"[{m.group(1)}] " if m else "") +
                           f"⏰ 새 요청이 아니라 {sent_at}에 보낸 카드를 다시 보여 드려요 (하루 동안 답이 없어서 한 번만). 시안 보고 눌러 주세요.")
        it["message_id"] = (msg or {}).get("message_id", it.get("message_id"))
        sha = it.pop("_sha")
        it["reminded"] = True
        s.state_put(f"pending/{it['key']}", it, sha, f"리마인드: {it['title'][:40]}")


# ---------------------------------------------------------------- 메인
def main() -> None:
    if "--hello" in sys.argv:  # 설치 확인용: 메뉴 버튼 + 시험 승인 요청
        reply("🗂 <b>비서실</b> 연결 완료!\n이제 모든 에이전트의 보고와 결재가 여기로 와요. 아래 버튼만 누르면 돼요.", menu=True)
        s.ask("hub", f"hello-{int(time.time())}", "시험 승인 요청이에요", "아무 버튼이나 눌러 보세요. 바로 '접수됐어요'가 뜨고 결과가 이 메시지에 붙어요.",
              buttons=[("👍 잘 보여요", "approve"), ("👎 이상해요", "drop")], confirm=True)
        return
    if "--voice-test" in sys.argv:  # 자비스 시험: 시세 + 목소리 (AI 없이)
        import voice
        line = voice.quote("SOXL")
        reply(f"🎙 <b>자비스 시험</b>\n{s.esc(line)}\n\n이 아래에 목소리 답이 오면 성공이에요."
              + ("" if voice._key() else "\n(GEMINI_API_KEY 열쇠는 아직 없어요)"))
        ogg = voice.speak("안녕하세요 제이콥님, 자비스예요. " + line.split(" (")[0].replace("$", "") + " 달러예요.")
        if ogg:
            s.send("hub", "sendVoice", {}, file=("voice", ogg))
        else:
            sys.exit("목소리 만들기 실패")
        return
    close = [a.split("=", 1)[1] for a in sys.argv if a.startswith("--close=") and a.split("=", 1)[1]]
    if close:  # "정리해줘": 지난 승인 카드를 목록에서 빼고 버튼을 지움 (새 메시지 없음)
        s.close_pending(keys=[k.strip() for k in close[0].split(",") if k.strip()])
    reask = [a.split("=", 1)[1] for a in sys.argv if a.startswith("--reask=") and a.split("=", 1)[1]]
    if reask:  # "다시 보내줘": 아직 안 누른 승인 요청을 새 메시지로 다시 보내고 바로 듣기 모드로
        for key in reask[0].split(","):
            key = key.strip()
            item, isha = s.state_get(f"pending/{key}")
            if not item:
                print(f"(승인 대기에 없는 요청: {key})")
                continue
            msg = s.resend_ask(item, "🔁 다시 보내요. 누르자마자 '접수됐어요'가 떠요.")
            item["message_id"] = (msg or {}).get("message_id")
            s.state_put(f"pending/{key}", item, isha, f"다시 보냄: {item['title'][:40]}")
            print(f"다시 보냄: {key}")
    if "--ask-kdp" in sys.argv:
        ask_kdp()
        return
    token, chat = s._auth()
    if not token or not chat:
        print("TELEGRAM_BOT_TOKEN / TELEGRAM_CHAT_ID 비밀값이 아직 없어요. 설정 전이라 조용히 끝냅니다.")
        return
    # 웹훅(예: Cloudflare Worker)이 텔레그램 소식 하나를 넘겨준 경우: 그것만 처리
    raw = (os.environ.get("UPDATE_JSON") or "").strip()
    if raw:
        u = json.loads(raw)
        if "callback_query" in u:
            handle_callback(u["callback_query"])
        elif "message" in u:
            handle_text(u["message"])
        elif "my_chat_member" in u:
            handle_member(u["my_chat_member"])
        print("넘겨받은 소식 1개 처리")
        return
    # 듣기 모드: 그 시간 동안은 버튼을 누르자마자 바로 반응 (텔레그램 '롱폴링')
    listen = 0.0
    for a in sys.argv:
        if a.startswith("--listen="):
            listen = float(a.split("=")[1] or 0)
    start = time.time()
    deadline = start + listen * 60
    cap = start + 25 * 60  # 한 번에 최대 25분
    off, sha = s.state_get("offset", {"offset": 0})
    offset = (off or {}).get("offset", 0)
    total = 0
    last_check = 0.0
    while True:
        if time.time() - last_check > 240:  # 4분마다 일요일 마감 확인
            last_check = time.time()
            try:
                sunday_close()
            except Exception as e:
                print(f"(일요일 마감 확인 실패: {e})")
        wait = int(max(0, min(50, deadline - time.time())))
        try:
            res = s.tg("getUpdates", {"offset": offset, "timeout": wait,
                                      "allowed_updates": ["message", "callback_query", "my_chat_member"]}, timeout=wait + 20)
        except RuntimeError as e:
            if "409" in str(e):
                print("(다른 확인 작업이 같은 봇을 읽는 중이라 이번엔 건너뜀)")
                break
            raise
        updates = res.get("result", [])
        # 버튼·메뉴는 바로바로, 시간이 걸리는 음성(자비스)은 맨 뒤에 처리
        slow = lambda u: "voice" in (u.get("message") or {}) or "audio" in (u.get("message") or {})
        for u in sorted(updates, key=slow):
            try:
                CTX.clear()
                if "callback_query" in u:
                    handle_callback(u["callback_query"])
                elif "message" in u:
                    handle_text(u["message"])
                elif "my_chat_member" in u:
                    handle_member(u["my_chat_member"])
            except Exception as e:  # 하나가 실패해도 나머지는 처리
                print(f"(처리 실패 {u.get('update_id')}: {type(e).__name__}: {e})")
        if updates:
            total += len(updates)
            offset = updates[-1]["update_id"] + 1
            s.state_put("offset", {"offset": offset}, sha, "비서실: 읽은 위치")
            _, sha = s.state_get("offset")
            # Jacob 이 지금 쓰고 있으니 10분 더 바로바로 반응
            deadline = min(cap, max(deadline, time.time() + 10 * 60))
        if time.time() >= deadline:
            break
    print(f"새 소식 {total}개 처리 · {round((time.time() - start) / 60, 1)}분 대기")
    remind_pending()
    send_due_reminders()
    keep_listening()


def keep_listening() -> None:
    """agents.json 의 always_listen 이 true 이면 항상, 아니면 하루 안에 보낸 승인 요청이 남아 있을 때, 이번 작업이 끝나자마자 다음 듣기 작업을 이어서 켬.
    GitHub 5분 예약이 거의 안 돌아서, 승인 대기가 있는 동안은 언제 눌러도 바로 반응하게 하려는 것.
    승인 대기가 없거나 하루가 지나면 멈춤 (그 뒤엔 리마인드 + 예약 확인)."""
    if not hub_alert_on("reminders"):  # 비서실 방 알림 꺼짐
        return
    always = json.loads((Path(__file__).parent / "agents.json").read_text()).get("always_listen", False)
    fresh = [it for it in pending_items() if time.time() - it.get("asked", 0) < 24 * 3600]
    if not fresh and not always:
        print("승인 대기 없음 → 듣기 이어가기 안 함")
        return
    code, j = s._gh("POST", f"/repos/{s.HUB_REPO}/actions/workflows/secretary.yml/dispatches",
                    {"ref": s.HUB_BRANCH, "inputs": {"listen": "25"}})
    why = "항상 대기" if always else f"승인 대기 {len(fresh)}건"
    print(f"{why} → 다음 듣기 작업 예약 ({code})")


if __name__ == "__main__":
    main()
