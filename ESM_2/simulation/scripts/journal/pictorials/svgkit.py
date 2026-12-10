"""Minimal SVG drawing kit with cabinet-oblique projection for pictorial figures.

Drawing convention: x to the right, y up, z into the page (receding up and to the
right at 30 degrees, half scale). Lengths are given in millimetres and converted
with the scale factor `s` (pixels per millimetre).
"""
import math

FONT = "Arial, 'Liberation Sans', Helvetica, sans-serif"
RED = '#c8102e'
INK = '#1a1a1a'


class Fig:
    def __init__(self, w, h, s=0.2, x0=0.0, yg=0.0, kx=0.433, ky=0.25):
        self.w, self.h, self.s, self.x0, self.yg = w, h, s, x0, yg
        self.kx, self.ky = kx, ky
        self.el = []
        self.defs = []

    # ---------------- projection ----------------
    def P(self, x, y, z=0.0):
        s = self.s
        return (self.x0 + s * (x + z * self.kx), self.yg - s * (y + z * self.ky))

    def pts(self, seq):
        return ' '.join('%.1f,%.1f' % self.P(*p) for p in seq)

    # ---------------- raw elements ----------------
    def add(self, s):
        self.el.append(s)

    def poly(self, seq3, fill='#ffffff', stroke=INK, sw=1.6, extra=''):
        self.add('<polygon points="%s" fill="%s" stroke="%s" stroke-width="%.2f" stroke-linejoin="round" %s/>'
                 % (self.pts(seq3), fill, stroke, sw, extra))

    def poly2(self, seq2, fill='#ffffff', stroke=INK, sw=1.6, extra=''):
        self.add('<polygon points="%s" fill="%s" stroke="%s" stroke-width="%.2f" stroke-linejoin="round" %s/>'
                 % (' '.join('%.1f,%.1f' % p for p in seq2), fill, stroke, sw, extra))

    def line(self, a, b, stroke=INK, sw=1.6, extra=''):
        (x1, y1), (x2, y2) = self.P(*a), self.P(*b)
        self.add('<line x1="%.1f" y1="%.1f" x2="%.1f" y2="%.1f" stroke="%s" stroke-width="%.2f" stroke-linecap="round" %s/>'
                 % (x1, y1, x2, y2, stroke, sw, extra))

    def line2(self, a, b, stroke=INK, sw=1.6, extra=''):
        self.add('<line x1="%.1f" y1="%.1f" x2="%.1f" y2="%.1f" stroke="%s" stroke-width="%.2f" stroke-linecap="round" %s/>'
                 % (a[0], a[1], b[0], b[1], stroke, sw, extra))

    def path3(self, seq3, stroke=INK, sw=1.6, fill='none', closed=False, extra=''):
        d = 'M ' + ' L '.join('%.1f %.1f' % self.P(*p) for p in seq3) + (' Z' if closed else '')
        self.add('<path d="%s" fill="%s" stroke="%s" stroke-width="%.2f" stroke-linejoin="round" stroke-linecap="round" %s/>'
                 % (d, fill, stroke, sw, extra))

    def path(self, d, stroke=INK, sw=1.6, fill='none', extra=''):
        self.add('<path d="%s" fill="%s" stroke="%s" stroke-width="%.2f" stroke-linejoin="round" stroke-linecap="round" %s/>'
                 % (d, fill, stroke, sw, extra))

    def circle(self, c3, r_mm, fill='#fff', stroke=INK, sw=1.6, extra=''):
        cx, cy = self.P(*c3)
        self.add('<circle cx="%.1f" cy="%.1f" r="%.1f" fill="%s" stroke="%s" stroke-width="%.2f" %s/>'
                 % (cx, cy, r_mm * self.s, fill, stroke, sw, extra))

    def ellipse(self, c3, rx_mm, ry_mm, fill='#fff', stroke=INK, sw=1.6, extra=''):
        cx, cy = self.P(*c3)
        self.add('<ellipse cx="%.1f" cy="%.1f" rx="%.1f" ry="%.1f" fill="%s" stroke="%s" stroke-width="%.2f" %s/>'
                 % (cx, cy, rx_mm * self.s, ry_mm * self.s, fill, stroke, sw, extra))

    def text(self, x, y, s, size=26, anchor='start', weight='normal', fill=INK, style='normal', extra=''):
        lines = s.split('\n')
        out = '<text x="%.1f" y="%.1f" font-family="%s" font-size="%.1f" text-anchor="%s" font-weight="%s" font-style="%s" fill="%s" %s>' % (
            x, y, FONT, size, anchor, weight, style, fill, extra)
        for i, ln in enumerate(lines):
            out += '<tspan x="%.1f" dy="%s">%s</tspan>' % (x, '0' if i == 0 else '%.2fem' % 1.18, sym(esc(ln)))
        out += '</text>'
        self.add(out)

    # ---------------- solids ----------------
    def box(self, x, y, z, w, h, d, front='#f2f2f2', top='#ffffff', side='#d9d9d9', sw=1.6, faces='fts', stroke=INK):
        """Axis-aligned box with minimum corner (x,y,z); draws visible faces: side(+x), top(+y), front(-z)."""
        X, Y, Z = x + w, y + h, z + d
        if 's' in faces:
            self.poly([(X, y, z), (X, y, Z), (X, Y, Z), (X, Y, z)], fill=side, sw=sw, stroke=stroke)
        if 't' in faces:
            self.poly([(x, Y, z), (X, Y, z), (X, Y, Z), (x, Y, Z)], fill=top, sw=sw, stroke=stroke)
        if 'f' in faces:
            self.poly([(x, y, z), (X, y, z), (X, Y, z), (x, Y, z)], fill=front, sw=sw, stroke=stroke)

    def vcyl(self, x, z, y0, y1, r, fill='#e6e6e6', top='#ffffff', sw=1.6, stroke=INK, shade=True):
        """Vertical cylinder (axis along y) at (x, z), radius r (mm). Caps drawn as ellipses."""
        ry = r * 0.38
        cx0, cy0 = self.P(x, y0, z)
        cx1, cy1 = self.P(x, y1, z)
        R = r * self.s
        RY = ry * self.s
        d = ('M %.1f %.1f L %.1f %.1f A %.1f %.1f 0 0 0 %.1f %.1f L %.1f %.1f A %.1f %.1f 0 0 1 %.1f %.1f Z'
             % (cx0 - R, cy0, cx1 - R, cy1, R, RY, cx1 + R, cy1, cx0 + R, cy0, R, RY, cx0 - R, cy0))
        grad = ''
        if shade:
            gid = 'cg%d' % len(self.defs)
            self.defs.append('<linearGradient id="%s" x1="0" x2="1" y1="0" y2="0"><stop offset="0" stop-color="#ffffff"/>'
                             '<stop offset="0.45" stop-color="%s"/><stop offset="1" stop-color="#9a9a9a"/></linearGradient>' % (gid, fill))
            grad = 'url(#%s)' % gid
        self.path(d, fill=grad or fill, stroke=stroke, sw=sw)
        self.add('<ellipse cx="%.1f" cy="%.1f" rx="%.1f" ry="%.1f" fill="%s" stroke="%s" stroke-width="%.2f"/>'
                 % (cx1, cy1, R, RY, top, stroke, sw))

    def coil(self, x, z, y0, y1, r, turns=6, sw=2.4, stroke=INK, back='#8a8a8a'):
        """Helical spring between y0 and y1 drawn as front and back half-turns."""
        ry = r * 0.38
        n = 24
        pitch = (y1 - y0) / turns
        back_segs, front_segs = [], []
        for k in range(turns * n):
            t0, t1 = k / n, (k + 1) / n
            a0, a1 = 2 * math.pi * t0, 2 * math.pi * t1
            p0 = self._helix(x, z, y0, r, ry, pitch, t0, a0)
            p1 = self._helix(x, z, y0, r, ry, pitch, t1, a1)
            (front_segs if math.sin((a0 + a1) / 2) > 0 else back_segs).append((p0, p1))
        for p0, p1 in back_segs:
            self.line2(p0, p1, stroke=back, sw=sw * 0.8)
        for p0, p1 in front_segs:
            self.line2(p0, p1, stroke=stroke, sw=sw)

    def _helix(self, x, z, y0, r, ry, pitch, t, a):
        cx, cy = self.P(x, y0 + pitch * t, z)
        return (cx + r * self.s * math.cos(a), cy + ry * self.s * math.sin(a))

    # ---------------- callouts ----------------
    def callout(self, target3, label_xy, text, side='left', size=27, dot=True, elbow=None):
        """Red leader line from label to a target point (3-D) with a dot at the target."""
        tx, ty = self.P(*target3)
        self.callout2((tx, ty), label_xy, text, side, size, dot, elbow)

    def callout2(self, target, label_xy, text, side='left', size=27, dot=True, elbow=None):
        tx, ty = target
        lx, ly = label_xy
        lines = text.split('\n')
        nl = len(lines)
        # vertical centre of text block
        lh = size * 1.18
        ymid = ly - size * 0.35 + (nl - 1) * lh / 2
        if side == 'left':      # label at left, text anchored at its right end (lx)
            self.text(lx, ly, text, size=size, anchor='end')
            sx = lx + 10
        else:                   # label at right, text anchored at its left end
            self.text(lx, ly, text, size=size, anchor='start')
            sx = lx - 10
        if elbow is None:
            self.add('<polyline points="%.1f,%.1f %.1f,%.1f" fill="none" stroke="%s" stroke-width="2.4" stroke-linecap="round"/>'
                     % (sx, ymid, tx, ty, RED))
        else:
            ex = elbow
            self.add('<polyline points="%.1f,%.1f %.1f,%.1f %.1f,%.1f" fill="none" stroke="%s" stroke-width="2.4" stroke-linejoin="round" stroke-linecap="round"/>'
                     % (sx, ymid, ex, ymid, tx, ty, RED))
        if dot:
            self.add('<circle cx="%.1f" cy="%.1f" r="4.2" fill="%s"/>' % (tx, ty, RED))

    def svg(self):
        head = ('<svg xmlns="http://www.w3.org/2000/svg" width="%d" height="%d" viewBox="0 0 %d %d">'
                % (self.w, self.h, self.w, self.h))
        defs = '<defs>%s</defs>' % ''.join(self.defs) if self.defs else ''
        return head + defs + '<rect width="100%" height="100%" fill="#ffffff"/>' + '\n'.join(self.el) + '</svg>'


def esc(s):
    return s.replace('&', '&amp;').replace('<', '&lt;').replace('>', '&gt;')


def sym(s):
    """Markup for model symbols: m_f -> italic m with subscript f; also handles Greek letters before _."""
    import re
    return re.sub(r'(?<![A-Za-z])([A-Za-z\u03b4\u03b6])_([A-Za-z0-9]+)',
                  r'<tspan font-style="italic">\1</tspan><tspan baseline-shift="sub" font-size="72%">\2</tspan>', s)
