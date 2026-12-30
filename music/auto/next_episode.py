"""다음 회차 파일(music/episodes/epNN.json)을 자동으로 만듭니다. AI 호출 없음(무료).
- 장르: music/auto/schedule.json 기간표 (예: 11/25~12/25 크리스마스, 그 외 밤 재즈)
- 주제: music/auto/themes.json 에서 그 장르 주제를 차례로
- 길이: 금요일(schedule.json long_weekdays)은 약 3시간(36곡), 나머지는 약 1시간(19곡)
- 곡 제목: 주제 제목 + 장르 공용 제목 중 예전 회차에 안 쓴 것부터
- 장면: music/auto/clips.json 의 점검된 장면 중 덜 쓴 것부터 (한 회차 안에서 겹치지 않게)
사용: python music/auto/next_episode.py   → 만든 회차 이름(ep02 등)을 출력"""
import datetime as dt
import json
import sys, re
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
EPS = ROOT / "music" / "episodes"
AUTO = ROOT / "music" / "auto"

STYLES = [  # (악기 구성, bpm, 조성) — 마지막 곡은 항상 가장 느린 곡
    ("slow jazz piano ballad, solo felt piano with soft upright bass", 68, "F major"),
    ("mellow jazz guitar trio, clean hollow-body guitar, brushed snare, walking bass", 76, "G major"),
    ("muted trumpet ballad, harmon mute trumpet, rhodes chords, soft bass", 64, "C minor"),
    ("vibraphone and piano duet, gentle cymbal swells, intimate lounge", 70, "Ab major"),
    ("neo soul rhodes groove, warm bass, laid back lazy drums, soft guitar licks", 80, "E minor"),
    ("lofi jazz hop, dusty piano chords, vinyl crackle, soft boom bap drums", 78, "D minor"),
    ("solo nylon guitar jazz ballad, soft room ambience", 62, "A major"),
    ("tenor saxophone with piano trio, slow swing ballad, smoky bar", 66, "Eb major"),
    ("slow bossa nova jazz, nylon guitar, light shaker, upright bass, soft flute", 74, "D major"),
    ("warm rhodes and cello duet, slow and tender", 60, "Bb major"),
    ("clarinet ballad with soft piano and upright bass, warm and woody", 65, "G minor"),
    ("ambient jazz, soft piano motifs, bowed bass, gentle brushes, lots of space", 58, "Gb major"),
    ("jazz piano trio, medium slow swing, gentle ride cymbal", 72, "C major"),
    ("upright bass and brushed drums duo with soft piano, walking bass melody", 70, "B minor"),
    ("flugelhorn ballad, piano comping, soft bass", 63, "F minor"),
    ("chill jazz guitar and rhodes, steady soft groove, nostalgic", 76, "A minor"),
    ("soft hammond organ trio, gentle swing, warm and mellow", 68, "Bb minor"),
    ("soft solo piano, sparse and calm, gentle sustain pedal", 56, "E major"),
    ("slowest lullaby jazz ballad, piano and soft bass, fading calm ending", 54, "Db major"),
]
XMAS_STYLES = [  # 크리스마스: 실제 캐럴 멜로디는 쓰지 않고 '분위기'만 (저작권 신고 방지)
    ("christmas jazz piano trio, soft sleigh bells, brushed snare, warm upright bass, cozy and festive", 76, "F major"),
    ("celesta and piano lullaby, gentle music box feel, soft strings, wintry", 66, "C major"),
    ("christmas swing, muted trumpet, walking bass, brushed drums, warm and cheerful", 92, "Bb major"),
    ("vibraphone and rhodes, soft jingle bells, snowy evening, mellow", 72, "G major"),
    ("warm acoustic guitar and glockenspiel, fireside folk jazz, gentle", 70, "D major"),
    ("tenor saxophone christmas ballad, piano comping, soft bass, candlelight", 64, "Eb major"),
    ("christmas bossa nova, nylon guitar, light shaker, soft flute, sleigh bells", 80, "A major"),
    ("solo felt piano, slow and tender, winter night, soft sustain", 60, "Ab major"),
    ("lofi christmas jazz hop, dusty piano, vinyl crackle, soft bells, gentle drums", 78, "E minor"),
    ("clarinet and celesta waltz, light strings, snowfall, sweet and calm", 84, "F major"),
    ("jazz guitar trio, chord melody, brushed snare, cozy cafe at christmas", 74, "C major"),
    ("flugelhorn and piano, warm holiday ballad, soft bass", 62, "Db major"),
    ("hammond organ and bells, gentle swing, warm winter cheer", 88, "G major"),
    ("strings and harp, soft piano, silent snowy night, peaceful", 58, "D major"),
    ("vibraphone bossa, soft rhodes, gentle percussion, festive morning", 82, "Bb major"),
    ("upright bass and piano duo, sparse and warm, fireplace crackle feel", 66, "E major"),
    ("cello and piano, tender winter melody, soft and slow", 56, "A minor"),
    ("soft music box and piano, sleepy christmas lullaby", 60, "C major"),
    ("slowest christmas lullaby, solo piano and soft strings, peaceful ending", 52, "F major"),
]
CAFE_STYLES = [  # 카페: 보사노바·어쿠스틱·아침 재즈 (인기곡 커버 금지, 전부 새 곡)
    ("bossa nova, nylon guitar, soft brushed drums, upright bass, light flute, sunny cafe morning", 84, "D major"),
    ("smooth jazz piano trio, bright and warm, gentle swing, coffee shop", 92, "F major"),
    ("acoustic guitar duo, fingerstyle, warm and calm, cafe background", 78, "G major"),
    ("bossa nova with soft rhodes and vibraphone, light shaker, relaxed", 80, "A major"),
    ("happy jazz piano, walking bass, brushed snare, cheerful morning", 100, "C major"),
    ("slow bossa ballad, nylon guitar and soft piano, gentle and cozy", 70, "E minor"),
    ("acoustic cafe pop instrumental, soft guitar, light piano, cajon", 88, "D major"),
    ("jazz guitar and piano, medium swing, warm coffee shop ambience", 96, "Bb major"),
    ("samba jazz, soft percussion, nylon guitar, clarinet melody", 104, "G major"),
    ("solo piano, light and airy, morning sunlight", 72, "Eb major"),
    ("bossa nova, muted trumpet melody, soft guitar, light drums", 82, "F major"),
    ("acoustic guitar and cello, calm and woody, quiet bookstore", 66, "A minor"),
    ("vibraphone jazz quartet, gentle groove, bright and relaxed", 90, "C major"),
    ("soft jazz waltz, piano and upright bass, light brushes", 76, "Ab major"),
    ("bossa nova with soft saxophone, nylon guitar, easy groove", 86, "Bb major"),
    ("acoustic folk jazz, guitar and soft piano, warm and gentle", 74, "E major"),
    ("rainy day jazz piano, slow and cozy, soft bass", 64, "Db major"),
    ("light jazz piano and acoustic guitar duet, calm afternoon", 70, "G major"),
    ("slowest bossa nova lullaby, soft guitar and piano, calm ending", 60, "F major"),
]
XMAS_UPBEAT = [  # 밝고 신나는 크리스마스 스윙 (진짜 캐럴 멜로디 없이)
    ("upbeat christmas big band swing, bright brass, sleigh bells, walking bass, joyful and festive", 132, "Bb major"),
    ("cheerful christmas jazz piano trio, bouncy swing, jingle bells, playful", 120, "F major"),
    ("festive gypsy jazz, fast acoustic guitar, violin, sleigh bells, merry", 140, "G major"),
    ("happy christmas boogie woogie piano, upright bass, snappy drums", 126, "C major"),
    ("upbeat christmas bossa, bright flute, shaker, jingle bells, sunny winter", 112, "D major"),
    ("swinging hammond organ christmas groove, handclaps, sleigh bells, warm and fun", 116, "Eb major"),
]
GENRE_UPBEAT = {"xmas": XMAS_UPBEAT}
GENRE_STYLES = {"night": STYLES, "xmas": XMAS_STYLES, "cafe": CAFE_STYLES}
GENRE_TAGS = {  # 검색 보조용 태그 (유튜브: 비중 작음, 철자 실수 검색에 도움) + 설명 끝 해시태그 3개
    "night": (["seoul night jazz", "late night jazz", "jazz for sleep", "relaxing jazz", "jazz piano", "night city jazz",
               "han river", "seoul", "korea night", "study music", "smooth jazz", "jazz playlist"],
              ["SeoulJazz", "NightJazz", "RelaxingJazz"]),
    "xmas": (["christmas jazz", "christmas coffee shop", "cozy christmas", "christmas music instrumental",
              "christmas cafe ambience", "winter jazz", "fireplace jazz", "relaxing christmas music", "jazz playlist"],
             ["ChristmasJazz", "CozyChristmas", "CoffeeShopJazz"]),
    "cafe": (["coffee shop jazz", "cafe music", "bossa nova", "morning jazz", "cozy coffee shop", "study music",
              "work music", "relaxing jazz", "jazz playlist", "seoul cafe"],
             ["CafeMusic", "BossaNova", "CoffeeShopJazz"]),
}
SAFE = "instrumental, no vocals, steady volume, no sudden drops"


def slug(n, i, title):
    return f"{n}_{i:02d}_" + re.sub(r"[^a-z0-9]+", "_", title.lower()).strip("_")


def fit_title(t, limit=100):
    """유튜브 제목 100자 제한: 넘으면 끝의 '& Relax', ', Study' 같은 꼬리부터 줄입니다."""
    while len(t) > limit:
        cut = max(t.rfind(" & "), t.rfind(", "))
        if cut <= t.find(" | "):
            break
        t = t[:cut]
    if len(t) > limit and " for " in t:
        t = t[:t.rfind(" for ")]
    return t[:limit].rstrip()


SEASONAL = {"xmas"}  # 주제가 몇 개 안 되는 시즌 장르: 한 바퀴 돌면 더 만들지 않음


def kst_today():
    return (dt.datetime.utcnow() + dt.timedelta(hours=9)).date()


def genre_for(day, sched):
    md = day.strftime("%m-%d")
    for p in sched.get("periods", []):
        if p["from"] <= md <= p["to"]:
            return p["genre"]
    d = sched.get("default", "night")
    if isinstance(d, list):  # 번갈아: 주(week) 단위로 장르를 바꿔서, 같은 주의 화(1시간)·금(3시간)은 같은 장르
        return d[day.isocalendar()[1] % len(d)]
    return d


def main():
    nums = sorted(int(p.stem[2:]) for p in EPS.glob("ep[0-9]*.json"))
    num = (nums[-1] if nums else 0) + 1
    ep_id = f"ep{num:02d}"
    old = [json.load(open(p)) for p in sorted(EPS.glob("ep*.json"))]
    data = json.load(open(AUTO / "themes.json"))
    sched = json.load(open(AUTO / "schedule.json"))
    day = kst_today()
    genre = genre_for(day, sched)
    if genre == "off":  # 쉬는 기간 → 회차를 만들지 않음 (빈 줄 출력 → 워크플로가 건너뜀)
        print("")
        return
    themes = [t for t in data["themes"] if t.get("genre", "night") == genre] or data["themes"]
    uses = Counter(e.get("theme") for e in old)
    if genre in SEASONAL and all(uses[t["key"]] for t in themes):  # 시즌 주제를 다 썼으면 같은 영상 반복 대신 쉼 (12/9 ep06 = ep02 반복)
        print("")
        return
    long = day.weekday() in sched.get("long_weekdays", [4])
    n_songs, sec = (64, 170) if long else (21, 170)  # Lyria 곡은 평균 약 2분 50초 → 3시간 = 64곡, 1시간 = 21곡 (12/23)

    pool = json.load(open(AUTO / "clips.json"))["clips"]  # {tag: [clip ids]}
    used = Counter(s.get("clip") for e in old for s in e["songs"])
    # 예전 회차에 한 번이라도 쓴 장면·썸네일은 다시 안 씀 (Jacob 12/25 "사용했던 썸네일과 이미지는 중복으로 쓰지 않게 해줘")
    old_clips = set(used) | {e.get("thumb_clip") for e in old}
    pool = {t: [c for c in v if c not in old_clips] for t, v in pool.items()}
    need = max(6, n_songs // 4)  # 1시간 6개, 3시간 16개 이상
    cap = 18 if long else 8      # 한 회차가 쓰는 장면 수 상한: 3시간짜리 한 편이 남은 장면을 다 써 버리지 않게 (12/30)

    def fresh_of(t):
        return {c for g in t["tags"] for c in pool.get(g, [])}

    # 가장 덜 쓴 주제부터, 새 장면이 충분한 주제를 고름 (한 주제의 장면이 모자라도 다음 주제로 넘어감)
    order = sorted(themes, key=lambda t: (uses[t["key"]], themes.index(t)))
    th = next((t for t in order if len(fresh_of(t)) >= need), None)
    if th is None:
        best = max(order, key=lambda t: len(fresh_of(t)))
        n = len(fresh_of(best))
        Path("skip_reason.txt").write_text(
            f"아직 안 쓴 장면이 충분한 주제가 없어서 이번 회차는 건너뛰었어요 "
            f"(가장 많은 {best['key']} 주제도 {n}개, 최소 {need}개 필요). 새 장면을 추가해야 해요.")
        print(f"not enough fresh clips: {n}/{need}", file=sys.stderr)
        print("")
        return
    chosen, i = [], 0  # 주제의 장면 종류를 돌아가며 cap 개까지만 고름
    while len(chosen) < cap and any(set(pool.get(g, [])) - set(chosen) for g in th["tags"]):
        c = next((c for c in pool.get(th["tags"][i % len(th["tags"])], []) if c not in chosen), None)
        if c:
            chosen.append(c)
        i += 1
    pool = {t: [c for c in v if c in chosen] for t, v in pool.items()}

    styles = GENRE_STYLES.get(genre, STYLES)
    body = styles[:-1]
    up = GENRE_UPBEAT.get(genre)
    if up:  # 잔잔한 곡 2 : 밝은 스윙 1 (Jacob 12/4), 첫 곡과 마지막 곡은 잔잔하게
        calm = [x for x in body if x[1] < 86]
        seq, ci, ui = [], 0, 0
        for i in range(n_songs - 1):
            if i % 3 == 2:
                seq.append(up[ui % len(up)]); ui += 1
            else:
                seq.append(calm[ci % len(calm)]); ci += 1
        seq.append(styles[-1])
    else:
        seq = [body[i % len(body)] for i in range(n_songs - 1)] + [styles[-1]]  # 마지막은 가장 느린 곡

    used_titles = {s["title"] for e in old for s in e["songs"]}
    cand = list(dict.fromkeys(th["titles"] + data.get("extra_titles", {}).get(genre, [])))
    titles = [t for t in cand if t not in used_titles]
    titles += [t for t in cand if t not in titles]
    k = 2
    while len(titles) < n_songs:  # 그래도 모자라면 번호를 붙여서
        titles += [f"{t} II" if k == 2 else f"{t} {k}" for t in cand][: n_songs - len(titles)]
        k += 1
    last = th["titles"][-1]  # 주제의 마지막 제목은 항상 마지막 곡으로
    titles = [t for t in titles if t != last][: n_songs - 1] + [last]

    taken = set()

    def pick(tag):
        for tags in ([tag], th["tags"]):
            cand = [c for t in tags for c in pool.get(t, []) if c not in taken]
            if cand:
                c = min(cand, key=lambda c: (used[c], cand.index(c)))
                taken.add(c)
                used[c] += 1
                return c
        if taken:  # 주제 장면을 다 썼으면 (3시간짜리) 같은 주제 장면을 다시 돌려 씀 — 다른 주제 장면은 안 섞음
            taken.clear()
            return pick(tag)
        return None

    songs = []
    for i, (title, (style, bpm, key)) in enumerate(zip(titles, seq), 1):
        songs.append({
            "slug": slug(ep_id, i, title), "title": title,
            "caption": f"{style}, {SAFE}, {th['mood']}",
            "lyrics": "[Instrumental]", "bpm": bpm, "keyscale": key, "instrumental": True,
            "clip": pick(th["tags"][(i - 1) % len(th["tags"])]),
        })
    # 예전 회차와 너무 비슷하면 만들지 않음 (Jacob 12/10 "중복 같아 보여서 승인하기 힘드네")
    #  · 장면: 예전 회차 '하나'와 장면이 절반 넘게 같으면 (3시간짜리는 장면을 여러 회차와 나눠 쓸 수밖에 없어서 회차별로 비교)
    #  · 곡 이름: 예전 회차 전체와 비교해 절반 넘게 같으면
    mine = [x["clip"] for x in songs if x["clip"]]
    same_scene = max((sum(1 for c in mine if c in {y.get("clip") for y in e["songs"]}) for e in old), default=0)
    new_names = sum(1 for x in songs if x["title"] not in used_titles)
    if same_scene > len(mine) / 2 or new_names < len(songs) / 2:
        print(f"too similar: same scenes as one old episode {same_scene}/{len(mine)}, new names {new_names}/{len(songs)}", file=sys.stderr)
        Path("skip_reason.txt").write_text(
            f"{th['key']} 주제로 만들면 예전 회차와 너무 비슷해서 이번 회차는 건너뛰었어요 "
            f"(한 회차와 같은 장면 {same_scene}/{len(mine)}, 새 곡 이름 {new_names}/{len(songs)}). 새 장면을 추가해야 해요.")
        print("")
        return
    title = th["title"]
    same = sum(1 for e in old if e.get("theme") == th["key"])
    if same:  # 같은 주제가 다시 돌아오면 유튜브 제목이 겹치지 않게 Vol. 2, 3 … (12/9 ep06 = ep02 제목과 같았음)
        vol = f" Vol. {same + 1}"
        title = title.replace(" | ", vol + " | ", 1) if " | " in title else title + vol
    if long:
        title = title.replace(" | ", " | 3 Hours of ", 1) if " | " in title else title + " | 3 Hours"
    title = fit_title(title)
    ep = {"id": ep_id, "title": title, "thumb_line1": th["thumb_line1"], "thumb_line2": th["thumb_line2"],
          "seconds": sec, "crossfade": 3, "songs": songs, "visual": "real", "library": "music/auto/clips.json",
          "theme": th["key"], "genre": genre,
          "tags": GENRE_TAGS.get(genre, GENRE_TAGS["night"])[0], "hashtags": GENRE_TAGS.get(genre, GENRE_TAGS["night"])[1], "length": "3h" if long else "1h",
          "check_note": f"🤖 자동으로 만든 회차예요 ({'3시간' if long else '1시간'}). "
                        "위 장면 사진을 보고 어색한 장면이 있으면 ❌를 눌러 주세요."}
    (EPS / f"{ep_id}.json").write_text(json.dumps(ep, ensure_ascii=False, indent=1) + "\n")
    print(ep_id)


if __name__ == "__main__":
    main()
