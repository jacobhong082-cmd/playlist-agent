"""
비서실 (Secretary) — 모든 에이전트가 같이 쓰는 텔레그램 공통 부품.

추가 설치 없이 파이썬 기본 기능만 씁니다. 다른 저장소에서는 이 파일 하나만 내려받아 쓰면 됩니다:
    curl -fsSL https://raw.githubusercontent.com/jacobhong082-cmd/playlist-agent/main/hub/secretary.py -o secretary.py

필요한 환경 변수 (GitHub → Settings → Secrets):
    TELEGRAM_BOT_TOKEN, TELEGRAM_CHAT_ID
선택:
    GITHUB_TOKEN   승인 요청을 비서실 '승인 대기' 목록에 올릴 때 (비서실 저장소 안에서는 자동으로 있음)

쓰는 법:
    import secretary as s
    s.notify("playlist", "12곡 작곡 완료", "내일 영상으로 만들어요.")              # 조용히 도착 (소리 없음)
    s.notify("playlist", "업로드 실패", "원인: ...", level="urgent")               # 소리 나는 알림
    s.fail("stock", "시황 브리핑", "Gemini 무료 한도 초과", retry=("stock-agent", "daily-briefing.yml"))
    s.ask("playlist", "pl-1125", "새 영상 올릴까요?", "Late Night Seoul · 12곡",
          photo="thumb.png", checks=s.preflight(meta),
          on_choice={"workflow": "upload.yml", "inputs": {"id": "1125"}})
    s.decision("pl-1125")   # → None(아직) / "approve" / "redo" / "drop"

알림 3단계:
    urgent  소리 나는 알림 (실패, 승인 필요)
    normal  조용히 도착 (완료 보고) — 텔레그램 '무음 메시지' 기능
    log     텔레그램에 보내지 않고 기록만 (주간 성적표 재료)
"""
from __future__ import annotations

import base64
import hashlib
import json
import os
import time
import urllib.error
import urllib.parse
import urllib.request
import uuid

HUB_REPO = "jacobhong082-cmd/playlist-agent"
HUB_BRANCH = os.environ.get("HUB_BRANCH", "main")

# 에이전트 이름표 (텔레그램 메시지 맨 앞에 붙는 꼬리표). 색 = 그룹 '주제(Topics)' 아이콘 색과 같음
AGENTS = {
    "playlist": "🟣 플레이리스트",
    "kdp": "🟡 KDP",
    "stock": "🔵 주식",
    "hub": "🟢 비서실",
    "yessa": "🩷 YESSA",
}
# 텔레그램 그룹 주제(Topics): 이름 · 아이콘 색 (텔레그램이 허용하는 6색 중)
TOPICS = {
    "hub": ("🗂 비서실", 0x8EEE98),        # 초록
    "kdp": ("📚 KDP", 0xFFD67E),          # 노랑
    "playlist": ("🎵 플레이리스트", 0xCB86DB),  # 보라
    "stock": ("📈 주식", 0x6FB9F0),        # 파랑
}

# 승인 버튼 기본 세트
APPROVE_BUTTONS = [("✅ 올리기", "approve"), ("🔁 다시 만들기", "redo"), ("❌ 버리기", "drop")]
CHOICE_LABEL = {"approve": "✅ 승인", "redo": "🔁 다시 만들기", "drop": "❌ 버림",
                "retry": "🔁 다시 실행", "skip": "🔕 오늘은 쉬기",
                "posted": "✅ 올렸어요", "draft": "📝 초안만 저장", "later": "⏰ 나중에"}

# Jacob 이 직접 올리는 일(KDP 책·유튜브 폰 업로드) 확인 버튼. 한 번 누르면 기록되고 알림이 멈춰요.
UPLOAD_BUTTONS = [("✅ 올렸어", "posted"), ("📝 초안만 저장", "draft"), ("⏰ 나중에", "later")]


# ---------------------------------------------------------------- 텔레그램 기본
def _auth():
    token = (os.environ.get("TELEGRAM_BOT_TOKEN") or "").strip()
    chat = (os.environ.get("TELEGRAM_CHAT_ID") or "").strip()
    if token.lower().startswith("bot"):
        token = token[3:]
    return token, chat


def _multipart(fields: dict, file_field, path=None):
    """file_field 가 {이름: 경로} 사전이면 파일 여러 개 (사진 앨범 sendMediaGroup 용)."""
    boundary = uuid.uuid4().hex
    out = []
    for k, v in fields.items():
        out.append(f'--{boundary}\r\nContent-Disposition: form-data; name="{k}"\r\n\r\n{v}\r\n'.encode())
    files = file_field if isinstance(file_field, dict) else {file_field: path}
    for field, fpath in files.items():
        with open(fpath, "rb") as f:
            data = f.read()
        name = os.path.basename(str(fpath))
        out.append(f'--{boundary}\r\nContent-Disposition: form-data; name="{field}"; filename="{name}"\r\n'
                   f"Content-Type: application/octet-stream\r\n\r\n".encode() + data + b"\r\n")
    out.append(f"--{boundary}--\r\n".encode())
    return b"".join(out), f"multipart/form-data; boundary={boundary}"


def tg(method: str, params: dict | None = None, file: tuple[str, str] | None = None,
       timeout: int = 60) -> dict:
    """텔레그램 API 호출. 연결 문제는 10·30·60초 뒤 다시 시도. 실패하면 RuntimeError."""
    token, _ = _auth()
    if not token:
        raise RuntimeError("TELEGRAM_BOT_TOKEN 이 없어요")
    url = f"https://api.telegram.org/bot{token}/{method}"
    params = {k: (json.dumps(v, ensure_ascii=False) if isinstance(v, (dict, list)) else v)
              for k, v in (params or {}).items() if v is not None}
    last = None
    for wait in (10, 30, 60, None):
        try:
            if isinstance(file, dict):
                body, ctype = _multipart(params, file)
            elif file:
                body, ctype = _multipart(params, file[0], file[1])
            else:
                body, ctype = urllib.parse.urlencode(params).encode(), "application/x-www-form-urlencoded"
            req = urllib.request.Request(url, body, {"Content-Type": ctype})
            with urllib.request.urlopen(req, timeout=timeout) as r:
                return json.loads(r.read().decode())
        except urllib.error.HTTPError as e:
            text = e.read().decode(errors="replace")[:300]
            last = f"{e.code} {text}"
            if e.code < 500 and e.code != 429:
                raise RuntimeError(f"텔레그램이 거절했어요 ({method}): {last}") from None
        except (urllib.error.URLError, TimeoutError, ConnectionError) as e:
            last = str(e)
        if wait is None:
            break
        print(f"(텔레그램 연결 문제, {wait}초 뒤 다시: {last})")
        time.sleep(wait)
    raise RuntimeError(f"텔레그램에 연결하지 못했어요 ({method}): {last}")


def _tag(agent: str) -> str:
    return AGENTS.get(agent, agent)


_TOPICS_CACHE: dict = {}
TOPICS_RAW = "https://raw.githubusercontent.com/jacobhong082-cmd/playlist-agent/main/hub/state/topics.json"
TOPICS_LOCAL = os.path.join(os.path.dirname(os.path.abspath(__file__)), "state", "topics.json")


def topics() -> dict:
    """그룹 설정 {"chat": 그룹 id, "threads": {"kdp": 주제 id, ...}} — 아직 그룹이 없으면 {}."""
    if "v" not in _TOPICS_CACHE:
        t = {}
        try:
            t, _ = state_get("topics", {})
        except Exception as e:
            print(f"(주제 설정 읽기 실패: {e})")
        # GitHub API 가 막혀도(열쇠 없는 실행의 사용 한도 등) 1:1 로 새지 않게: 공개 주소 → 내려받은 파일 순으로 다시 읽음
        if not (t or {}).get("chat"):
            try:
                with urllib.request.urlopen(TOPICS_RAW, timeout=15) as r:
                    t = json.loads(r.read())
            except Exception as e:
                print(f"(주제 설정 공개 주소 읽기 실패: {e})")
        if not (t or {}).get("chat") and os.path.exists(TOPICS_LOCAL):
            with open(TOPICS_LOCAL, encoding="utf-8") as f:
                t = json.load(f)
        _TOPICS_CACHE["v"] = t or {}
    return _TOPICS_CACHE["v"]


def route(agent: str = "hub") -> dict:
    """이 에이전트 메시지가 갈 곳: 그룹이 있으면 그 프로젝트 주제, 없으면 1:1 대화방."""
    _, chat = _auth()
    t = topics()
    if t.get("chat") and t.get("threads"):
        th = t["threads"].get(agent) or t["threads"].get("hub")
        return {"chat_id": t["chat"], **({"message_thread_id": th} if th else {})}
    return {"chat_id": chat}


_MEDIA: list = []  # 이번 실행에서 보낸 미리보기(사진·영상·음악·파일) → 다음 승인 요청에 '시안'으로 묶임
MEDIA_METHODS = {"sendAudio", "sendVideo", "sendPhoto", "sendDocument", "sendVoice", "sendAnimation"}


def send(agent: str, method: str, params: dict, file=None, timeout: int = 60) -> dict:
    r = _send_routed(agent, method, params, file, timeout)
    if method in MEDIA_METHODS and r.get("ok") and not params.get("reply_markup"):
        res = r["result"]
        _MEDIA.append({"chat": res.get("chat", {}).get("id"), "mid": res.get("message_id")})
    return r


def _send_routed(agent: str, method: str, params: dict, file=None, timeout: int = 60) -> dict:
    """프로젝트 주제로 보내기. 주제가 지워졌거나 그룹에서 빠졌으면 1:1 대화방으로 대신 보냄."""
    r = route(agent)
    try:
        return tg(method, {**params, **r}, file=file, timeout=timeout)
    except RuntimeError as e:
        _, chat = _auth()
        if str(r["chat_id"]) == chat:
            raise
        hub = (topics().get("threads") or {}).get("hub")
        if r.get("message_thread_id") and hub and hub != r["message_thread_id"]:
            try:  # 주제 방만 문제면 같은 그룹의 🟢 비서실 방으로
                print(f"(주제 방으로 못 보내 비서실 방으로 보냄: {e})")
                return tg(method, {**params, "chat_id": r["chat_id"], "message_thread_id": hub}, file=file, timeout=timeout)
            except RuntimeError as e2:
                e = e2
        print(f"(비서실 그룹 자체로 못 보내 1:1로 보냄: {e})")
        return tg(method, {**params, "chat_id": chat}, file=file, timeout=timeout)


def send_text(agent: str, text: str, *, html: bool = True, silent: bool = True, buttons=None) -> dict | None:
    """그냥 글 한 개 (꼬리표 없이). html=True 면 <b>, <code> 사용 가능."""
    token, chat = _auth()
    if not token or not chat:
        print(text)
        return None
    p = {"text": text[:4000], "disable_notification": "true" if silent else "false",
         "disable_web_page_preview": "true"}
    if html:
        p["parse_mode"] = "HTML"
    if buttons:
        p["reply_markup"] = {"inline_keyboard": buttons}
    return send(agent, "sendMessage", p).get("result")


def send_doc(agent: str, path: str, caption: str = "", silent: bool = True) -> dict | None:
    token, chat = _auth()
    if not token or not chat:
        print("(텔레그램 설정 없음) 파일:", path)
        return None
    return send(agent, "sendDocument", {"caption": caption[:1000], "disable_notification": "true" if silent else "false"},
                file=("document", str(path)), timeout=300).get("result")


def _send(text: str, *, silent: bool, buttons=None, photo: str | None = None, agent: str = "hub") -> dict | None:
    token, chat = _auth()
    if not token or not chat:
        print("(텔레그램 설정이 없어 전송 생략)\n" + text)
        return None
    p = {"parse_mode": "HTML", "disable_notification": "true" if silent else "false",
         "disable_web_page_preview": "true"}
    if buttons:
        p["reply_markup"] = {"inline_keyboard": buttons}
    if photo and os.path.exists(photo):
        p["caption"] = text[:1000]
        try:
            return send(agent, "sendPhoto", p, file=("photo", photo))["result"]
        except RuntimeError as e:
            print(f"(사진 전송 실패, 글로만 보냄: {e})")
            p.pop("caption")
    p["text"] = text[:4000]
    return send(agent, "sendMessage", p)["result"]


def esc(s) -> str:
    return str(s).replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")


# ---------------------------------------------------------------- 보고 · 실패
def alert_on(name: str) -> bool:
    """agents.json hub_alerts 에서 끈 알림 종류면 False (적혀 있지 않으면 켜진 것).
    result = 버튼 누른 뒤 결과 안내·확인 부탁, failures = ❗실패 알림 (주식 저장소는 따로라 영향 없음)."""
    try:
        from pathlib import Path
        cfg = json.loads((Path(__file__).parent / "agents.json").read_text()).get("hub_alerts", {})
        return bool(cfg.get(name, True))
    except Exception:
        return True


def notify(agent: str, title: str, body: str = "", level: str = "normal",
           photo: str | None = None, link: str | None = None, kind: str | None = None) -> dict | None:
    """진행 보고. level: urgent(소리) / normal(무음) / log(기록만). kind 를 주면 그 종류가 꺼져 있을 때 안 보냄."""
    if kind and not alert_on(kind):
        print(f"(알림 꺼짐 [{kind}]: {title})")
        return None
    text = f"{_tag(agent)}\n<b>{esc(title)}</b>"
    if body:
        text += f"\n{esc(body)}"
    if link:
        text += f'\n<a href="{esc(link)}">자세히 보기</a>'
    if level == "log":
        print("[기록] " + text)
        return None
    return _send(text, silent=(level != "urgent"), photo=photo, agent=agent)


def fail(agent: str, job: str, reason: str, retry: tuple[str, str] | None = None,
         link: str | None = None, auto_retry_note: str | None = None) -> dict | None:
    """실패 알림 (소리 남). retry=(저장소 이름, 워크플로 파일) 을 주면 '🔁 지금 다시' 버튼이 붙습니다."""
    if not alert_on("failures"):
        print(f"(실패 알림 꺼짐: {job} · {reason[:200]})")
        return None
    text = f"{_tag(agent)} · ❗ <b>실패</b>\n<b>{esc(job)}</b> 작업이 멈췄어요\n원인: {esc(reason)[:400]}"
    if auto_retry_note:
        text += f"\n→ {esc(auto_retry_note)}"
    if link:
        text += f'\n<a href="{esc(link)}">기록 보기</a>'
    buttons = None
    if retry:
        repo, wf = retry
        data = f"r|{repo.split('/')[-1]}|{wf}"
        if len(data.encode()) <= 64:
            buttons = [[{"text": "🔁 지금 다시", "callback_data": data},
                        {"text": "🔕 오늘은 쉬기", "callback_data": "x|skip"}]]
    return _send(text, silent=False, buttons=buttons, agent=agent)


# ---------------------------------------------------------------- 승인
def _short_key(key: str) -> str:
    key = "".join(c for c in key if c.isalnum() or c in "-_.")
    return key if len(key) <= 40 else key[:28] + "-" + hashlib.sha1(key.encode()).hexdigest()[:8]


NO_CONTENT_WARN = "⚠️ 이 요청엔 확인할 시안이 안 붙었어요. 내용을 못 보셨으면 누르지 말고 Claude에게 알려 주세요."


def ask(agent: str, key: str, title: str, body: str = "", *, photo: str | None = None,
        buttons: list[tuple[str, str]] | None = None, checks: list[tuple[bool, str]] | None = None,
        on_choice: dict | None = None, repo: str | None = None, files: list | None = None,
        attach_from: str | None = None, confirm: bool = False,
        snooze: dict | None = None) -> str:
    """승인 요청 (소리 남). key 는 이 요청의 고유 이름 (예: 'pl-2026-11-25').
    on_choice = {"workflow": "upload.yml", "inputs": {...}} 을 주면, 버튼을 누를 때
    비서실이 그 워크플로를 바로 실행합니다 (inputs 에 choice 가 함께 들어감).

    ★ 규칙 (Jacob): 승인 요청엔 판단할 '실제 내용(시안)'이 꼭 같이 가야 해요.
      · 직전에 send(...)로 보낸 사진·영상·음악·파일은 자동으로 이 요청의 시안이 돼요.
      · files=[경로 또는 (경로, 설명)] → PDF·사진 등을 카드 바로 위에 보내고 시안으로 묶어요.
      · attach_from='예전 key' → 그 요청의 시안을 다시 붙여요 (예: '올리셨나요?' 확인).
      · confirm=True → Jacob 이 직접 한 일을 확인만 하는 질문 (그래도 시안이 있으면 붙여요).
      · snooze={"later": 24} → 그 버튼을 누르면 N시간 뒤 같은 카드(시안 포함)를 한 번 다시 보냄.
        자기 워크플로가 '나중에'를 따로 처리하는 곳(KDP)은 넣지 마세요 (중복 알림).
      시안이 하나도 없으면 카드에 ⚠️ 경고가 붙고 비서실 방에 기록돼요.
    돌려주는 값: 실제로 쓴 key."""
    key = _short_key(key)
    buttons = buttons or APPROVE_BUTTONS
    for f in files or []:
        path, cap = (f, "") if isinstance(f, str) else (f[0], f[1])
        ext = os.path.splitext(path)[1].lower()
        method, field = (("sendPhoto", "photo") if ext in (".png", ".jpg", ".jpeg") else
                         ("sendVideo", "video") if ext in (".mp4", ".mov") else
                         ("sendAudio", "audio") if ext in (".mp3", ".m4a", ".wav") else ("sendDocument", "document"))
        try:
            send(agent, method, {"caption": cap[:1000], "disable_notification": "true"}, file=(field, path), timeout=300)
        except Exception as e:  # noqa: BLE001
            print(f"(시안 보내기 실패 {path}: {e})")
    attach = _MEDIA[-20:]  # KDP: 사진 앨범 10 + 내용 목록 + PDF 2
    _MEDIA.clear()
    prev_photo = None
    if attach_from:
        prev, _ = state_get(f"pending/{_short_key(attach_from)}")
        if not prev:
            prev = (state_get("asked_log", {})[0] or {}).get(_short_key(attach_from))
        if prev:
            attach = (prev.get("attach") or []) + attach
            prev_photo = prev.get("photo_id")
            for a in prev.get("attach") or []:
                try:
                    tg("copyMessage", {**route(agent), "from_chat_id": a["chat"], "message_id": a["mid"],
                                       "disable_notification": "true"})
                except RuntimeError as e:
                    print(f"(예전 시안 다시 보내기 실패: {e})")
    has_content = bool(attach or photo or prev_photo)
    text = f"{_tag(agent)} · ✋ <b>{'확인' if confirm else '승인 필요'}</b>\n<b>{esc(title)}</b>"
    if body:
        text += f"\n{esc(body)}"
    if checks:
        text += "\n" + "  ".join(("✓ " if ok else "✗ ") + esc(label) for ok, label in checks)
        if not all(ok for ok, _ in checks):
            text += "\n⚠️ 확인 안 된 항목이 있어요"
    if has_content and not confirm:
        text += "\n👆 위 시안을 보고 눌러 주세요"
    if not has_content and not confirm:
        text += "\n\n" + NO_CONTENT_WARN
        print(f"[경고] 시안 없는 승인 요청: {agent} {key}")
    kb = [[{"text": label, "callback_data": f"a|{key}|{choice}"} for label, choice in buttons]]
    if prev_photo and not photo:
        try:
            msg = send(agent, "sendPhoto", {"photo": prev_photo, "caption": text[:1000], "parse_mode": "HTML",
                                            "reply_markup": {"inline_keyboard": kb}})["result"]
        except RuntimeError:
            msg = _send(text, silent=False, buttons=kb, agent=agent)
    else:
        msg = _send(text, silent=False, buttons=kb, photo=photo, agent=agent)
    photo_id = ((msg or {}).get("photo") or [{}])[-1].get("file_id") or prev_photo
    item = {
        "body": body[:900], "attach": attach, "photo_id": photo_id,
        "key": key, "agent": agent, "title": title, "asked": time.time(),
        "message_id": (msg or {}).get("message_id"), "reminded": False,
        "buttons": buttons, "on_choice": on_choice, "snooze": snooze or {},
        "repo": repo or os.environ.get("GITHUB_REPOSITORY", ""),
    }
    register_pending(item)
    _remember_ask(item)
    listen_now(15)
    return key


def _remember_ask(item: dict) -> None:
    """승인 후에도 시안을 다시 쓸 수 있게 (attach_from) 최근 60일 기록."""
    if not (os.environ.get("HUB_TOKEN") or os.environ.get("GITHUB_TOKEN")):
        return
    for _ in range(3):
        log, sha = state_get("asked_log", {})
        log = {k: v for k, v in (log or {}).items() if time.time() - v.get("asked", 0) < 60 * 86400}
        log[item["key"]] = {k: item[k] for k in ("attach", "photo_id", "title", "agent", "asked")}
        if state_put("asked_log", log, sha, f"시안 기록: {item['key']}"):
            return


def listen_now(minutes: int = 15) -> None:
    """비서실 봇을 '듣기 모드'로 깨움 → 그동안 버튼을 누르자마자 바로 반응.
    워크플로에 permissions: actions: write 가 있어야 해요 (없으면 5분마다 확인하는 방식으로 처리)."""
    code, j = _gh("POST", f"/repos/{HUB_REPO}/actions/workflows/secretary.yml/dispatches",
                  {"ref": HUB_BRANCH, "inputs": {"listen": str(minutes)}})
    if code != 204:
        print(f"(비서실 듣기 모드를 켜지 못함 {code}: 버튼은 5분 안에 처리돼요)")


# ---------------------------------------------------------------- 비서실 저장소 (상태 파일)
def _gh(method: str, path: str, body: dict | None = None, token: str | None = None):
    token = token if token is not None else (os.environ.get("HUB_TOKEN") or os.environ.get("GITHUB_TOKEN") or "")
    req = urllib.request.Request(f"https://api.github.com{path}", method=method,
                                 data=json.dumps(body).encode() if body is not None else None,
                                 headers={"Accept": "application/vnd.github+json",
                                          "User-Agent": "secretary-bot",
                                          **({"Authorization": f"Bearer {token}"} if token else {})})
    try:
        with urllib.request.urlopen(req, timeout=30) as r:
            raw = r.read()
            return r.status, (json.loads(raw) if raw else {})
    except urllib.error.HTTPError as e:
        try:
            return e.code, json.loads(e.read() or b"{}")
        except ValueError:
            return e.code, {}


def state_get(name: str, default=None):
    """hub/state/<name>.json 읽기 → (데이터, sha)."""
    code, j = _gh("GET", f"/repos/{HUB_REPO}/contents/hub/state/{name}.json?ref={HUB_BRANCH}")
    if code != 200:
        return default, None
    return json.loads(base64.b64decode(j["content"]).decode()), j["sha"]


def state_put(name: str, data, sha: str | None = None, message: str | None = None) -> bool:
    """기록 저장. 다른 에이전트와 동시에 저장하다 부딪히면(409) 최신 상태로 3번까지 다시 시도."""
    body = {"message": message or f"비서실 기록: {name}", "branch": HUB_BRANCH,
            "content": base64.b64encode(json.dumps(data, ensure_ascii=False, indent=1).encode()).decode()}
    for attempt in range(4):
        if sha:
            body["sha"] = sha
        code, j = _gh("PUT", f"/repos/{HUB_REPO}/contents/hub/state/{name}.json", body)
        if code in (200, 201):
            return True
        if code in (409, 422) and attempt < 3:
            time.sleep(2 + attempt * 3)
            _, sha = state_get(name)
            continue
        break
    print(f"(비서실 기록 실패 {name}: {code} {str(j)[:200]})")
    return False


def state_delete(name: str, sha: str) -> bool:
    code, _ = _gh("DELETE", f"/repos/{HUB_REPO}/contents/hub/state/{name}.json",
                  {"message": f"비서실 정리: {name}", "sha": sha, "branch": HUB_BRANCH})
    return code == 200


def close_pending(prefix: str = "", keys: list | None = None, keep: str | None = None) -> list:
    """지난 승인 카드 정리: 승인 대기 목록에서 빼고, 텔레그램 카드의 버튼을 지워요 (새 메시지는 안 보냄).
    prefix 로 시작하는 것 또는 keys 에 든 것 (keep 은 남김). 정리한 이름 목록을 돌려줘요."""
    code, j = _gh("GET", f"/repos/{HUB_REPO}/contents/hub/state/pending?ref={HUB_BRANCH}")
    if code != 200 or not isinstance(j, list):
        return []
    done = []
    for f in j:
        name = f["name"][:-5] if f["name"].endswith(".json") else None
        if not name or name == keep or not ((prefix and name.startswith(prefix)) or name in (keys or [])):
            continue
        item, sha = state_get(f"pending/{name}")
        if item and item.get("message_id"):
            try:
                tg("editMessageReplyMarkup", {**{"chat_id": route(item.get("agent", "hub"))["chat_id"]},
                                              "message_id": item["message_id"],
                                              "reply_markup": {"inline_keyboard": []}})
            except RuntimeError as e:
                print(f"(버튼 지우기 실패 {name}: {e})")
        if sha and state_delete(f"pending/{name}", sha):
            done.append(name)
    print("지난 카드 정리:", done or "없음")
    return done


def register_pending(item: dict) -> None:
    """승인 대기 목록에 올림 (24시간 리마인드·'⏳ 승인 대기' 버튼용). 실패해도 승인 버튼은 그대로 작동."""
    if not (os.environ.get("HUB_TOKEN") or os.environ.get("GITHUB_TOKEN")):
        print("(GITHUB_TOKEN 이 없어 승인 대기 목록 등록은 건너뜀)")
        return
    # 같은 이름으로 새로 묻는 것 → 예전 답은 지워야 버튼이 다시 먹힘
    for _ in range(3):
        d, dsha = state_get("decisions", {})
        if not d or item["key"] not in d:
            break
        d.pop(item["key"])
        if state_put("decisions", d, dsha, f"새로 물음: {item['key']}"):
            break
    _, sha = state_get(f"pending/{item['key']}")
    state_put(f"pending/{item['key']}", item, sha, f"승인 요청: {item['title'][:40]}")


def decision(key: str):
    """버튼 결과: None(아직 안 누름) / 'approve' / 'redo' / 'drop' / ..."""
    data, _ = state_get("decisions", {})
    d = (data or {}).get(_short_key(key))
    return d["choice"] if d else None


def wait_decision(key: str, minutes: int = 20, every: int = 60):
    """워크플로 안에서 잠깐 기다릴 때 (기본 20분). 보통은 on_choice 로 다음 단계를 실행하는 쪽이 무료 시간을 덜 씀."""
    end = time.time() + minutes * 60
    while time.time() < end:
        d = decision(key)
        if d:
            return d
        time.sleep(every)
    return None


# ---------------------------------------------------------------- 업로드 전 자동 검사
def preflight(meta: dict) -> list[tuple[bool, str]]:
    """유튜브 업로드 정보 점검 → 승인 카드에 ✓/✗ 로 표시.
    meta: title, description, ai(bool), captions(파일 경로 또는 목록), thumbnail(경로), made_for_kids(bool)"""
    title = meta.get("title", "")
    caps = meta.get("captions") or []
    caps = [caps] if isinstance(caps, str) else caps
    thumb = meta.get("thumbnail")
    return [
        (meta.get("ai") is True, "AI 표시"),
        (bool(title) and title.isascii() and len(title) <= 100, "영어 제목"),
        (bool(caps) and all(os.path.exists(c) for c in caps), "자막"),
        (bool(thumb) and os.path.exists(thumb), "썸네일"),
        (meta.get("made_for_kids") is False, "아동용 아님 표시"),
        (len(meta.get("description", "")) >= 100, "설명 100자+"),
    ]


def resend_ask(item: dict, header: str) -> dict | None:
    """승인 요청을 '시안'(처음 함께 보낸 사진·영상·음악)과 함께 다시 보냄. 새 메시지 정보를 돌려줌."""
    agent = item.get("agent", "hub")
    dest = route(agent)
    for a in item.get("attach") or []:
        try:
            tg("copyMessage", {**dest, "from_chat_id": a["chat"], "message_id": a["mid"],
                               "disable_notification": "true"})
        except RuntimeError as e:
            print(f"(시안 다시 보내기 실패 {a}: {e})")
    btns = item.get("buttons") or APPROVE_BUTTONS
    kb = [[{"text": lab, "callback_data": f"a|{item['key']}|{ch}"} for lab, ch in btns]]
    text = f"{header}\n{_tag(agent)} · ✋ <b>{esc(item['title'])}</b>"
    if item.get("body"):
        text += f"\n{esc(item['body'])}"
    if not item.get("attach") and not item.get("photo_id"):
        text += "\n<i>(이 요청엔 따로 보낸 시안이 없어요)</i>"
    if item.get("photo_id"):
        try:
            return send(agent, "sendPhoto", {"photo": item["photo_id"], "caption": text[:1000], "parse_mode": "HTML",
                                             "reply_markup": {"inline_keyboard": kb}})["result"]
        except RuntimeError as e:
            print(f"(사진 다시 보내기 실패, 글로: {e})")
    return _send(text, silent=False, buttons=kb, agent=agent)
