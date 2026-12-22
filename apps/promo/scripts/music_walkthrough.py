"""The promo's music, re-arranged for the walkthrough: same instruments (scripts/music.py), other section marks.

    python scripts/music_walkthrough.py      writes public/audio/walkthrough.mp3
"""

import re
from pathlib import Path

BARS = [2, 3, 4, 4, 4, 2, 5, 4, 3, 2, 2, 3]  # chapter lengths, must match CHAPTERS in src/Walkthrough.tsx
starts = [2.5 * sum(BARS[:i]) for i in range(len(BARS) + 1)]
F = 1 / 24
clicks = [starts[2] + 48 * F, starts[2] + 88 * F, starts[3] + 36 * F, starts[4] + 64 * F, starts[4] + 226 * F,
          *(starts[6] + f * F for f in (46, 92, 112, 132, 182)), starts[10] + 42 * F]
new = {"LEN": starts[-1], "DROP, SPACE, LIGHTSPEED, GROOVE, OUTRO": (2, 17, 21, 22, 35), "CLICKS": clicks,
       "CUTS": starts[1:-1], "TYPE_START, TYPE_STEP, TYPED": (1.0, 0.1, 0)}
path = Path(__file__).with_name("music.py")
src = path.read_text(encoding="utf8").replace("music.mp3", "walkthrough.mp3")
for name, value in new.items():
    src, n = re.subn(rf"^{re.escape(name)} = .*$", f"{name} = {value!r}", src, flags=re.M)
    assert n == 1, name
exec(compile(src, str(path), "exec"), {"__file__": str(path), "__name__": "__main__"})
