"""python tests/test_placement.py: finding where a view landed (nothing is shown on the screen)."""
import os, sys
try:
    import numpy as np
except ImportError:
    print("skipped: no numpy"); sys.exit(0)
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "python"))
import displayxr_placement as P

rng = np.random.default_rng(1)
frame = np.full((700, 1100), 60.0, np.float32)
frame[200:600, 300:900] += rng.normal(0, 12, (400, 600)).astype(np.float32)


def screen_with(dx, dy, x=100, y=80):
    s = np.full((1000, 1400), 30.0, np.float32)
    s[y + dy:y + dy + 700, x + dx:x + dx + 1100] = frame
    return s


def grab_of(s):
    return lambda x, y, w, h: s[y:y + h, x:x + w]


for d in ((0, 0), (0, -2), (1, -1), (-3, 3)):
    assert P.measure(frame, grab_of(screen_with(*d)), 100, 80) == d, d
assert P.measure(frame * 0 + 60, grab_of(screen_with(0, -2)), 100, 80) is None       # nothing to see
covered = screen_with(0, -2); covered[:] = 12
assert P.measure(frame, grab_of(covered), 100, 80) is None                           # another window
other = screen_with(0, -2); other[280:680, 400:1000] = rng.normal(60, 12, (400, 600))
assert P.measure(frame, grab_of(other), 100, 80) is None                             # another frame

wide = np.full((700, 2200), 60.0, np.float32)                                         # detail left and right
wide[200:600, 100:700] += rng.normal(0, 12, (400, 600)).astype(np.float32)
wide[200:600, 1500:2100] += rng.normal(0, 9, (400, 600)).astype(np.float32)
part = np.full((1000, 2500), 30.0, np.float32); part[79:779, 101:2301] = wide; part[:, :1200] = 12   # a window over the left
assert P.measure(wide, grab_of(part), 100, 80) is None and P.measure(wide, grab_of(part), 100, 80, 1) == (1, -1)

now, lines = [0.0], []
p = P.Placement(0, lambda: frame, lines.append, grab_of(screen_with(0, -2)), lambda: now[0])
p._client = lambda: (0, 45)
raw = (100, 35, 1100, 700)


def look(t):
    now[0] = t; assert p.hold()
    now[0] = t + 0.11; assert not p.hold()


assert p.origin(*raw) == raw and not p.hold()                      # not settled yet
look(1.0); assert p.origin(*raw) == raw and not p.done             # one look is not enough
look(2.0); assert p.origin(*raw) == (100, 33, 1100, 700) and len(lines) == 1
now[0] = 9.0; assert not p.hold()                                  # done, no more work
assert p.origin(120, 35, 1080, 700)[:2] == (120, 33) and not p.done   # new layout: keep, look again
p.grab = grab_of(covered); now[0] = 20.0
look(20.0); assert not p.done and p.wait == 0.6                    # hidden: later and later
print("ok")
