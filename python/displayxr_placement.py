# Copyright 2026, The DisplayXR Project
# SPDX-License-Identifier: BSL-1.0
"""Where a 3D view's pixels really land on the screen.

The weave is phased for the exact panel pixel of the view's first texel. The position
a UI toolkit gives can be off by a pixel or two when the display scaling is not a whole
number: at 250 % ParaView's view was reported at row 436 and drawn from row 434, which
puts the whole 3D view out of phase; Slicer's was 1 row off. So the position is measured: small detailed
patches of the last rendered frame are looked up on the screen around the place where
they should be, and the difference corrects the reported position.
"""

import ctypes
import ctypes.wintypes as wt
import time

import numpy as np

PATCH = 96       # patch side, pixels
REACH = 4        # largest error looked for, pixels
MATCH = 0.985    # correlation a patch needs at its best position
LEAD = 0.02      # ... and by how much it must beat every other position


def _detail(a):
    """High-pass: the weave's own pattern, not the slow shading."""
    a = a.astype(np.float32)
    d = a[1:-1, 1:-1] - (a[:-2, 1:-1] + a[2:, 1:-1] + a[1:-1, :-2] + a[1:-1, 2:]) / 4
    return d


def _patches(frame, attempt=0, count=4, spread=480):
    """Top-left corners of detailed patches that lie close together, best first. Each
    further attempt starts from the best patch away from the earlier ones, so a window
    lying over one part of the view does not stop the measurement."""
    h, w = frame.shape
    found = []
    for y in range(PATCH // 2, h - PATCH - REACH, PATCH):
        for x in range(PATCH // 2, w - PATCH - REACH, PATCH):
            s = float(_detail(frame[y:y + PATCH, x:x + PATCH]).std())
            if s > 0.5:
                found.append((s, x, y))
    found.sort(reverse=True)
    groups = []
    while found and len(groups) < 4:
        near = [p for p in found if abs(p[1] - found[0][1]) <= spread and abs(p[2] - found[0][2]) <= spread]
        found = [p for p in found if p not in near]
        if len(near) >= 2:
            groups.append(near)
    if not groups:
        return []
    return [(x, y) for s, x, y in groups[attempt % len(groups)][:count]]


def _shift(patch, area):
    """(dx, dy) at which `patch` sits in `area` (REACH more on every side), or None."""
    p = _detail(patch)
    p = p - p.mean()
    pn = float(np.sqrt((p * p).sum()))
    d = _detail(area)
    n = p.shape[0]
    scores = []
    for dy in range(2 * REACH + 1):
        for dx in range(2 * REACH + 1):
            q = d[dy:dy + n, dx:dx + n]
            q = q - q.mean()
            qn = float(np.sqrt((q * q).sum()))
            scores.append((float((p * q).sum()) / (pn * qn) if pn * qn > 0 else 0.0, dx - REACH, dy - REACH))
    scores.sort(reverse=True)
    if scores[0][0] < MATCH or scores[0][0] - scores[1][0] < LEAD:
        return None
    return scores[0][1], scores[0][2]


def measure(frame, grab, x, y, attempt=0):
    """How far the frame is from where it should be: (dx, dy), or None if that can't be told
    (nothing detailed in it, covered by a window, or another frame on the screen).
    frame: one colour, top row first. grab(x, y, w, h): the same of the screen, or None.
    x, y: screen position expected for the frame's first pixel. Two patches must agree.
    attempt: counts up while it fails, to look at another part of the frame."""
    spots = _patches(frame, attempt)
    if len(spots) < 2:
        return None
    # One copy of the screen for all patches: each copy waits for the desktop compositor.
    left, top = min(p[0] for p in spots) - REACH, min(p[1] for p in spots) - REACH
    right, bottom = max(p[0] for p in spots) + PATCH + REACH, max(p[1] for p in spots) + PATCH + REACH
    screen = grab(x + left, y + top, right - left, bottom - top)
    if screen is None:
        return None
    seen = []
    for px, py in spots:
        cx, cy = px - REACH - left, py - REACH - top
        s = _shift(frame[py:py + PATCH, px:px + PATCH],
                   screen[cy:cy + PATCH + 2 * REACH, cx:cx + PATCH + 2 * REACH])
        if s is not None:
            if s in seen:
                return s
            seen.append(s)
    return None


def screen_grab(x, y, w, h):
    """One colour (green) of a rectangle of the screen, physical pixels."""
    user, gdi = ctypes.WinDLL("user32"), ctypes.WinDLL("gdi32")
    vp = ctypes.c_void_p
    for f in (user.GetDC, gdi.CreateCompatibleDC, gdi.CreateCompatibleBitmap, gdi.SelectObject):
        f.restype = vp
    dc = vp(user.GetDC(None))
    mem = vp(gdi.CreateCompatibleDC(dc))
    bmp = vp(gdi.CreateCompatibleBitmap(dc, w, h))
    old = vp(gdi.SelectObject(mem, bmp))
    ok = gdi.BitBlt(mem, 0, 0, w, h, dc, x, y, 0x00CC0020)
    gdi.SelectObject(mem, old)
    px = np.zeros((h, w, 4), np.uint8)
    head = (ctypes.c_uint32 * 10)(40, w, (-h) & 0xFFFFFFFF, 1 | (32 << 16))
    ok = ok and gdi.GetDIBits(mem, bmp, 0, h, vp(px.ctypes.data), head, 0)
    gdi.DeleteObject(bmp)
    gdi.DeleteDC(mem)
    user.ReleaseDC(None, dc)
    return px[:, :, 1] if ok else None


class Placement:
    """The reported origin of the view, corrected by what was measured. Measures after a
    layout change until two measurements in a row agree, then costs nothing.

    The app calls origin() where it reports the view's place, and hold() at the start of
    each tick; while hold() is True it must not render, so that the last frame reaches the
    screen and can be found there (a tenth of a second, twice per layout change)."""

    SETTLE, HOLD = 0.4, 0.1        # seconds after a change, and standing still for a look
    AGAIN, LATEST = 0.3, 10.0      # wait before the next look: doubles after each failure

    def __init__(self, hwnd, read_frame, log=None, grab=screen_grab, clock=time.monotonic):
        self.hwnd, self.read_frame, self.log, self.grab, self.clock = hwnd, read_frame, log, grab, clock
        self.fix = (0, 0)        # kept while a new layout is not measured yet
        self.raw = None
        self.last = None
        self.done = False
        self.wait = self.AGAIN
        self.due = 0.0
        self.still = None        # since when nothing is rendered
        self.tries = 0

    def origin(self, x, y, w, h):
        """The view's place as reported -> the same with the corrected origin."""
        raw = (x, y, w, h)
        if raw != self.raw:
            self.raw, self.last, self.done, self.still = raw, None, False, None
            self.wait = self.AGAIN
            self.due = self.clock() + self.SETTLE
        return x + self.fix[0], y + self.fix[1], w, h

    def _client(self):
        p = wt.POINT(0, 0)
        ctypes.WinDLL("user32").ClientToScreen(ctypes.c_void_p(self.hwnd), ctypes.byref(p))
        return p.x, p.y

    def hold(self):
        """True while the app must not render because a measurement is under way."""
        now = self.clock()
        if self.raw is None or self.done or now < self.due:
            return False
        if self.still is None:
            self.still = now
        if now - self.still < self.HOLD:
            return True
        self.still = None
        cx, cy = self._client()
        found = measure(self.read_frame(), self.grab, cx + self.raw[0], cy + self.raw[1], self.tries)
        if found is None:
            self.tries += 1
            self.wait = min(self.wait * 2, self.LATEST)
        self.due = now + self.wait
        if found is not None:
            self.done, self.last = found == self.last, found
            if self.done and found != self.fix:
                self.fix = found
                if self.log:
                    self.log("view position measured: reported (%d, %d), corrected by (%d, %d)" % (self.raw[:2] + found))
        return False


def shown_frame(render_window):
    """A VTK render window's last frame, one colour, top row first."""
    from vtkmodules.util.numpy_support import vtk_to_numpy
    from vtkmodules.vtkCommonCore import vtkUnsignedCharArray
    w, h = (int(v) for v in render_window.GetActualSize())
    a = vtkUnsignedCharArray()
    render_window.GetRGBACharPixelData(0, 0, w - 1, h - 1, 0, a)
    return vtk_to_numpy(a).reshape(h, w, 4)[::-1, :, 1]
