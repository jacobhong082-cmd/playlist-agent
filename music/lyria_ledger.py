"""Gemini(Lyria) 선불 잔액 추정 장부. 브랜치 lyria-ledger 의 ledger.json.
AI Studio 잔액은 API로 읽을 수 없어서, 충전액에서 쓴 만큼 빼서 추정한다 (Jacob 1/2 규칙: 쓰고 남은 금액 알려주기).
사용:
  python music/lyria_ledger.py add <설명> <곡수>        # Lyria 곡 작곡분 빼기 (곡당 krw_per_song)
  python music/lyria_ledger.py spend <설명> <원>        # 다른 사용(그림 등) 빼기
  python music/lyria_ledger.py topup <원> [실제잔액]     # 충전 (실제 잔액을 알면 그 값으로 맞춤)
  python music/lyria_ledger.py show                      # JSON 출력
"""
import json, subprocess, sys, time

BR = "lyria-ledger"


def _git(*a, check=True):
    return subprocess.run(["git", *a], capture_output=True, text=True, check=check)


def load():
    if _git("fetch", "-q", "origin", BR, check=False).returncode == 0:
        r = _git("show", f"origin/{BR}:ledger.json", check=False)
        if r.returncode == 0:
            return json.loads(r.stdout)
    return {"balance_krw": 0, "krw_per_song": 116, "entries": []}


def save(d, msg):
    import os, tempfile
    tmp = tempfile.mkdtemp()
    _git("config", "user.name", "playlist-bot", check=False)
    _git("config", "user.email", "actions@users.noreply.github.com", check=False)
    for _ in range(5):
        if _git("fetch", "-q", "origin", BR, check=False).returncode == 0:
            _git("worktree", "add", "-q", "-f", tmp, f"origin/{BR}")
        else:
            _git("worktree", "add", "-q", "-f", "--detach", tmp)
            subprocess.run(["git", "-C", tmp, "rm", "-rqf", "."], capture_output=True)
        open(os.path.join(tmp, "ledger.json"), "w").write(json.dumps(d, ensure_ascii=False, indent=1) + "\n")
        subprocess.run(["git", "-C", tmp, "add", "ledger.json"], check=True)
        subprocess.run(["git", "-C", tmp, "commit", "-qm", msg], check=True)
        if subprocess.run(["git", "-C", tmp, "push", "-q", "origin", f"HEAD:refs/heads/{BR}"]).returncode == 0:
            _git("worktree", "remove", "-f", tmp, check=False)
            return
        _git("worktree", "remove", "-f", tmp, check=False)
        d = _reapply(d)
        time.sleep(5)
    raise SystemExit("ledger push failed")


def _reapply(d):
    # 동시에 다른 작업이 먼저 썼으면 최신 장부에 마지막 항목만 다시 적용
    last = d["entries"][-1]
    cur = load()
    cur["balance_krw"] -= last["krw"]
    cur["entries"].append(last)
    return cur


def main():
    cmd = sys.argv[1]
    d = load()
    now = time.strftime("%Y-%m-%d %H:%M UTC", time.gmtime())
    if cmd == "add":
        what, n = sys.argv[2], int(sys.argv[3])
        if n <= 0:
            print(json.dumps(d, ensure_ascii=False)); return
        krw = n * d["krw_per_song"]
        d["balance_krw"] -= krw
        d["entries"].append({"at": now, "what": what, "songs": n, "krw": krw, "after": d["balance_krw"]})
        save(d, f"ledger: {what} -{krw}")
    elif cmd == "spend":
        what, krw = sys.argv[2], int(sys.argv[3])
        d["balance_krw"] -= krw
        d["entries"].append({"at": now, "what": what, "krw": krw, "after": d["balance_krw"]})
        save(d, f"ledger: {what} -{krw}")
    elif cmd == "topup":
        krw = int(sys.argv[2])
        d["balance_krw"] = int(sys.argv[3]) if len(sys.argv) > 3 else d["balance_krw"] + krw
        d["entries"].append({"at": now, "what": "충전", "krw": -krw, "after": d["balance_krw"]})
        save(d, f"ledger: topup {krw}")
    print(json.dumps({k: d[k] for k in ("balance_krw", "krw_per_song")} | {"last": d["entries"][-1:]}, ensure_ascii=False))


if __name__ == "__main__":
    main()
