"""Figure: cut-away view of the semi-active isolation platform (mechanical, sensing and actuation parts)."""
import math
from svgkit import Fig, RED, INK

f = Fig(1800, 1000, s=0.6, x0=392, yg=850)
P = f.P

STEEL_F, STEEL_T, STEEL_S = '#b9bec4', '#d5d9dd', '#9aa0a6'

# ------------------------------------------------------------------ cargo deck plate
f.box(-60, -40, -60, 1320, 40, 1220, front='#cbbf9f', top='#efe7d2', side='#b3a785', sw=1.6)
for zz in range(140, 1160, 200):
    f.line((-60, 0, zz), (1260, 0, zz), stroke='#d2c6a6', sw=1.4)

# ------------------------------------------------------------------ base frame (rectangular tube) and centre cross member
def member(x, z, w, d, h=60, y=0):
    f.box(x, y, z, w, h, d, front=STEEL_F, top=STEEL_T, side=STEEL_S, sw=1.6)

member(0, 1040, 1200, 60)          # back
member(0, 60, 60, 980)             # left
member(1140, 60, 60, 980)          # right
member(60, 520, 1080, 60)          # centre cross member
# bolts to deck at back corners
for (bx, bz) in ((30, 1070), (1170, 1070)):
    f.ellipse((bx, 60, bz), 14, 6, fill='#555', sw=1)

# ------------------------------------------------------------------ back springs and guides
def spring_set(x, z):
    f.vcyl(x, z, 60, 400, 14, fill='#dcdcdc', sw=1.3)           # guide rod
    f.coil(x, z, 60, 325, 62, turns=7, sw=3.0)
    f.vcyl(x, z, 300, 330, 30, fill='#a7a7a7', sw=1.2)          # bushing under tray

for x in (100, 1100):
    spring_set(x, 1000)

# back bump stops
for x in (350, 850):
    a0, a1 = P(x - 40, 60, 1000), P(x + 40, 60, 1000)
    b0, b1 = P(x - 26, 135, 1000), P(x + 26, 135, 1000)
    f.poly2([a0, a1, b1, b0], fill='#2b2b2b', sw=1.2)

# ------------------------------------------------------------------ MR damper on the centre member
member(560, 280, 80, 270)                                          # damper mounting bracket
f.vcyl(600, 320, 60, 95, 55, fill='#8d8d8d', sw=1.3)               # lower eye bracket
f.vcyl(600, 320, 95, 245, 46, fill='#c4c4c4')                      # body
for yy in (130, 160, 190):                                          # coil band marks
    a, b = P(554, yy, 320), P(646, yy, 320)
    f.line2(a, b, stroke='#7a7a7a', sw=1.2)
f.vcyl(600, 320, 245, 330, 13, fill='#ececec', sw=1.2)             # piston rod
f.vcyl(600, 320, 316, 330, 34, fill='#8d8d8d', sw=1.2)             # upper mount
# coil leads from damper to the cable bundle
f.path3([(646, 200, 320), (760, 205, 330), (900, 100, 560), (1140, 95, 560)], stroke='#c8102e', sw=2.4)
f.path3([(646, 185, 320), (765, 190, 315), (905, 85, 545), (1140, 82, 545)], stroke='#222', sw=2.4)

# ------------------------------------------------------------------ front member (drawn after back parts)
member(0, 0, 1200, 60)

# stage-travel potentiometer RV1 (body on base, plunger to tray)
f.vcyl(960, 110, 60, 230, 22, fill='#6d7f99', sw=1.3)
f.vcyl(960, 110, 230, 330, 6, fill='#ececec', sw=1.0)
f.path3([(982, 120, 110), (1060, 120, 80), (1150, 100, 60)], stroke='#333', sw=2.2)

# bed accelerometer U5 on the front member
f.box(200, 60, 8, 90, 26, 60, front='#2d4f7c', top='#4b6d99', side='#203a5c', sw=1.2)

# front bump stops
for x in (350, 850):
    a0, a1 = P(x - 40, 60, 100), P(x + 40, 60, 100)
    b0, b1 = P(x - 26, 135, 100), P(x + 26, 135, 100)
    f.poly2([a0, a1, b1, b0], fill='#2b2b2b', sw=1.2)

# front springs and guides
for x in (100, 1100):
    spring_set(x, 100)

# ------------------------------------------------------------------ cable bundle leaving to the control box
f.path3([(1200, 90, 560), (1330, 90, 560), (1420, 60, 600)], stroke='#333', sw=6)
f.path3([(1200, 90, 560), (1330, 90, 560), (1420, 60, 600)], stroke='#777', sw=2.5)

# ------------------------------------------------------------------ tray (platform)
f.box(0, 330, 0, 1200, 58, 1100, front='#c9ced3', top='#e2e5e8', side='#aab0b6', sw=1.8)
# platform accelerometer U4 on the tray front face
f.box(980, 340, -14, 90, 40, 14, front='#2d4f7c', top='#4b6d99', side='#203a5c', sw=1.2)
# load cells (four) on the tray
for (lx, lz) in ((60, 980), (1080, 980), (60, 60), (1080, 60)):
    f.box(lx, 388, lz, 70, 34, 60, front='#a8955f', top='#c7b47a', side='#8b7a4a', sw=1.2)
    f.path3([(lx + 70, 405, lz + 30), (lx + 95, 405, lz + 30)], stroke='#333', sw=1.6)
# crate plate (cut back at the front-right corner to expose a load cell)
X0, X1, Z0, Z1, Y0, Y1 = 30, 1170, 30, 1070, 422, 442
f.poly([(X1, Y0, Z0 + 260), (X1, Y0, Z1), (X1, Y1, Z1), (X1, Y1, Z0 + 260)], fill='#9fa5ab', sw=1.4)
f.poly([(X0, Y1, Z0), (X1 - 330, Y1, Z0), (X1 - 330, Y1, Z0 + 260), (X1, Y1, Z0 + 260), (X1, Y1, Z1), (X0, Y1, Z1)],
       fill='#d0d4d8', sw=1.4)
f.poly([(X0, Y0, Z0), (X1 - 330, Y0, Z0), (X1 - 330, Y1, Z0), (X0, Y1, Z0)], fill='#b6bcc2', sw=1.4)
f.poly([(X1 - 330, Y0, Z0), (X1 - 330, Y0, Z0 + 260), (X1 - 330, Y1, Z0 + 260), (X1 - 330, Y1, Z0)], fill='#9fa5ab', sw=1.2)
f.poly([(X1 - 330, Y0, Z0 + 260), (X1, Y0, Z0 + 260), (X1, Y1, Z0 + 260), (X1 - 330, Y1, Z0 + 260)], fill='#b6bcc2', sw=1.2)


# ------------------------------------------------------------------ crates
def crate(x, z, cut=False, fruit=True):
    w, h, d, y = 540, 300, 400, 442
    if cut:
        # back wall inner face, floor, side walls; front wall removed down to 60 mm
        f.poly([(x, y, z + d), (x + w, y, z + d), (x + w, y + h, z + d), (x, y + h, z + d)], fill='#c3cdae', sw=1.4)
        f.poly([(x, y + 25, z), (x + w, y + 25, z), (x + w, y + 25, z + d), (x, y + 25, z + d)], fill='#aab691', sw=1.2)
        f.poly([(x, y, z), (x, y, z + d), (x, y + h, z + d), (x, y + h, z)], fill='#b9c4a1', sw=1.4)   # left wall (inner)
        # packing (shredded paper) layer
        pk = []
        for i in range(0, 31):
            xx = x + 20 + i * (w - 40) / 30
            pk.append((xx, y + 60 + 12 * math.sin(i * 1.7), z + 120))
        f.path3([(x + 20, y + 25, z + 120)] + pk + [(x + w - 20, y + 25, z + 120)], fill='#efe3bf', sw=1.2, closed=True)
        # mangoes (side view) resting on packing
        for i, mx in enumerate((x + 110, x + 270, x + 430)):
            cx, cy = P(mx, y + 130, z + 130)
            rx, ry = 70 * f.s, 50 * f.s
            f.add('<ellipse cx="%.1f" cy="%.1f" rx="%.1f" ry="%.1f" fill="#f2b134" stroke="#8a5a00" stroke-width="1.5" transform="rotate(%d %.1f %.1f)"/>'
                  % (cx, cy, rx, ry, (-12, 8, -6)[i], cx, cy))
            f.add('<ellipse cx="%.1f" cy="%.1f" rx="%.1f" ry="%.1f" fill="#f9d685" stroke="none"/>' % (cx - 14, cy - 9, rx * 0.35, ry * 0.25))
        # right wall (visible outer face) and front stub wall
        f.poly([(x + w, y, z), (x + w, y, z + d), (x + w, y + h, z + d), (x + w, y + h, z)], fill='#bcc7a6', sw=1.5)
        f.poly([(x, y + h, z), (x + w, y + h, z), (x + w, y + h, z + d), (x, y + h, z + d)], fill='none', sw=1.5)
        jag = [(x, y, z), (x + w, y, z), (x + w, y + 70, z), (x + 430, y + 55, z), (x + 300, y + 78, z), (x + 170, y + 52, z), (x, y + 72, z)]
        f.poly(jag, fill='#d9e2c8', sw=1.5)
        return (x, y, z, w, h, d)
    f.box(x, y, z, w, h, d, front='#d9e2c8', top='#eef3e3', side='#bcc7a6', sw=1.6)
    for r in range(2):
        for c in range(4):
            sx = x + 45 + c * 120
            sy = y + 70 + r * 110
            f.poly([(sx, sy, z), (sx + 85, sy, z), (sx + 85, sy + 65, z), (sx, sy + 65, z)], fill='#a8b48f', sw=1.0)
    if fruit:
        yt = y + h
        f.poly([(x + 25, yt, z + 25), (x + w - 25, yt, z + 25), (x + w - 25, yt, z + d - 25), (x + 25, yt, z + d - 25)], fill='#7d8a64', sw=1.0)
        for j in (1, 0):
            for i in range(3):
                cx = x + 95 + i * 175
                cz = z + 105 + j * 190
                f.ellipse((cx, yt + 10, cz), 54, 37, fill='#f2b134', stroke='#8a5a00', sw=1.3)
                f.ellipse((cx - 16, yt + 22, cz), 18, 10, fill='#f9d27a', stroke='none', sw=0)


crate(50, 640)
crate(610, 640)
# strap over the back-left crate, anchored to the tray hooks
f.poly([(280, 388, 638), (320, 388, 638), (320, 742, 638), (280, 742, 638)], fill='#3b3b3b', sw=1)
f.poly([(280, 742, 638), (320, 742, 638), (320, 742, 1042), (280, 742, 1042)], fill='#4a4a4a', sw=1)
f.box(270, 540, 628, 60, 60, 10, front='#8c8c8c', top='#aaa', side='#777', sw=1)

cut = crate(50, 120, cut=True)

# gap annotation inside the cut-away crate: mango top to the crate rim bar
gx = 270
ytop = 442 + 130 + 50
a = P(gx + 120, ytop, 130)
b = P(gx + 120, 442 + 300 - 40, 130)
f.add('<line x1="%.1f" y1="%.1f" x2="%.1f" y2="%.1f" stroke="%s" stroke-width="2"/>' % (a[0] - 20, b[1], a[0] + 20, b[1], INK))
f.add('<line x1="%.1f" y1="%.1f" x2="%.1f" y2="%.1f" stroke="%s" stroke-width="2" marker-start="url(#ar)" marker-end="url(#ar)"/>' % (a[0], a[1] - 4, b[0], b[1] + 4, INK))
f.defs.append('<marker id="ar" viewBox="0 0 10 10" refX="5" refY="5" markerWidth="7" markerHeight="7" orient="auto-start-reverse"><path d="M0,0 L10,5 L0,10 z" fill="#1a1a1a"/></marker>')
f.text(a[0] + 10, (a[1] + b[1]) / 2 + 9, 'δ', size=28, style='italic')

# ------------------------------------------------------------------ callouts
L, R = 318, 1460
f.callout((300, 742, 900), (L, 120), 'Strap anchored to the\ntray (not to the deck)', side='left')
f.callout((280, 588, 130), (L, 245), 'Representative mango\n(m_f) on packing\n(k_c, c_c); gap δ', side='left')
f.callout((90, 540, 130), (L, 395), 'Mango crate (front wall\ncut away)', side='left')
f.callout((95, 405, 60), (L, 505), 'Load cell (×4) to the\nHX711 converter', side='left')
f.callout((60, 358, 0), (L, 600), 'Platform tray (m_p)', side='left')
f.callout((250, 73, 8), (L, 690), 'Bed accelerometer U5\n(ADXL355)', side='left')
f.callout((30, 30, 0), (L, 800), 'Base frame bolted to\nthe cargo deck', side='left')
f.callout((300, -20, -60), (L, 905), 'Cargo deck (vehicle\nbed, m_v)', side='left')

f.callout((800, 742, 840), (R, 120), 'Mango crates on the\ncrate plate (payload)', side='right')
f.callout((1100, 432, 400), (R, 235), 'Crate plate (cut back\nto show a load cell)', side='right')
f.callout((1050, 360, -14), (R, 345), 'Platform accelerometer\nU4 (ADXL355)', side='right')
f.callout((1135, 190, 100), (R, 450), 'Corner coil spring k_s\non linear guide (×4)', side='right')
f.callout((975, 190, 110), (R, 560), 'Stage-travel\npotentiometer RV1', side='right')
f.callout((644, 170, 320), (R, 665), 'MR damper c_s(u) with\ncoil leads', side='right')
f.callout((875, 110, 100), (R, 775), 'Elastomeric bump stop\n(±60 mm free travel)', side='right')
f.callout((1400, 66, 595), (R, 880), 'Cable bundle to the\ncontrol box', side='right')

f.text(40, 975, 'Pictorial view, not to scale; stage height exaggerated for clarity. Symbols refer to the four-degree-of-freedom model.',
       size=19, style='italic', fill='#444')
open('out/fig_platform.svg', 'w').write(f.svg())
print('ok')
