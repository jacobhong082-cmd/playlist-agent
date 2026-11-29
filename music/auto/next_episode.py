"""다음 회차 파일(music/episodes/epNN.json)을 자동으로 만듭니다. AI 호출 없음(무료).
- 주제: music/auto/themes.json 에서 차례로
- 장면: music/auto/clips.json 의 점검된 장면 중 덜 쓴 것부터 (한 회차 안에서 겹치지 않게)
사용: python music/auto/next_episode.py   → 만든 회차 이름(ep02 등)을 출력"""
import json, re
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
SAFE = "instrumental, no vocals, steady volume, no sudden drops"


def slug(n, i, title):
    return f"{n}_{i:02d}_" + re.sub(r"[^a-z0-9]+", "_", title.lower()).strip("_")


def main():
    nums = sorted(int(p.stem[2:]) for p in EPS.glob("ep[0-9]*.json"))
    num = (nums[-1] if nums else 0) + 1
    ep_id = f"ep{num:02d}"
    themes = json.load(open(AUTO / "themes.json"))["themes"]
    th = themes[(num - 2) % len(themes)]

    pool = json.load(open(AUTO / "clips.json"))["clips"]  # {tag: [clip ids]}
    used = Counter(s.get("clip") for p in EPS.glob("ep*.json") for s in json.load(open(p))["songs"])
    taken = set()

    def pick(tag):
        for tags in ([tag], th["tags"], list(pool)):
            cand = [c for t in tags for c in pool.get(t, []) if c not in taken]
            if cand:
                c = min(cand, key=lambda c: (used[c], cand.index(c)))
                taken.add(c)
                return c
        return None

    songs = []
    for i, (title, (style, bpm, key)) in enumerate(zip(th["titles"], STYLES), 1):
        songs.append({
            "slug": slug(ep_id, i, title), "title": title,
            "caption": f"{style}, {SAFE}, {th['mood']}",
            "lyrics": "[Instrumental]", "bpm": bpm, "keyscale": key, "instrumental": True,
            "clip": pick(th["tags"][(i - 1) % len(th["tags"])]),
        })
    ep = {"id": ep_id, "title": th["title"], "thumb_line1": th["thumb_line1"], "thumb_line2": th["thumb_line2"],
          "seconds": 210, "crossfade": 3, "songs": songs, "visual": "real", "library": "music/auto/clips.json",
          "theme": th["key"],
          "check_note": "🤖 자동으로 만든 회차예요. 위 장면 사진을 보고 어색한 장면이 있으면 ❌를 눌러 주세요."}
    (EPS / f"{ep_id}.json").write_text(json.dumps(ep, ensure_ascii=False, indent=1) + "\n")
    print(ep_id)


if __name__ == "__main__":
    main()
