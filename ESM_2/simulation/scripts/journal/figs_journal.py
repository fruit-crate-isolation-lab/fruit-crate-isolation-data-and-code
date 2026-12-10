"""Figures 2 to 10 of the article (Arial-type lettering 8-12 pt, 84 mm or 174 mm wide, no titles in artwork).

Run from the 'simulation' folder after placing the campaign records (Online Resource 3) in results/ and
running scripts/journal/export_mechanism_run.py:  python scripts/journal/figs_journal.py

Writes Fig<N>.eps (vector, fonts embedded), Fig<N>.pdf (for compiling) and Fig<N>.png (preview),
and the source data of each plotted figure as CSV.
"""
from __future__ import annotations

import json
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib import patches
from matplotlib.lines import Line2D
import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[2]          # the 'simulation' folder
SIM = ROOT / 'results'
R2, R3 = SIM / 'campaign_r2', SIM / 'campaign_r3'
OUT = ROOT / 'journal_figures'
DATA = ROOT / 'figure_data'
OUT.mkdir(parents=True, exist_ok=True)
DATA.mkdir(parents=True, exist_ok=True)
A3 = json.loads((R3 / 'analysis.json').read_text())
A2 = json.loads((R2 / 'analysis.json').read_text())
KEYS = ['road', 'speed', 'payload', 'ripeness', 'fill', 'packing', 'seed']
RNG = np.random.default_rng(7)
MM = 1 / 25.4
W2, W1 = 174 * MM, 84 * MM

INK, INK2, GRID, AX = '#111111', '#3a3a3a', '#dddddd', '#555555'
CC = {'A': '#2a78d6', 'B': '#eb6834', 'C': '#1baf7a', 'D': '#c98a00', 'E': '#d6578a'}
MK = {'A': 'o', 'B': 's', 'C': '^', 'D': 'D', 'E': 'v'}
LAB = {'A': 'A rigid', 'B': 'B passive', 'C': 'C skyhook', 'D': 'D payload-adaptive', 'E': 'E proposed'}

plt.rcParams.update({
    'font.family': 'sans-serif', 'font.sans-serif': ['Liberation Sans', 'Arial', 'Helvetica'],
    'font.size': 8, 'axes.labelsize': 8, 'axes.titlesize': 8, 'xtick.labelsize': 8, 'ytick.labelsize': 8,
    'legend.fontsize': 8, 'axes.edgecolor': AX, 'axes.linewidth': 0.6, 'axes.labelcolor': INK,
    'xtick.color': AX, 'ytick.color': AX, 'xtick.labelcolor': INK, 'ytick.labelcolor': INK,
    'axes.spines.top': False, 'axes.spines.right': False, 'axes.grid': True, 'grid.color': GRID,
    'grid.linewidth': 0.4, 'axes.axisbelow': True, 'lines.linewidth': 1.0, 'legend.frameon': False,
    'ps.fonttype': 42, 'pdf.fonttype': 42, 'savefig.dpi': 600, 'figure.dpi': 150,
    'xtick.major.width': 0.6, 'ytick.major.width': 0.6, 'xtick.major.size': 3, 'ytick.major.size': 3,
    'mathtext.fontset': 'custom', 'mathtext.rm': 'Liberation Sans', 'mathtext.it': 'Liberation Sans:italic',
    'mathtext.bf': 'Liberation Sans:bold', 'mathtext.sf': 'Liberation Sans',
})
E_LIGHT = '#e8a3bf'   # Case E colour blended with white (no transparency in EPS)
E_SHADE = '#f6dbe6'


def save(fig, n, tight=True):
    kw = dict(bbox_inches='tight', pad_inches=0.01) if tight else {}
    for ext in ('eps', 'pdf', 'png'):
        md = {'Creator': None, 'Producer': None} if ext == 'pdf' else None
        fig.savefig(OUT / f'Fig{n}.{ext}', dpi=600 if ext != 'png' else 200, metadata=md, **kw)
    w, h = fig.get_size_inches()
    plt.close(fig)
    print('Fig', n)


def gm(x):
    return float(np.exp(np.mean(np.log(np.asarray(x, dtype=float)))))


def gm_ci(x, n=2000):
    x = np.log(np.asarray(x, dtype=float))
    b = [np.exp(RNG.choice(x, x.size).mean()) for _ in range(n)]
    return float(np.percentile(b, 2.5)), float(np.percentile(b, 97.5))


def panel(ax, s, x=-0.02, y=1.02):
    ax.text(x, y, s, transform=ax.transAxes, fontsize=9, fontweight='bold', va='bottom', ha='right')


# --------------------------------------------------------------------------- Fig 2: lumped model
def spring(ax, x, y0, y1, w=0.18, n=6, lw=0.9):
    L = y1 - y0
    ys = np.linspace(y0 + 0.15 * L, y1 - 0.15 * L, 2 * n + 1)
    xs = [x] + [x + (w if i % 2 else -w) for i in range(1, 2 * n)] + [x]
    ax.plot([x, x], [y0, ys[0]], color=INK, lw=lw)
    ax.plot(xs, ys, color=INK, lw=lw)
    ax.plot([x, x], [ys[-1], y1], color=INK, lw=lw)


def damper(ax, x, y0, y1, w=0.16, lw=0.9, variable=False):
    m = (y0 + y1) / 2
    ax.plot([x, x], [y0, m - 0.12], color=INK, lw=lw)
    ax.plot([x - w, x - w, x + w, x + w], [m + 0.18, m - 0.12, m - 0.12, m + 0.18], color=INK, lw=lw)
    ax.plot([x - 0.7 * w, x + 0.7 * w], [m + 0.02, m + 0.02], color=INK, lw=lw * 1.4)
    ax.plot([x, x], [m + 0.02, y1], color=INK, lw=lw)
    if variable:
        ax.annotate('', xy=(x + 0.33, m + 0.33), xytext=(x - 0.33, m - 0.3),
                    arrowprops=dict(arrowstyle='-|>', color=CC['E'], lw=1.1, mutation_scale=8))


def mass(ax, x, y, w, h, label, sub, fill='#f2f2f2', ec=INK, lw=0.9):
    ax.add_patch(patches.Rectangle((x - w / 2, y), w, h, fc=fill, ec=ec, lw=lw))
    ax.text(x, y + h / 2, label, ha='center', va='center', fontsize=8)
    ax.text(x + w / 2 + 0.08, y + h / 2, '', ha='left')


def coord(ax, x, y, txt):
    ax.annotate('', xy=(x, y + 0.42), xytext=(x, y), arrowprops=dict(arrowstyle='-|>', color=INK, lw=0.8, mutation_scale=7))
    ax.text(x + 0.07, y + 0.26, txt, fontsize=8, va='center', ha='left', style='italic')


def fig_model():
    fig, ax = plt.subplots(figsize=(W1, 112 * MM))
    ax.set_xlim(-1.75, 1.75); ax.set_ylim(-0.35, 7.55); ax.axis('off')
    # road
    xr = np.linspace(-1.4, 1.4, 200)
    yr = 0.06 * np.sin(5 * xr) + 0.04 * np.sin(13 * xr + 1)
    ax.plot(xr, yr, color=INK, lw=0.9)
    for xx in np.linspace(-1.35, 1.35, 16):
        ax.plot([xx, xx - 0.1], [0.06 * np.sin(5 * xx) + 0.04 * np.sin(13 * xx + 1), -0.12 + 0.06 * np.sin(5 * xx)], color=AX, lw=0.5)
    ax.text(-1.45, 0.2, 'Road', fontsize=8, ha='right', va='center')
    coord(ax, 1.25, 0.02, 'z$_r$')
    # tyre
    spring(ax, 0, 0.12, 0.95, w=0.14)
    ax.text(0.25, 0.53, '$k_t$', fontsize=8, va='center')
    mass(ax, 0, 0.95, 1.4, 0.55, 'Wheel and axle  $m_t$', '')
    coord(ax, 0.85, 1.0, 'z$_t$')
    # suspension
    spring(ax, -0.35, 1.5, 2.45); damper(ax, 0.35, 1.5, 2.45)
    ax.text(-0.12, 1.97, '$k_v$', fontsize=8, va='center'); ax.text(0.58, 1.97, '$c_v$', fontsize=8, va='center')
    mass(ax, 0, 2.45, 2.2, 0.55, 'Vehicle bed (rear quarter)  $m_v$', '')
    coord(ax, 1.25, 2.5, 'z$_v$')
    # isolation stage (proposed)
    ax.add_patch(patches.FancyBboxPatch((-1.25, 3.05), 2.5, 0.95, boxstyle='round,pad=0.02,rounding_size=0.06',
                                        fc='#fbeef3', ec=CC['E'], lw=0.8, ls='--'))
    spring(ax, -0.55, 3.0, 4.05); damper(ax, 0.45, 3.0, 4.05, variable=True)
    ax.text(-0.32, 3.52, '$k_s$', fontsize=8, va='center'); ax.text(0.86, 3.4, '$c_s(t)$', fontsize=8, va='center', color=INK)
    for sx in (-1.05, 1.05):
        ax.add_patch(patches.Rectangle((sx - 0.07, 3.0), 0.14, 0.22, fc='#bdbdbd', ec=INK, lw=0.6))
    ax.text(-1.05, 3.31, 'stop', fontsize=8, ha='center', va='bottom')
    mass(ax, 0, 4.05, 2.2, 0.62, 'Platform, crate and payload  $m_p$', '')
    coord(ax, 1.25, 4.1, 'z$_p$')
    # crate wall and packing with gap
    ax.plot([-0.75, -0.75, 0.75, 0.75], [6.7, 4.67, 4.67, 6.7], color=INK, lw=0.9)
    ax.plot([-0.75, 0.75], [6.7, 6.7], color=INK, lw=0.6, ls=(0, (3, 2)))
    spring(ax, -0.25, 4.67, 5.35, w=0.1, n=4); damper(ax, 0.25, 4.67, 5.35, w=0.1)
    ax.text(-0.5, 5.0, '$k_c$', fontsize=8, va='center', ha='right'); ax.text(0.42, 5.0, '$c_c$', fontsize=8, va='center')
    ax.add_patch(patches.Ellipse((0, 5.72), 0.95, 0.72, fc='#ffe2a8', ec=INK, lw=0.9))
    ax.text(0, 5.72, '$m_f$', fontsize=8, ha='center', va='center')
    ax.annotate('', xy=(0.62, 6.68), xytext=(0.62, 6.1), arrowprops=dict(arrowstyle='<->', color=INK, lw=0.7, mutation_scale=6))
    ax.text(0.68, 6.39, 'gap $\\delta$', fontsize=8, va='center')
    coord(ax, -1.25, 5.55, 'z$_f$')
    ax.text(-1.0, 6.95, 'Fruit lifts off and lands\n(unilateral contact $F_c$)', fontsize=8, ha='left', va='bottom')
    save(fig, 2)


# --------------------------------------------------------------------------- Fig 3: control architecture
LH = 3.55   # line pitch [mm] for 8 pt
BOXES = []


def box(ax, x, y, w, h, title, lines=(), fc='#f4f4f4', ec=INK, lw=0.7, top_pad=1.6):
    """Box in millimetre coordinates; title bold, body lines below; checked for overflow after drawing."""
    p = ax.add_patch(patches.FancyBboxPatch((x, y), w, h, boxstyle='round,pad=0,rounding_size=1.2', fc=fc, ec=ec, lw=lw))
    block = 3.0 + (4.1 + (len(lines) - 1) * LH if lines else 0.0)
    ytop = y + h / 2 + block / 2 + 0.3
    ts = [ax.text(x + w / 2, ytop, title, ha='center', va='top', fontsize=8, fontweight='bold')]
    for i, ln in enumerate(lines):
        ts.append(ax.text(x + w / 2, ytop - 4.1 - i * LH, ln, ha='center', va='top', fontsize=8))
    BOXES.append((p, ts, title))
    return (x, y, w, h)


def arrow(ax, p0, p1, color=INK, lw=0.8, ls='-'):
    ax.annotate('', xy=p1, xytext=p0, arrowprops=dict(arrowstyle='-|>', color=color, lw=lw, ls=ls, mutation_scale=7,
                                                     shrinkA=0, shrinkB=0))


def line(ax, xs, ys, color=INK, lw=0.8, ls='-'):
    ax.plot(xs, ys, color=color, lw=lw, ls=ls, solid_capstyle='butt')


def check_fit(fig):
    fig.canvas.draw()
    r = fig.canvas.get_renderer()
    bad = []
    for p, ts, title in BOXES:
        bb = p.get_window_extent(r)
        for t in ts:
            tb = t.get_window_extent(r)
            if tb.x0 < bb.x0 + 1 or tb.x1 > bb.x1 - 1 or tb.y0 < bb.y0 + 1 or tb.y1 > bb.y1 - 1:
                bad.append((title, t.get_text()))
    return bad


def fig_architecture():
    H = 116.0
    fig = plt.figure(figsize=(W2, H * MM))
    ax = fig.add_axes([0, 0, 1, 1]); ax.set_xlim(0, 174); ax.set_ylim(0, H); ax.axis('off')
    BOXES.clear()
    Bl, G, Y, Rd, Gr = '#e4eef9', '#e6f2e8', '#fbeef3', '#fbe4e1', '#f0f0f0'
    c1, c2, c3, c4 = (7, 33), (47, 37), (91, 47), (145, 28)        # (x, width) of the four columns
    # column 1: plant, sensors, operator input
    box(ax, c1[0], 96, c1[1], 18, 'Plant', ['Road $z_r(t)$ \u2192 wheel', '\u2192 bed \u2192 stage \u2192 fruit'], fc=Bl)
    box(ax, c1[0], 54, c1[1], 34.5, 'Sensors, 1 kHz', ['Platform accel.', 'Bed accel.', 'Stage travel', 'Load cells', 'Wheel speed', 'Coil current'], fc=G)
    box(ax, c1[0], 17, c1[1], 21, 'Operator input $\\varphi$', ['Ripeness', 'Crate fill', 'Packing type'], fc=Y)
    arrow(ax, (c1[0] + c1[1] / 2, 96), (c1[0] + c1[1] / 2, 88.5))
    # column 2: estimators
    box(ax, c2[0], 97, c2[1], 17, 'Velocity estimator', ['$\\dot z_p$ and $\\dot z_p-\\dot z_v$', 'filtered integration'], fc=Gr)
    box(ax, c2[0], 76, c2[1], 17, 'Payload estimator', ['$\\hat m_p$ from load cells,', 'then recursive LS'], fc=Gr)
    box(ax, c2[0], 49, c2[1], 22.5, 'Fruit observer', ['Embedded fruit model', 'driven by measured $\\ddot z_p$;', 'predicts landing, closure'], fc=Gr)
    xb = c1[0] + c1[1] + 3.5
    line(ax, [c1[0] + c1[1], xb], [70, 70])
    line(ax, [xb, xb], [60, 105.5])
    for yy in (105.5, 84.5, 60):
        arrow(ax, (xb, yy), (c2[0], yy))
    # column 3: control layers
    L1 = box(ax, c3[0], 97, c3[1], 17, 'Layer 1: skyhook (established)', ['$c=c_{on}$ if $\\dot z_p(\\dot z_p-\\dot z_v)>0$,', 'else max($c_{min}$, $\\alpha\\, c_{on}$)'], fc=Bl)
    L2 = box(ax, c3[0], 79, c3[1], 13.5, 'Layer 2: payload scheduling', ['$c_{on}=2\\zeta\\,(k_s\\,\\hat m_p)^{1/2}$'], fc=Gr)
    L3 = box(ax, c3[0], 40, c3[1], 34, 'Layer 3: fragility scheduling', ['(proposed)', '$\\zeta(\\varphi)$, $\\alpha(\\varphi)$ from offline BRI', 'minimization per fruit class', 'Relative-motion guard:', 'predicted closure or landing', '\u2192 hold $c_{min}$'],
             fc=Y, ec=CC['E'], lw=1.1)
    arrow(ax, (c2[0] + c2[1], 105.5), (c3[0], 105.5))
    arrow(ax, (c2[0] + c2[1], 84.5), (c3[0], 84.5))
    arrow(ax, (c2[0] + c2[1], 60), (c3[0], 60))
    xm = c3[0] + c3[1] / 2
    arrow(ax, (xm, 74), (xm, 79)); ax.text(xm + 1.5, 76.5, '$\\zeta(\\varphi)$, $\\alpha(\\varphi)$', fontsize=8, va='center')
    arrow(ax, (xm, 92.5), (xm, 97)); ax.text(xm + 1.5, 94.75, '$c_{on}$', fontsize=8, va='center')
    # operator input to layer 3 (routed below the fruit observer)
    xo = c3[0] - 3
    line(ax, [c1[0] + c1[1], xo], [27.5, 27.5], color=CC['E'])
    line(ax, [xo, xo], [27.5, 46], color=CC['E'])
    arrow(ax, (xo, 46), (c3[0], 46), color=CC['E'])
    ax.text((c1[0] + c1[1] + xo) / 2, 28.5, '$\\varphi$ (keys K1\u2013K3)', fontsize=8, ha='center', va='bottom')
    # column 4: supervisor, current loop, damper
    box(ax, c4[0], 64, c4[1], 50, 'Supervisor', ['Shock mode', '(bed > 1.5 g)', 'Sensor fault', '\u2192 mid-range $c$', 'Output limit', 'Rate limit'], fc=Gr)
    box(ax, c4[0], 36, c4[1], 22, 'Current loop', ['$c$ \u2192 $i^*$ (map)', 'PI, 20 kHz', 'PWM'], fc=Gr)
    box(ax, c4[0], 13, c4[1], 17, 'MR damper', ['$c_{min}\\leq c_s\\leq c_{max}$', 'lag 5\u201320 ms'], fc=Bl)
    arrow(ax, (c3[0] + c3[1], 105.5), (c4[0], 105.5)); ax.text(c3[0] + c3[1] + 1, 106.3, '$c$', fontsize=8, va='bottom')
    arrow(ax, (c3[0] + c3[1], 67), (c4[0], 67)); ax.text(c3[0] + c3[1] + 1, 67.8, '$c_{min}$', fontsize=8, va='bottom')
    xc = c4[0] + c4[1] / 2
    arrow(ax, (xc, 64), (xc, 58)); arrow(ax, (xc, 36), (xc, 30))
    # fail-safe
    box(ax, c3[0], 13, c3[1], 17, 'Hardware fail-safe', ['Power or PWM loss: zero', 'current, damper at $c_{min}$'], fc=Rd, ec='#b23b2e')
    arrow(ax, (c3[0] + c3[1], 21.5), (c4[0], 21.5), color='#b23b2e', ls='--')
    # damper force back to the plant
    line(ax, [xc, xc], [13, 5])
    line(ax, [xc, 2.5], [5, 5])
    line(ax, [2.5, 2.5], [5, 105])
    arrow(ax, (2.5, 105), (c1[0], 105))
    ax.text(60, 6.0, 'Damper force $F_d=c_s(\\dot z_p-\\dot z_v)$ acts on the isolation stage', fontsize=8, ha='center', va='bottom')
    bad = check_fit(fig)
    if bad:
        print('  overflow:', bad)
    save(fig, 3, tight=False)


# --------------------------------------------------------------------------- Fig 5: mechanism
def fig_mechanism():
    d = {c: pd.read_csv(DATA / f'mech_{c}.csv') for c in ('A', 'D', 'E')}
    ev = {c: pd.read_csv(DATA / f'mech_events_{c}.csv') for c in ('A', 'D', 'E')}
    t0, t1 = 17.9, 18.5
    fig, axs = plt.subplots(4, 1, figsize=(W2, 122 * MM), sharex=True,
                            gridspec_kw=dict(height_ratios=[0.75, 1.25, 1.0, 1.0], hspace=0.16, top=0.95))
    m = (d['D'].t >= t0) & (d['D'].t <= t1)
    t = d['D'].t[m]
    axs[0].axvspan(18.0, 18.09, color='#e5e5e5', lw=0)
    axs[0].plot(t, 1e3 * d['D'].zr[m], color=INK, lw=0.9)
    axs[0].text(18.095, -62, 'pothole', fontsize=8, ha='left', va='center')
    axs[0].set_ylabel('$z_r$ [mm]')
    for c in ('D', 'E'):
        axs[1].plot(t, 1e3 * d[c].rel_disp[m], color=CC[c], lw=1.1)
    axs[1].axhline(6.0, color=AX, lw=0.6, ls='--')
    axs[1].text(t1, 5.85, 'gap $\\delta$ = 6 mm', fontsize=8, ha='right', va='top', color=INK2)
    axs[1].axhline(0.49, color=AX, lw=0.5, ls=':')
    axs[1].text(t1, 0.62, 'contact lost above 0.49 mm', fontsize=8, ha='right', va='bottom', color=INK2)
    lab_xy = {'E': (18.175, 3.3), 'D': (18.215, -1.95)}
    for c in ('D', 'E'):
        e = ev[c][(ev[c].t >= t0) & (ev[c].t <= t1)]
        for tt, en in zip(e.t, e.energy):
            j = (d[c].t - tt).abs().idxmin()
            yy = 1e3 * d[c].rel_disp[j]
            axs[1].plot([tt], [yy], marker=MK[c], ms=5.5, color=CC[c], mec=INK, mew=0.5, ls='none')
            axs[1].annotate(f'landing impact, Case {c}: {1e3 * en:.1f} mJ', (tt, yy), xytext=lab_xy[c], fontsize=8,
                            va='center', ha='left', arrowprops=dict(arrowstyle='-', color=INK2, lw=0.5, shrinkA=1, shrinkB=3))
    axs[1].set_ylabel('$z_f - z_p$ [mm]'); axs[1].set_ylim(-2.7, 6.6)
    ga = d['E'].guard_active[m].astype(bool).to_numpy()
    tt = t.to_numpy()
    if ga.any():
        on = np.where(np.diff(np.r_[0, ga.astype(int), 0]) != 0)[0]
        for a_, b_ in zip(on[::2], on[1::2]):
            axs[2].axvspan(tt[a_], tt[min(b_, len(tt) - 1)], color=E_SHADE, lw=0)
        axs[2].annotate('guard holds $c_{min}$ (Case E)', (tt[on[0]], 2700), xytext=(18.16, 2750), fontsize=8, va='center',
                        arrowprops=dict(arrowstyle='-', color=INK2, lw=0.5))
    for c in ('D', 'E'):
        axs[2].plot(t, d[c].cs[m], color=CC[c], lw=1.0)
    axs[2].set_ylabel('$c_s$ [N s/m]'); axs[2].set_ylim(0, 3200)
    for c in ('A', 'D', 'E'):
        axs[3].plot(t, d[c].ap[m], color=CC[c], lw=0.9 if c == 'A' else 1.0)
    axs[3].set_ylabel('$\\ddot z_p$ [m/s$^2$]'); axs[3].set_xlabel('Time [s]')
    h = [Line2D([], [], color=CC[c], lw=1.2, marker=MK[c] if c != 'A' else None, ms=4.5, mec=INK, mew=0.4) for c in ('A', 'D', 'E')]
    fig.legend(h, [f'Case {LAB[c]}' for c in ('A', 'D', 'E')], ncol=3, loc='lower center', bbox_to_anchor=(0.55, 0.952),
               handlelength=2.0, columnspacing=2.0)
    for a_, s_ in zip(axs, 'abcd'):
        panel(a_, s_, x=-0.075, y=0.82)
    out = pd.DataFrame({'t': t.values, 'zr_mm': 1e3 * d['D'].zr[m].values,
                        **{f'rel_disp_mm_{c}': 1e3 * d[c].rel_disp[m].values for c in ('D', 'E')},
                        **{f'cs_{c}': d[c].cs[m].values for c in ('D', 'E')}, 'guard_active_E': ga,
                        **{f'ap_{c}': d[c].ap[m].values for c in ('A', 'D', 'E')}})
    out.to_csv(DATA / 'Fig5_data.csv', index=False)
    save(fig, 5)


# --------------------------------------------------------------------------- Fig 4: results by road
def fig_by_road():
    df = pd.read_csv(R3 / 'S2.csv')
    a = df[df.case == 'A'].set_index(KEYS)[['total_impact_energy']].rename(columns={'total_impact_energy': 'E_A'})
    df = df.join(a, on=KEYS)
    df['bri'] = (df.total_impact_energy + df.e0_floor) / (df.E_A + df.e0_floor)
    fr = df[df.payload > 0]
    fig, axes = plt.subplots(1, 2, figsize=(W2, 66 * MM))
    rows = []
    for ax, col, lab, cases in ((axes[0], 'rms_accel', 'RMS platform acceleration [m/s$^2$]', 'ABCDE'),
                                (axes[1], 'bri', 'Bruise Risk Index [–] (Case A = 1)', 'BCDE')):
        k = len(cases)
        for j, c in enumerate(cases):
            for i, rd in enumerate('CDE'):
                g = fr[(fr.case == c) & (fr.road == rd)][col]
                mval = gm(g); lo, hi = gm_ci(g)
                x = i + (j - (k - 1) / 2) * 0.15
                ax.errorbar([x], [mval], yerr=[[mval - lo], [hi - mval]], fmt=MK[c], ms=4.5, color=CC[c], mec=INK, mew=0.3,
                            lw=0.9, capsize=0, label=f'Case {LAB[c]}' if i == 0 else None)
                rows.append(dict(panel=col, case=c, road=rd, gm=mval, ci_lo=lo, ci_hi=hi, n=len(g)))
        ax.set_xticks(range(3), [f'Class {r}' for r in 'CDE'])
        ax.set_ylabel(lab); ax.grid(axis='x', visible=False); ax.set_ylim(bottom=0)
    panel(axes[0], 'a', x=-0.1); panel(axes[1], 'b', x=-0.1)
    h, l = axes[0].get_legend_handles_labels()
    fig.legend(h, l, ncol=5, loc='lower center', bbox_to_anchor=(0.5, -0.07), handlelength=1.0, columnspacing=1.2)
    fig.tight_layout(rect=(0, 0.06, 1, 1))
    pd.DataFrame(rows).to_csv(DATA / 'Fig4_data.csv', index=False)
    save(fig, 4)


# --------------------------------------------------------------------------- Fig 6: Case E vs Case D
def fig_forest():
    s2 = A3['stage2']
    con = {r['label']: r for r in s2['contrasts']['bri']}
    pk = {r['packing']: r for r in A3['stage3b']['E_vs_D']}
    d3 = A3['stage3d']['E_vs_D']
    cells = {(c['ripeness'], c['fill']): c for c in s2['E_vs_D_cells']}
    NM = {'FR': 'Fully ripe', 'PR': 'Partially ripe', 'MG': 'Mature green'}
    rows = [('All Stage 2 conditions (loose fill)', con['E vs D']['gm_ratio'], con['E vs D']['ratio_ci'], 'main')]
    for r in ('FR', 'PR', 'MG'):
        for f in ('partial', 'full'):
            c = cells[(r, f)]
            ci = s2['T3']['ratio_ci'] if (r, f) == ('FR', 'partial') else c['ci']
            gmv = s2['T3']['gm_ratio'] if (r, f) == ('FR', 'partial') else c['gm_ratio']
            rows.append((f'{NM[r]}, {"partly filled" if f == "partial" else "full"} crate', gmv, ci, 'cell'))
    rows += [('Packing: no cushioning', pk['none']['gm_ratio'], pk['none']['ratio_ci'], 'p'),
             ('Packing: loose fill', pk['loose']['gm_ratio'], pk['loose']['ratio_ci'], 'p'),
             ('Packing: formed liner', pk['liner']['gm_ratio'], pk['liner']['ratio_ci'], 'p'),
             ('Tomato parameter sets', d3['tomato']['gm_ratio'], d3['tomato']['ratio_ci'], 'p'),
             ('Banana parameter sets', d3['banana']['gm_ratio'], d3['banana']['ratio_ci'], 'p'),
             ('Nominal 50 % payload only (Stage 3e)', A3['stage3e']['E_vs_D']['gm_ratio'], A3['stage3e']['E_vs_D']['ratio_ci'], 'p')]
    fig = plt.figure(figsize=(W2, 92 * MM))
    ax = fig.add_axes([0.272, 0.115, 0.405, 0.875])
    y = np.arange(len(rows))[::-1].astype(float)
    y[1:7] -= 0.4; y[7:] -= 0.8
    out = []
    for yi, (lab, mval, ci, kind) in zip(y, rows):
        sig = ci[1] < 1
        col = CC['E'] if sig else '#8c8c8c'
        ax.plot(ci, [yi, yi], color=col, lw=1.6, solid_capstyle='butt')
        ax.plot([mval], [yi], marker='D' if kind == 'main' else 'o', ms=5.5 if kind == 'main' else 4.5, color=col, mec=INK, mew=0.4)
        ax.text(1.62, yi, f'{mval:.3f} [{ci[0]:.3f}, {ci[1]:.3f}]' + (f'  {100 * (1 - mval):.1f} % lower' if sig else '  CI incl. 1'),
                fontsize=8, va='center', ha='left', color=INK)
        out.append(dict(comparison=lab, gm_ratio=mval, ci_lo=ci[0], ci_hi=ci[1], significant=sig))
    ax.set_yticks(y, [r[0] for r in rows])
    ax.axvline(1.0, color=INK2, lw=0.7)
    ax.set_xlim(0.3, 1.6); ax.set_xlabel('Bruise Risk Index ratio, Case E / Case D (geometric mean, 95 % CI)')
    ax.grid(axis='y', visible=False)
    ax.tick_params(axis='y', length=0)
    pd.DataFrame(out).to_csv(DATA / 'Fig6_data.csv', index=False)
    save(fig, 6, tight=False)


# --------------------------------------------------------------------------- Fig 7: guard ablation
def fig_guard():
    s2 = pd.read_csv(R3 / 'S2.csv')
    g = pd.read_csv(R3 / 'S2G.csv').set_index(KEYS)
    st = json.loads((R3 / 'settings.json').read_text())
    fig, axes = plt.subplots(1, 2, figsize=(W2, 62 * MM), sharey=True)
    rows = []
    for ax, fl, s in zip(axes, ('partial', 'full'), 'ab'):
        e = s2[(s2.case == 'E') & (s2.ripeness == 'FR') & (s2.fill == fl)].set_index(KEYS)
        j = e.join(g[['total_impact_energy']], rsuffix='_t', how='inner')
        k = float(st['guard_classes'][f'FR/{fl}/loose'])
        on, off = (j.total_impact_energy, j.total_impact_energy_t) if k > 0 else (j.total_impact_energy_t, j.total_impact_energy)
        r = np.log10((on + j.e0_floor) / (off + j.e0_floor))
        speeds = sorted(j.index.get_level_values('speed').unique())
        for i, v in enumerate(speeds):
            rv = r[r.index.get_level_values('speed') == v].to_numpy()
            jit = RNG.uniform(-0.18, 0.18, rv.size)
            ax.scatter(np.full(rv.size, i) + jit, rv, s=7, color=E_LIGHT, lw=0)
            ax.plot([i - 0.26, i + 0.26], [rv.mean()] * 2, color=INK, lw=1.4)
            rows += [dict(fill=fl, speed=v, log10_ratio=x) for x in rv]
        ax.axhline(0, color=INK2, lw=0.6)
        ax.set_ylim(-0.75, 0.72)
        ax.set_xticks(range(len(speeds)), [f'{int(v)}' for v in speeds]); ax.set_xlabel('Speed [km/h]')
        gg = A3['stage2']['guard'][fl]
        ax.text(0.02, 0.02, 'Fully ripe fruit, ' + ('partly filled crates' if fl == 'partial' else 'full crates')
                + f'\nGM ratio {gg["gm_ratio"]:.3f} [{gg["ratio_ci"][0]:.3f}, {gg["ratio_ci"][1]:.3f}], n = {gg["n"]}',
                transform=ax.transAxes, fontsize=8, va='bottom')
        ax.grid(axis='x', visible=False); panel(ax, s, x=-0.06 if s == 'a' else -0.02)
    axes[0].set_ylabel('log$_{10}$(impact energy, guard on / off)')
    pd.DataFrame(rows).to_csv(DATA / 'Fig7_data.csv', index=False)
    fig.tight_layout()
    save(fig, 7)


# --------------------------------------------------------------------------- Fig 8: stroke (40 vs 60 mm)
def fig_stroke():
    NM = {'FR': 'FR', 'PR': 'PR', 'MG': 'MG'}
    order = [('FR', 'partial'), ('FR', 'full'), ('PR', 'partial'), ('PR', 'full'), ('MG', 'partial'), ('MG', 'full')]
    c2 = {(c['ripeness'], c['fill']): c for c in A2['stage2']['E_vs_D_cells']}
    c3 = {(c['ripeness'], c['fill']): c for c in A3['stage2']['E_vs_D_cells']}
    fig, axes = plt.subplots(1, 2, figsize=(W2, 64 * MM), gridspec_kw=dict(width_ratios=[2.1, 1]))
    rows = []
    x = np.arange(len(order))
    for k, (cc, lab, col, mk) in enumerate(((c2, '40 mm stroke (Round 2)', '#8c8c8c', 's'), (c3, '60 mm stroke (Round 3, final design)', CC['E'], 'o'))):
        for i, key in enumerate(order):
            c = cc[key]
            xi = i + (k - 0.5) * 0.24
            axes[0].errorbar([xi], [c['gm_ratio']], yerr=[[c['gm_ratio'] - c['ci'][0]], [c['ci'][1] - c['gm_ratio']]], fmt=mk, ms=4.5,
                             color=col, mec=INK, mew=0.3, lw=0.9, label=lab if i == 0 else None)
            rows.append(dict(panel='a', stroke_mm=40 if k == 0 else 60, ripeness=key[0], fill=key[1], gm_ratio=c['gm_ratio'], ci_lo=c['ci'][0], ci_hi=c['ci'][1]))
    axes[0].axhline(1.0, color=INK2, lw=0.6)
    axes[0].set_xticks(x, [f'{NM[r]}\n{"partial" if f == "partial" else "full"}' for r, f in order])
    axes[0].set_ylabel('BRI ratio, Case E / Case D'); axes[0].set_ylim(0.5, 1.12)
    axes[0].legend(loc='lower left', handlelength=1.0)
    axes[0].grid(axis='x', visible=False)
    g2, g3 = A2['stage2']['guard'], A3['stage2']['guard']
    for k, (gg, col, mk) in enumerate(((g2, '#8c8c8c', 's'), (g3, CC['E'], 'o'))):
        for i, fl in enumerate(('partial', 'full')):
            r = gg[fl]
            xi = i + (k - 0.5) * 0.24
            axes[1].errorbar([xi], [r['gm_ratio']], yerr=[[r['gm_ratio'] - r['ratio_ci'][0]], [r['ratio_ci'][1] - r['gm_ratio']]], fmt=mk,
                             ms=4.5, color=col, mec=INK, mew=0.3, lw=0.9)
            rows.append(dict(panel='b', stroke_mm=40 if k == 0 else 60, fill=fl, gm_ratio=r['gm_ratio'], ci_lo=r['ratio_ci'][0], ci_hi=r['ratio_ci'][1]))
    axes[1].axhline(1.0, color=INK2, lw=0.6)
    axes[1].set_xticks([0, 1], ['FR partial', 'FR full']); axes[1].set_xlim(-0.6, 1.6)
    axes[1].set_ylabel('Impact energy, guard on / off'); axes[1].grid(axis='x', visible=False)
    panel(axes[0], 'a', x=-0.08); panel(axes[1], 'b', x=-0.2)
    pd.DataFrame(rows).to_csv(DATA / 'Fig8_data.csv', index=False)
    fig.tight_layout()
    save(fig, 8)


# --------------------------------------------------------------------------- Fig 9: Monte Carlo
def fig_mc():
    df = pd.read_csv(R3 / 'S3a.csv')
    fig, axes = plt.subplots(1, 2, figsize=(W2, 62 * MM))
    rows = []
    labels = []
    for i, (sc, g) in enumerate(sorted(df.groupby('mc'))):
        w = g.pivot_table(index='sample', columns='case', values='total_impact_energy')
        e0 = g.pivot_table(index='sample', columns='case', values='e0_floor')
        rb = ((w.E + e0.E) / (w.D + e0.D)).to_numpy()
        wp = g.pivot_table(index='sample', columns='case', values='peak_accel')
        rp = (wp.E / wp.D).to_numpy()
        for ax, r in ((axes[0], rb), (axes[1], rp)):
            jit = RNG.uniform(-0.2, 0.2, r.size)
            ax.scatter(np.full(r.size, i) + jit, r, s=6, facecolors='none', edgecolors=CC['E'], lw=0.4)
            ax.plot([i - 0.28, i + 0.28], [gm(r)] * 2, color=INK, lw=1.4)
        rows += [dict(scenario=sc, sample=int(s), bri_ratio=b, peak_ratio=p) for s, b, p in zip(w.index, rb, rp)]
        labels.append(sc)
    axes[0].set_yscale('log'); axes[0].axhline(1.0, color=INK2, lw=0.6)
    axes[1].axhline(1.0, color=INK2, lw=0.6); axes[1].axhline(1.10, color=INK2, lw=0.6, ls='--')
    axes[1].text(3.62, 1.10, '1.10', fontsize=8, ha='left', va='center', clip_on=False)
    axes[0].set_ylabel('BRI ratio, Case E / Case D'); axes[1].set_ylabel('Peak acceleration ratio, E / D')
    for ax, s in zip(axes, 'ab'):
        ax.set_xticks(range(4), labels); ax.grid(axis='x', visible=False); panel(ax, s, x=-0.12)
    pd.DataFrame(rows).to_csv(DATA / 'Fig9_data.csv', index=False)
    fig.tight_layout()
    save(fig, 9)


# --------------------------------------------------------------------------- Fig 10: trade-off and probe
def fig_tradeoff():
    cv = pd.DataFrame(A3['stage3c']['curve'])
    s3c = pd.read_csv(R3 / 'S3c.csv'); sw = pd.read_csv(R3 / 'S3dS.csv')
    fig, axes = plt.subplots(1, 2, figsize=(W2, 62 * MM))
    r = cv.gm_rms / cv.gm_rms.min(); b = cv.gm_bri / cv.gm_bri.min()
    axes[0].plot(cv.zeta, r, marker='o', ms=3.5, color='#2a78d6', lw=1.2, label='RMS platform acceleration')
    axes[0].plot(cv.zeta, b, marker='s', ms=3.5, color='#eb6834', lw=1.2, label='Bruise Risk Index')
    axes[0].set_xlabel('Stage damping ratio ζ (Case D law)'); axes[0].set_ylabel('Geometric mean / minimum')
    axes[0].set_yscale('log'); axes[0].legend(loc='upper right')
    axes[0].set_yticks([1, 2, 5, 10, 20], ['1', '2', '5', '10', '20']); axes[0].minorticks_off()
    cv[['zeta', 'gm_rms', 'gm_bri']].to_csv(DATA / 'Fig10a_data.csv', index=False)
    gD = s3c[s3c.road == 'D']
    rows = []
    for nm, g, col, mk in (('Mango', gD, '#2a78d6', 'o'), ('Banana', sw[sw.commodity == 'banana'], '#eb6834', 's'),
                           ('Tomato', sw[sw.commodity == 'tomato'], '#1baf7a', '^')):
        yv = g.groupby('zeta').peak_rel_disp.apply(gm)
        axes[1].plot(yv.index, 1e3 * yv.values, marker=mk, ms=3.5, lw=1.2, color=col, label=nm)
        z = A3['stage3d']['sweep'][nm.split()[0].lower()]['z_opt'] if not nm.startswith('Mango') else A3['stage3d']['z_mango_D']
        axes[1].plot([z], [1e3 * yv.loc[z]], marker=mk, ms=7, mfc='none', mec=INK, lw=0)
        rows += [dict(series=nm, zeta=zz, peak_rel_disp_mm=1e3 * vv) for zz, vv in yv.items()]
    axes[1].set_xlabel('Stage damping ratio ζ (Case D law)'); axes[1].set_ylabel('Peak relative fruit displacement [mm]')
    axes[1].set_ylim(0, 8.2); axes[1].legend(loc='upper right', ncol=3, handlelength=1.4, columnspacing=1.0)
    for ax, s in zip(axes, 'ab'):
        panel(ax, s, x=-0.1)
    pd.DataFrame(rows).to_csv(DATA / 'Fig10b_data.csv', index=False)
    fig.tight_layout()
    save(fig, 10)


if __name__ == '__main__':
    import sys
    which = sys.argv[1:] or ['model', 'architecture', 'mechanism', 'by_road', 'forest', 'guard', 'stroke', 'mc', 'tradeoff']
    for w in which:
        globals()['fig_' + w]()
