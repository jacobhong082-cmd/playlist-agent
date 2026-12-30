"""완성본 자동 검수: 제작이 끝난 뒤, Jacob 최종 승인 카드를 보내기 전에 실행합니다 (Jacob 12/30).
사용: python music/qc.py <완성본 폴더> [회차.json]
막는 문제(errors)가 하나라도 있으면 승인 버튼을 보내지 않습니다. 주의(warnings)는 승인 카드에 함께 보여 줍니다.
AI를 쓰지 않아 비용이 들지 않습니다. 화면의 어색함이나 음악의 좋고 나쁨은 판단하지 못하므로 최종 승인은 Jacob이 합니다."""
from __future__ import annotations

import json
import os
import re
import subprocess
import sys
from pathlib import Path


def ff(args):
    return subprocess.run(["ffmpeg", "-hide_banner", "-nostats", "-progress", "pipe:1", *args, "-f", "null", "-"],
                          capture_output=True, text=True)


def played(r) -> float:
    """실제로 끝까지 읽은 시간(초). 잘린 파일은 ffmpeg가 오류 없이 끝나기도 해서 시간으로 확인."""
    t = re.findall(r"out_time_us=(\d+)", r.stdout)
    return int(t[-1]) / 1e6 if t else 0.0


def ts(sec):
    sec = int(sec)
    return f"{sec // 3600}:{sec % 3600 // 60:02d}:{sec % 60:02d}"


def check(out: Path, ep_path: Path | None = None) -> dict:
    err, warn, ok = [], [], []

    def test(good, name, problem, hard=True):
        (ok if good else err if hard else warn).append(name if good else problem)

    meta = json.loads((out / "meta.json").read_text())
    video, thumb = out / "video.mp4", out / "thumb.jpg"

    # 1) 파일과 길이
    p = subprocess.run(["ffprobe", "-v", "error", "-show_entries",
                        "format=duration:stream=codec_type,width,height,duration", "-of", "json", str(video)],
                       capture_output=True, text=True)
    info = json.loads(p.stdout or "{}")
    st = info.get("streams", [])
    v = next((s for s in st if s["codec_type"] == "video"), None)
    a = next((s for s in st if s["codec_type"] == "audio"), None)
    test(bool(v and a), "영상·소리 있음", "영상이나 소리가 빠졌어요")
    if not (v and a):
        return {"pass": False, "errors": err, "warnings": warn, "ok": ok}
    dur = float(info["format"]["duration"])
    test(v["width"] >= 1920 and v["height"] >= 1080, "화질 1080p 이상", f"화질이 낮아요 ({v['width']}x{v['height']})")
    test(abs(dur - meta["duration"]) <= 5, "길이 맞음", f"길이가 계획과 달라요 (계획 {ts(meta['duration'])}, 실제 {ts(dur)})")
    vd, ad = float(v.get("duration") or dur), float(a.get("duration") or dur)
    test(abs(vd - ad) <= 5, "영상·소리 길이 같음", f"영상({ts(vd)})과 소리({ts(ad)}) 길이가 달라요")

    # 2) 소리: 끊김(3초 넘는 무음)과 전체 음량. 처음·끝의 서서히 커지고 작아지는 구간은 뺌
    r = ff(["-i", str(video), "-vn", "-af", "silencedetect=n=-50dB:d=3,ebur128=peak=true"])
    test(r.returncode == 0 and played(r) >= dur - 5, "소리 끝까지 재생됨", "소리를 끝까지 읽지 못했어요 (파일 손상 가능)")
    starts = [float(x) for x in re.findall(r"silence_start: (-?[\d.]+)", r.stderr)]
    gaps = [s for s in starts if 5 < s < dur - 12]
    test(not gaps, "음악 끊김 없음", "음악이 끊겨요: " + ", ".join(ts(s) for s in gaps[:5]))
    tail = r.stderr[r.stderr.rfind("Summary:"):]
    i = re.search(r"I:\s+(-?[\d.]+) LUFS", tail)
    test(bool(i) and -21 <= float(i[1]) <= -13, "음량 적당함",
         f"전체 음량이 평소와 달라요 ({i[1] if i else '측정 실패'} LUFS)", hard=False)

    # 3) 화면: 2초 넘게 완전히 까만 구간 (핵심 프레임만 읽어 빠르게)
    r = ff(["-skip_frame", "nokey", "-i", str(video), "-an", "-vf", "scale=320:-2,blackdetect=d=2:pix_th=0.03:pic_th=0.998"])
    test(r.returncode == 0 and played(r) >= dur - 15, "화면 끝까지 재생됨", "화면을 끝까지 읽지 못했어요 (파일 손상 가능)")
    black = [float(x) for x in re.findall(r"black_start:([\d.]+)", r.stderr)]
    black = [b for b in black if 5 < b < dur - 12]
    test(not black, "까만 화면 없음", "화면이 까맣게 나와요: " + ", ".join(ts(b) for b in black[:5]))

    # 4) 곡과 챕터
    test(not meta.get("missing"), "빠진 곡 없음", f"빠진 곡이 있어요: {', '.join(meta.get('missing') or [])}")
    names = [t["title"] for t in meta["tracks"]]
    test(len(names) == len(set(names)), "곡 제목 중복 없음", "같은 곡 제목이 두 번 나와요", hard=False)
    pos = [t["start"] for t in meta["tracks"]]
    test(pos and pos[0] == 0 and all(y - x >= 10 for x, y in zip(pos, pos[1:])), "챕터 정상", "챕터 시간이 이상해요")

    # 5) 제목·설명·썸네일·설정
    d = meta["description"]
    test(0 < len(meta["title"]) <= 100, "제목 길이", f"제목이 {len(meta['title'])}자예요 (최대 100자)")
    test(len(d.encode()) <= 4900 and "<" not in d and ">" not in d, "설명 형식", "설명이 너무 길거나 쓸 수 없는 기호가 있어요")
    test("AI" in d, "설명에 AI 안내", "설명에 AI 사용 안내가 없어요")
    test(meta.get("ai") is True and meta.get("made_for_kids") is False, "AI 표시·시청자 설정", "AI 표시나 아동용 설정이 잘못됐어요")
    good = False
    if thumb.exists():
        from PIL import Image
        w, h = Image.open(thumb).size
        good = w >= 1280 and h >= 720 and thumb.stat().st_size <= 2_000_000
    test(good, "썸네일", "썸네일이 없거나 크기가 맞지 않아요")

    # 6) 예전 회차와 겹치는 것
    if ep_path and Path(ep_path).exists():
        me = json.loads(Path(ep_path).read_text())
        olds = [json.loads(p.read_text()) for p in Path(ep_path).parent.glob("ep*.json") if p.stem != me["id"]]
        test(meta["title"].strip() not in {e["title"].strip() for e in olds}, "새 제목", "예전 회차와 제목이 같아요")
        mine = {s.get("clip") for s in me["songs"] if s.get("clip")} | ({me["thumb_clip"]} if me.get("thumb_clip") else set())
        seen = {s.get("clip") for e in olds for s in e["songs"]} | {e.get("thumb_clip") for e in olds}
        test(not (mine & seen), "새 장면만 사용", f"예전에 쓴 장면이 {len(mine & seen)}개 있어요", hard=False)
    return {"pass": not err, "errors": err, "warnings": warn, "ok": ok}


if __name__ == "__main__":
    folder = Path(sys.argv[1])
    try:
        res = check(folder, Path(sys.argv[2]) if len(sys.argv) > 2 else None)
    except Exception as e:  # noqa: BLE001  검수 자체가 실패하면 통과로 보지 않음
        res = {"pass": False, "errors": [f"검수를 끝내지 못했어요: {type(e).__name__}: {e}"[:300]], "warnings": [], "ok": []}
    mp = folder / "meta.json"
    if mp.exists():
        m = json.loads(mp.read_text())
        m["qc"] = res
        mp.write_text(json.dumps(m, ensure_ascii=False, indent=1))
    print(json.dumps(res, ensure_ascii=False, indent=1))
    if os.environ.get("GITHUB_OUTPUT"):
        with open(os.environ["GITHUB_OUTPUT"], "a") as f:
            f.write(f"pass={'true' if res['pass'] else 'false'}\n")
