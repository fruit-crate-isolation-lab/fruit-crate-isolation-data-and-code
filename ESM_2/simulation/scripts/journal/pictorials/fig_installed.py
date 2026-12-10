"""Figure: pictorial view of the proposed platform installed on the reference light truck."""
import math
from svgkit import Fig, RED, INK

f = Fig(1800, 980, s=0.215, x0=392, yg=850)
P = f.P

# ------------------------------------------------------------------ ground
f.poly([(-80, 0, -60), (4280, 0, -60), (4280, 0, 1830), (-80, 0, 1830)], fill='#efefef', stroke='none', sw=0)

# ------------------------------------------------------------------ far wheels
for xc in (2905,):
    f.circle((xc, 297, 1765), 297, fill='#6a6a6a', sw=1.2)
    f.circle((xc, 297, 1600), 297, fill='#5e5e5e', sw=1.2)

# ------------------------------------------------------------------ rear axle tube (z direction)
a, b = P(2905, 297, 150), P(2905, 297, 1620)
f.line2(a, b, stroke='#555555', sw=14)
f.line2(a, b, stroke='#8c8c8c', sw=6)

# ------------------------------------------------------------------ chassis rail and leaf spring (inboard, behind the near tyre)
f.box(1450, 560, 300, 2700, 120, 70, front='#a9a9a9', top='#c4c4c4', side='#8e8e8e')
xc = 2905
# leaf spring stack: over-slung, eyes at y=560, seat above axle at y=430
for k, col in enumerate(['#bdbdbd', '#c9c9c9', '#d5d5d5', '#e0e0e0']):
    half = 600 - k * 125
    pts = []
    for i in range(41):
        u = -1 + 2 * i / 40
        x = xc + half * u
        y = 425 + 140 * u * u - k * 30
        pts.append((x, y, 185))
    pts2 = [(x, y - 30, z) for (x, y, z) in reversed(pts)]
    f.path3(pts + pts2, fill=col, sw=1.5, closed=True)
# spring eyes, hanger and shackle
f.circle((xc - 600, 565, 185), 32, fill='#9a9a9a', sw=1.5)
f.circle((xc + 600, 565, 185), 32, fill='#9a9a9a', sw=1.5)
f.box(xc - 625, 590, 200, 50, 70, 30, front='#6a6a6a', top='#888', side='#555')
f.line((xc + 600, 565, 185), (xc + 620, 660, 185), stroke='#555', sw=5)
# U-bolts
for dx in (-45, 45):
    f.line((xc + dx, 300, 185), (xc + dx, 460, 185), stroke='#333', sw=3)

# ------------------------------------------------------------------ cab: back wall, roof, windshield (faces seen from above/right)
f.poly([(1450, 330, 0), (1450, 330, 1765), (1450, 1870, 1765), (1450, 1870, 0)], fill='#d9d9d9')
f.poly([(300, 1820, 0), (380, 1890, 0), (380, 1890, 1765), (300, 1820, 1765)], fill='#e6e6e6')
f.poly([(70, 1200, 0), (300, 1820, 0), (300, 1820, 1765), (70, 1200, 1765)], fill='#cfe3ee')
f.poly([(380, 1890, 0), (1380, 1910, 0), (1440, 1870, 0), (1440, 1870, 1765), (1380, 1910, 1765), (380, 1890, 1765)], fill='#f4f4f4')
# windshield wiper hint
f.line((120, 1260, 400), (230, 1560, 700), stroke='#555', sw=2)

# ------------------------------------------------------------------ cab near side profile with front wheel arch
arch = []
r_arch = 345
for i in range(0, 61):
    ang = math.radians(174 - i * (168 / 60))
    arch.append((700 + r_arch * math.cos(ang), 297 + r_arch * math.sin(ang), 0))
prof = [(20, 380, 0), (0, 470, 0), (0, 720, 0), (40, 780, 0), (70, 1200, 0), (300, 1820, 0), (380, 1890, 0),
        (1380, 1910, 0), (1440, 1870, 0), (1450, 400, 0), (1450, 330, 0), (1043, 330, 0)] + arch[::-1] + [(357, 330, 0), (60, 330, 0)]
f.poly(prof, fill='#f7f7f7', sw=2.0)
# arch interior
arch_in = arch + [(1043, 330, 0)]
f.poly([(357, 330, 0)] + arch + [(1043, 330, 0)], fill='#5b5b5b', sw=1.6)
# bumper and lamp
f.poly([(0, 470, 0), (230, 470, 0), (230, 640, 0), (0, 640, 0)], fill='#bdbdbd', sw=1.4)
f.poly([(4, 760, 0), (55, 760, 0), (60, 830, 0), (8, 830, 0)], fill='#f2a33a', sw=1.2)
# door and window
f.path3([(480, 380, 0), (1330, 380, 0), (1330, 1560, 0), (650, 1560, 0), (480, 1150, 0)], closed=True, sw=1.6)
f.poly([(560, 1180, 0), (1290, 1180, 0), (1290, 1520, 0), (690, 1520, 0)], fill='#dcebf3', sw=1.6)
f.poly([(1200, 1040, 0), (1280, 1040, 0), (1280, 1075, 0), (1200, 1075, 0)], fill='#9e9e9e', sw=1.2)
# side mirror
f.poly([(250, 1260, 0), (340, 1280, 0), (340, 1420, 0), (250, 1400, 0)], fill='#8f8f8f', sw=1.4)
f.line((340, 1350, 0), (420, 1330, 0), sw=3)
# dashboard and operator panel seen through the window
f.poly([(600, 1180, 160), (1100, 1180, 160), (1100, 1230, 160), (640, 1230, 160)], fill='#7a7a7a', sw=1.2)
f.box(700, 1230, 200, 170, 105, 30, front='#2f2f2f', top='#555', side='#222', sw=1.2)
f.poly([(715, 1260, 199), (855, 1260, 199), (855, 1320, 199), (715, 1320, 199)], fill='#9fe3d0', sw=1.0)
# cut-away of lower cab with battery
cut = [(780, 420, 0), (1180, 420, 0), (1205, 520, 0), (1170, 600, 0), (1210, 700, 0), (1160, 800, 0), (900, 820, 0),
       (930, 740, 0), (790, 760, 0), (820, 640, 0), (770, 560, 0)]
f.poly(cut, fill='#e9e9e9', sw=1.6, extra='stroke-dasharray="7 5"')
f.box(840, 450, 260, 240, 190, 150, front='#4f4f4f', top='#6e6e6e', side='#3b3b3b', sw=1.3)
f.box(880, 640, 300, 30, 25, 30, front='#c8102e', top='#e05a6a', side='#9b0c23', sw=1)
f.box(1020, 640, 300, 30, 25, 30, front='#222', top='#444', side='#111', sw=1)
f.text(*P(905, 520, 260), '12 V', size=17, fill='#ffffff', weight='bold')

# ------------------------------------------------------------------ deck: headboard, floor, far side, sill
f.poly([(1600, 750, 50), (1600, 750, 1710), (1600, 1450, 1710), (1600, 1450, 50)], fill='#e3e3e3')
for zz in range(200, 1710, 200):
    f.line((1600, 750, zz), (1600, 1450, zz), stroke='#9a9a9a', sw=1.4)
f.box(1560, 1450, 50, 40, 40, 1660, front='#bcbcbc', top='#d6d6d6', side='#a8a8a8', sw=1.2)
f.poly([(1600, 750, 50), (4165, 750, 50), (4165, 750, 1710), (1600, 750, 1710)], fill='#f3efe6')
for zz in range(250, 1710, 230):
    f.line((1600, 750, zz), (4165, 750, zz), stroke='#cfc6b4', sw=1.2)
f.poly([(1600, 750, 1710), (4165, 750, 1710), (4165, 1115, 1710), (1600, 1115, 1710)], fill='#e0e0e0')
for yy in (870, 990):
    f.line((1600, yy, 1710), (4165, yy, 1710), stroke='#a5a5a5', sw=1.4)
f.poly([(1600, 1115, 1710), (4165, 1115, 1710), (4165, 1115, 1745), (1600, 1115, 1745)], fill='#cfcfcf', sw=1.2)
f.poly([(1600, 700, 50), (4165, 700, 50), (4165, 750, 50), (1600, 750, 50)], fill='#b9b9b9', sw=1.4)

# ------------------------------------------------------------------ control box on the deck behind the cab
f.box(1700, 750, 420, 300, 230, 300, front='#ececec', top='#fafafa', side='#cdcdcd')
f.poly([(1740, 830, 419), (1960, 830, 419), (1960, 930, 419), (1740, 930, 419)], fill='#d4d4d4', sw=1.0)
f.circle((1985, 940, 419), 14, fill='#3ec46d', sw=1)
# harness from control box through headboard into cab (dashed = hidden run)
h1 = [(1850, 980, 570), (1850, 1300, 570), (1600, 1300, 570)]
f.path3(h1, stroke='#3a3a3a', sw=3.2)
f.path3([(1600, 1300, 570), (1450, 1300, 400), (1100, 1290, 250), (870, 1285, 215)], stroke='#3a3a3a', sw=3,
        extra='stroke-dasharray="11 8"')
f.path3([(1450, 1300, 400), (1300, 900, 300), (1080, 600, 300)], stroke='#3a3a3a', sw=3, extra='stroke-dasharray="11 8"')
# cable from control box to platform along deck
f.path3([(2000, 760, 560), (2350, 760, 560)], stroke='#3a3a3a', sw=3.2)

# ------------------------------------------------------------------ isolation platform
X0, X1 = 2350, 3550
Z0, Z1 = 300, 1400
f.box(X0, 750, Z0, X1 - X0, 50, Z1 - Z0, front='#a3a3a3', top='#c2c2c2', side='#8a8a8a')
# far springs and guides
for xs in (X0 + 90, X1 - 90):
    f.vcyl(xs, Z1 - 60, 800, 1000, 12, fill='#cfcfcf', sw=1.2)
    f.coil(xs, Z1 - 60, 800, 1000, 55, turns=5, sw=2.2)
# damper (centre, near side)
f.vcyl(2950, 380, 800, 930, 45, fill='#b5b5b5')
f.vcyl(2950, 380, 930, 1000, 13, fill='#e0e0e0', sw=1.2)
f.path3([(2995, 870, 380), (3060, 860, 380), (3080, 790, 380)], stroke='#c8102e', sw=2.2)
# bump stops
for xs in (2660, 3240):
    a0, a1 = P(xs - 35, 800, 380), P(xs + 35, 800, 380)
    b0, b1 = P(xs - 22, 860, 380), P(xs + 22, 860, 380)
    f.poly2([a0, a1, b1, b0], fill='#2f2f2f', sw=1.2)
# stage-travel potentiometer RV1
f.vcyl(3330, 360, 800, 905, 18, fill='#6d7f99', sw=1.2)
f.line((3330, 905, 360), (3330, 1000, 360), sw=2.4)
# near springs and guides
for xs in (X0 + 90, X1 - 90):
    f.vcyl(xs, 360, 800, 1000, 12, fill='#cfcfcf', sw=1.2)
    f.coil(xs, 360, 800, 1000, 55, turns=5, sw=2.6)
# bed accelerometer U5 on base frame
f.box(2440, 800, 302, 70, 22, 50, front='#2d4f7c', top='#4b6d99', side='#203a5c', sw=1.1)
# tray
f.box(X0, 1000, Z0, X1 - X0, 60, Z1 - Z0, front='#c6c6c6', top='#dedede', side='#a9a9a9')
# platform accelerometer U4 on the tray front face
f.box(3420, 1012, 285, 70, 40, 15, front='#2d4f7c', top='#4b6d99', side='#203a5c', sw=1.1)
# load cells and crate plate
for (xx, zz) in ((X0 + 30, Z1 - 90), (X1 - 90, Z1 - 90), (X0 + 30, Z0 + 12), (X1 - 90, Z0 + 12)):
    f.box(xx, 1060, zz, 60, 25, 60, front='#9b8a5a', top='#b9a874', side='#7f7046', sw=1)
f.box(X0 + 10, 1085, Z0 + 10, X1 - X0 - 20, 20, Z1 - Z0 - 20, front='#b8b8b8', top='#d2d2d2', side='#9f9f9f', sw=1.2)


def crate(x, y, z, open_top=False):
    w, h, d = 550, 280, 400
    f.box(x, y, z, w, h, d, front='#d9e2c8', top='#eef3e3', side='#bcc7a6', sw=1.5)
    # ventilation slots on front face
    for r in range(2):
        for c in range(4):
            sx = x + 50 + c * 120
            sy = y + 60 + r * 105
            f.poly([(sx, sy, z), (sx + 85, sy, z), (sx + 85, sy + 60, z), (sx, sy + 60, z)], fill='#a8b48f', sw=0.9)
    if open_top:
        yt = y + h
        f.poly([(x + 25, yt, z + 25), (x + w - 25, yt, z + 25), (x + w - 25, yt, z + d - 25), (x + 25, yt, z + d - 25)],
               fill='#7d8a64', sw=1.0)
        for i in range(3):
            for j in range(2):
                cx = x + 105 + i * 170
                cz = z + 110 + j * 175
                f.ellipse((cx, yt + 10, cz), 72, 48, fill='#f2b134', stroke='#8a5a00', sw=1.2)
                f.ellipse((cx - 18, yt + 22, cz), 22, 12, fill='#f9d27a', stroke='none', sw=0)


Y1, Y2 = 1105, 1385
for zz in (870, 330):          # far row first, then near row
    for xx in (2380, 2960):    # left to right
        crate(xx, Y1, zz)
        crate(xx, Y2, zz, open_top=True)
# ratchet straps anchored to the tray
for xs in (2640, 3220):
    f.poly([(xs, 1060, 328), (xs + 40, 1060, 328), (xs + 40, 1665, 328), (xs, 1665, 328)], fill='#3b3b3b', sw=1)
    f.poly([(xs, 1665, 328), (xs + 40, 1665, 328), (xs + 40, 1665, 1272), (xs, 1665, 1272)], fill='#4a4a4a', sw=1)
    f.box(xs - 10, 1250, 318, 60, 55, 10, front='#8c8c8c', top='#aaa', side='#777', sw=1)

# ------------------------------------------------------------------ near drop-side stubs (cut away in the middle) and tailgate
f.poly([(1600, 750, 50), (1790, 750, 50), (1760, 860, 50), (1800, 960, 50), (1770, 1060, 50), (1795, 1115, 50), (1600, 1115, 50)],
       fill='#e6e6e6', sw=1.6)
f.poly([(3990, 750, 50), (4165, 750, 50), (4165, 1115, 50), (3980, 1115, 50), (4010, 1040, 50), (3975, 940, 50), (4005, 840, 50)],
       fill='#e6e6e6', sw=1.6)
f.poly([(4165, 700, 50), (4165, 700, 1710), (4165, 1115, 1710), (4165, 1115, 50)], fill='#d4d4d4')
for yy in (830, 960):
    f.line((4165, yy, 50), (4165, yy, 1710), stroke='#9c9c9c', sw=1.4)
f.box(4165, 600, 70, 20, 70, 140, front='#b33', top='#d55', side='#c8102e', sw=1)
f.box(4165, 600, 1500, 20, 70, 140, front='#b33', top='#d55', side='#c8102e', sw=1)

# ------------------------------------------------------------------ near wheels
for xc in (700, 2905):
    f.circle((xc, 297, 165), 297, fill='#2a2a2a', sw=1.4)
    f.circle((xc, 297, 0), 297, fill='#3d3d3d', sw=1.8)
    f.circle((xc, 297, 0), 255, fill='none', stroke='#5a5a5a', sw=2)
    f.circle((xc, 297, 0), 170, fill='#d7d7d7', sw=1.6)
    for k in range(6):
        ang = k * math.pi / 3
        f.circle((xc + 110 * math.cos(ang), 297 + 110 * math.sin(ang), 0), 22, fill='#bdbdbd', sw=1)
    f.circle((xc, 297, 0), 55, fill='#9a9a9a', sw=1.4)
# Hall wheel-speed sensor on the rear hub (magnet ring + sensor on bracket)
f.circle((2905, 297, 0), 80, fill='none', stroke='#c8102e', sw=2.2, extra='stroke-dasharray="6 5"')
f.box(2985, 360, -5, 55, 45, 20, front='#2d4f7c', top='#4b6d99', side='#203a5c', sw=1.1)
f.path3([(3040, 385, -5), (3110, 470, -5), (3150, 570, 60)], stroke='#3a3a3a', sw=2.6)

# ------------------------------------------------------------------ callouts
L = 312   # right end of left-column labels
R = 1478  # left end of right-column labels
f.callout((1720, 1300, 570), (L, 150), 'Wiring harness to\nthe cab (dashed:\nconcealed run)', side='left')
f.callout((790, 1290, 200), (L, 300), 'Operator panel on\ndashboard (OLED\ndisplay, keys K1–K3)', side='left')
f.callout((1760, 900, 420), (L, 455), 'Control box (ESP32\ncontroller, damper\ndriver)', side='left')
f.callout((960, 560, 260), (L, 610), '12 V vehicle\nbattery', side='left')
f.callout((520, 600, 0), (L, 745), 'Front MacPherson\nstrut (outside the\nmodel)', side='left')

f.callout((3240, 1666, 1050), (R, 105), 'Mango crates (payload)\nwith mangoes (m_f)', side='right')
f.callout((3240, 1520, 328), (R, 220), 'Strap anchored to the\ntray (not the deck)', side='right')
f.callout((3550, 1030, 600), (R, 335), 'Semi-active platform\n(m_p): springs, MR\ndamper, sensors', side='right')
f.callout((3800, 750, 300), (R, 480), 'Cargo deck, near drop\nside cut away (m_v)', side='right')
f.callout((3440, 545, 185), (R, 590), 'Rear leaf spring on\nrigid axle (k_v, c_v)', side='right')
f.callout((3012, 382, -5), (R, 700), 'Hall wheel-speed\nsensor H1', side='right')
f.callout((2905, 297, 0), (R, 800), 'Rear wheel and axle\n(m_t)', side='right')
f.callout((3110, 40, 0), (R, 905), 'Tire 165/80 R13 (k_t)', side='right')

f.text(40, 950, 'Pictorial view, not to scale. Symbols in parentheses refer to the four-degree-of-freedom model; only the rear wheel station is modelled.',
       size=19, style='italic', fill='#444')

open('out/fig_installed.svg', 'w').write(f.svg())
print('ok')
