"""Figures 3 to 9, 13 and 15 of the article (Arial-type lettering 8-9 pt, 174 mm wide, no titles in artwork).

Run from this folder, with Online Resource 3 unpacked beside it as ../ESM_3:  python figures.py
Writes journal_figures/Fig<N>.eps, .pdf and .png. Figures 1, 2, 10 to 12, 14 and 16 come from Online Resource 2.
"""
from pathlib import Path
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from matplotlib import patches
from matplotlib.colors import LinearSegmentedColormap
from compare import *

OUT = Path('journal_figures'); OUT.mkdir(exist_ok=True)
MM = 1 / 25.4
W2 = 174 * MM
INK, INK2, GRID, AX = '#111111', '#3a3a3a', '#dddddd', '#555555'
CC = {'A': '#2a78d6', 'B': '#eb6834', 'C': '#1baf7a', 'D': '#c98a00', 'E': '#d6578a'}
MK = {'A': 'o', 'B': 's', 'C': '^', 'D': 'D', 'E': 'v'}
LAB = {'A': 'A rigid', 'B': 'B passive', 'C': 'C skyhook', 'D': 'D payload-adaptive', 'E': 'E proposed'}
LS = {'B': (0, (4, 1.5)), 'D': '-', 'E': (0, (1.2, 1.0))}
LOW, TIE, HIGH = '#d6578a', '#b8b8b8', '#2a78d6'
plt.rcParams.update({
    'font.family': 'sans-serif', 'font.sans-serif': ['Liberation Sans', 'Arial', 'Helvetica'],
    'font.size': 8, 'axes.labelsize': 8, 'axes.titlesize': 8, 'xtick.labelsize': 8, 'ytick.labelsize': 8,
    'legend.fontsize': 8, 'axes.edgecolor': AX, 'axes.linewidth': 0.6, 'axes.labelcolor': INK,
    'xtick.color': AX, 'ytick.color': AX, 'xtick.labelcolor': INK, 'ytick.labelcolor': INK,
    'axes.spines.top': False, 'axes.spines.right': False, 'axes.grid': True, 'grid.color': GRID,
    'grid.linewidth': 0.4, 'axes.axisbelow': True, 'lines.linewidth': 1.1, 'legend.frameon': False,
    'ps.fonttype': 42, 'pdf.fonttype': 42, 'xtick.major.width': 0.6, 'ytick.major.width': 0.6,
    'xtick.major.size': 3, 'ytick.major.size': 3, 'mathtext.fontset': 'custom', 'mathtext.rm': 'Liberation Sans',
    'mathtext.it': 'Liberation Sans:italic', 'mathtext.bf': 'Liberation Sans:bold', 'mathtext.sf': 'Liberation Sans'})


def save(fig, n, tight=True):
    kw = dict(bbox_inches='tight', pad_inches=0.01) if tight else {}
    for ext in ('eps', 'pdf', 'png'):
        md = {'Creator': None, 'Producer': None, 'CreationDate': None} if ext == 'pdf' else None
        fig.savefig(OUT / f'Fig{n}.{ext}', dpi=600 if ext != 'png' else 300, metadata=md, **kw)
    plt.close(fig); print('Fig', n)


def pair(h=62):
    fig, ax = plt.subplots(1, 2, figsize=(W2, h * MM))
    for z, s in zip(ax, 'ab'):
        z.text(-0.12, 1.02, s, transform=z.transAxes, fontsize=9, fontweight='bold', va='bottom', ha='right')
    return fig, ax


# ---------------------------------------------------------------- diagrams (coordinates in millimetres)
BL, GN, PK, RD, GR = '#e4eef9', '#e6f2e8', '#fbeef3', '#fbe4e1', '#f0f0f0'


def box(ax, x, y, w, h, lines, fc=GR, ec=INK, lw=0.7, r=1.2, bold=True):
    ax.add_patch(patches.FancyBboxPatch((x - w / 2, y - h / 2), w, h, boxstyle=f'round,pad=0,rounding_size={r}', fc=fc, ec=ec, lw=lw))
    for i, s in enumerate(lines):
        ax.text(x, y + (len(lines) - 1) * 1.9 - i * 3.8, s, ha='center', va='center', fontsize=8,
                fontweight='bold' if bold and i == 0 else 'normal')


def arrow(ax, *pts, color=INK, ls='-', lw=0.8):
    for p, q in zip(pts[:-2], pts[1:-1]):
        ax.plot([p[0], q[0]], [p[1], q[1]], color=color, lw=lw, ls=ls, solid_capstyle='butt')
    ax.annotate('', xy=pts[-1], xytext=pts[-2], arrowprops=dict(arrowstyle='-|>', color=color, lw=lw, ls=ls,
                                                              mutation_scale=7, shrinkA=0, shrinkB=0))


def canvas(H):
    fig = plt.figure(figsize=(W2, H * MM)); ax = fig.add_axes([0, 0, 1, 1])
    ax.set_xlim(0, 174); ax.set_ylim(0, H); ax.axis('off'); return fig, ax


def fig_paths():
    fig, ax = canvas(76)
    X = [21, 65, 109, 153]; Y = [64, 38, 12]; w, h = 34, 16
    box(ax, X[0], Y[0], w, h, ['Road profile', '$z_r(vt)$'], BL)
    box(ax, X[1], Y[0], w, h, ['Plant', 'Wheel, bed, tray', 'and fruit'], BL)
    box(ax, X[2], Y[0], w, h, ['Sensors, 1 kHz', '$a_v$, $a_p$, $s$'], GN)
    box(ax, X[3], Y[0], w, h, ['Estimators', 'Velocity and mass'], GR)
    box(ax, X[3], Y[1], w, h, ['Class lookup', '$\\varphi$ \u2192 $\\zeta$, $\\alpha$, $k$'], PK, CC['E'], 1.1)
    box(ax, X[2], Y[1], w, h, ['Fruit predictor', '$T_h$ = 20 ms'], PK, CC['E'], 1.1)
    box(ax, X[3], Y[2], w, h, ['Skyhook law', '$c_{base}$'], BL)
    box(ax, X[2], Y[2], w, h, ['Guard and supervision'], GR)
    box(ax, X[1], Y[2], w, h, ['Delayed damper', '$\\tau_a$ = 10 ms'], BL)
    box(ax, X[0], Y[1], w, h, ['Scoring only', '$v_j$, $E_j$, travel'], RD, '#b23b2e')
    a, b = w / 2, h / 2
    for i in range(3): arrow(ax, (X[i] + a, Y[0]), (X[i + 1] - a, Y[0]))
    arrow(ax, (X[2], Y[0] - b), (X[2], Y[1] + b))
    arrow(ax, (X[3] - a, Y[1]), (X[2] + a, Y[1]), color=CC['E'])
    arrow(ax, (X[3], Y[1] - b), (X[3], Y[2] + b), color=CC['E'])
    arrow(ax, (X[3] + a, Y[0]), (172.5, Y[0]), (172.5, Y[2]), (X[3] + a, Y[2]))
    arrow(ax, (X[3] - a, Y[2]), (X[2] + a, Y[2]))
    arrow(ax, (X[2], Y[1] - b), (X[2], Y[2] + b), color=CC['E'])
    arrow(ax, (X[2] - a, Y[2]), (X[1] + a, Y[2]))
    arrow(ax, (X[1], Y[2] + b), (X[1], Y[0] - b)); ax.text(X[1] + 1.5, Y[1], '$F_d$', fontsize=8, va='center')
    arrow(ax, (X[1] - a + 4, Y[0] - b), (X[1] - a + 4, 51), (X[0], 51), (X[0], Y[1] + b), color='#b23b2e', ls='--')
    save(fig, 3, False)


def fig_tick():
    fig, ax = canvas(122); x = 87
    def gate(y, lines):
        ax.add_patch(patches.Polygon([(x - 29, y), (x, y + 11), (x + 29, y), (x, y - 11)], closed=True, fc='#fff6df', ec=INK, lw=0.7))
        for i, s in enumerate(lines): ax.text(x, y + 1.9 - 3.8 * i, s, fontsize=8, ha='center', va='center')
    box(ax, x, 116, 34, 8, ['Start tick'], GN, r=3.9)
    box(ax, x, 101, 58, 11, ['Update estimates and', 'compute baseline damping'], GR, bold=False)
    gate(80, ['New trigger and', 'timer expired?'])
    box(ax, 148, 80, 34, 12, ['Start 20 ms', 'release timer'], PK, CC['E'], 1.1, bold=False)
    gate(48, ['Timer active and', '|$s$| \u2264 0.6 $s_{max}$?'])
    box(ax, 148, 48, 34, 12, ['Select $c_{min}$'], PK, CC['E'], 1.1, bold=False)
    box(ax, 26, 48, 34, 12, ['Keep baseline', 'damping'], GR, bold=False)
    box(ax, x, 22, 76, 11, ['Apply shock and fault priorities,', 'then limit the command'], GR, bold=False)
    box(ax, x, 6, 34, 8, ['End tick'], GN, r=3.9)
    arrow(ax, (x, 112), (x, 106.5)); arrow(ax, (x, 95.5), (x, 91)); arrow(ax, (x, 69), (x, 59))
    arrow(ax, (x + 29, 80), (131, 80), color=CC['E']); ax.text(x + 36, 81, 'Yes', fontsize=8, ha='center', va='bottom')
    arrow(ax, (148, 74), (148, 64), (x, 64), (x, 59), color=CC['E']); ax.text(x - 1.5, 66.5, 'No', fontsize=8, ha='right', va='center')
    arrow(ax, (x + 29, 48), (131, 48), color=CC['E']); ax.text(x + 36, 49, 'Yes', fontsize=8, ha='center', va='bottom')
    arrow(ax, (x - 29, 48), (43, 48)); ax.text(x - 36, 49, 'No', fontsize=8, ha='center', va='bottom')
    arrow(ax, (26, 42), (26, 22), (49, 22)); arrow(ax, (148, 42), (148, 22), (125, 22), color=CC['E'])
    arrow(ax, (x, 16.5), (x, 10))
    save(fig, 4, False)


# ---------------------------------------------------------------- plots
def fig_road():
    fig, ax = pair(66); g = pd.read_csv(p + 'table_s2_by_road_case.csv')
    for z, col, cs, lab in ((ax[0], 'gm_rms', 'ABCDE', 'RMS platform acceleration [m/s$^2$]'), (ax[1], 'gm_bri', 'BCDE', 'Impact index [\u2013] (Case A = 1)')):
        for j, c in enumerate(cs):
            q_ = g[g.case == c].set_index('road').loc[list('CDE')]
            z.plot(np.arange(3) + (j - (len(cs) - 1) / 2) * 0.15, q_[col], MK[c], ms=5, color=CC[c], mec=INK, mew=0.4, label=f'Case {LAB[c]}')
        z.set_xticks(range(3), [f'Class {k}' for k in 'CDE']); z.set_ylabel(lab); z.grid(axis='x', visible=False); z.set_ylim(bottom=0); z.set_xlim(-.5, 2.5)
    h, l = ax[0].get_legend_handles_labels()
    fig.legend(h, l, ncol=5, loc='lower center', bbox_to_anchor=(0.5, -0.07), handlelength=1.0, columnspacing=1.2)
    fig.tight_layout(rect=(0, 0.06, 1, 1)); save(fig, 5)


def fig_tail():
    fig, ax = pair()
    for c in 'BDE':
        x = np.sort(np.concatenate([json.loads(v) for v in d[d.case == c].impact_energies]) * 1e3)
        for z, y in zip(ax, (np.arange(len(x), 0, -1), x[::-1].cumsum()[::-1] / 1e3)):
            z.loglog(x, y, color=CC[c], ls=LS[c], label=f'Case {LAB[c]}', lw=1.3)
    ax[0].set_ylabel('Events at or above level'); ax[1].set_ylabel('Cumulative energy [J]')
    for z in ax: z.set_xlabel('Event energy [mJ]')
    h, l = ax[0].get_legend_handles_labels()
    fig.legend(h, l, ncol=3, loc='lower center', bbox_to_anchor=(0.5, -0.07), handlelength=2.4)
    fig.tight_layout(rect=(0, 0.06, 1, 1)); save(fig, 6)


def fig_map():
    fig, ax = pair(56)
    A = np.exp(r.groupby(level=['road', 'speed']).mean()).unstack(); B = 100 * (a > 1.1).groupby(level=['road', 'speed']).mean().unstack()
    for z, v, hi, fmt, lab in ((ax[0], A, '#1f5fae', '.2f', 'Index ratio, E / D'), (ax[1], B, '#c2447a', '.0f', 'Pairs with peak ratio > 1.10 [%]')):
        m = v.values; lo_, hi_ = m.min(), m.max()
        cm = LinearSegmentedColormap.from_list('c', ['#f4f7fb' if hi == '#1f5fae' else '#fcf3f7', hi])
        for (i, j), x in np.ndenumerate(m):
            k = (x - lo_) / (hi_ - lo_)
            z.add_patch(patches.Rectangle((j - .5, i - .5), 1, 1, fc=cm(k), ec='white', lw=1))
            z.text(j, i, format(x, fmt), ha='center', va='center', color='white' if k > .55 else INK)
        z.set(xlim=(-.5, 3.5), ylim=(2.5, -.5), xticks=range(4), xticklabels=['10', '20', '30', '40'], yticks=range(3), yticklabels=[f'Class {c}' for c in 'CDE'], xlabel='Speed [km/h]')
        z.grid(False); z.tick_params(length=0); z.text(1, 1.02, lab, transform=z.transAxes, ha='right', va='bottom')
        for s in z.spines.values(): s.set_visible(False)
    fig.tight_layout(); save(fig, 7)


def fig_limits():
    fig, ax = pair()
    for mask, c, l, s in ((r < 0, LOW, 'Index lower', '-'), (r == 0, '#777777', 'Tied', (0, (1.2, 1))), (r > 0, HIGH, 'Index higher', (0, (4, 1.5)))):
        x = np.sort(a[mask]); ax[0].plot(x, np.arange(len(x), 0, -1), color=c, ls=s, label=l, lw=1.3)
    ax[0].axvline(1.1, color=INK2, lw=.7, ls='--'); ax[0].text(1.115, 690, '1.10', va='top')
    ax[0].set(xlabel='Peak acceleration ratio, E / D', ylabel='Pairs at or above level', xlim=(.5, 1.8), ylim=(0, 700)); ax[0].legend(loc='center right')
    for c in 'BDE':
        x = np.sort(w.peak_travel[c] * 1e3); ax[1].plot(x, 100 * np.arange(len(x), 0, -1) / len(x), color=CC[c], ls=LS[c], label=f'Case {LAB[c]}', lw=1.3)
    ax[1].axvline(60, color=INK2, lw=.7, ls='--'); ax[1].text(59.6, 1, '60 mm', va='bottom', ha='right')
    ax[1].set(xlim=(45, 77), ylim=(0, 45), xlabel='Peak stage travel [mm]', ylabel='Runs at or above level [%]'); ax[1].legend(loc='upper right')
    fig.tight_layout(); save(fig, 8)


def fig_seed():
    fig, ax = pair(); xx = np.geomspace(1.5, 1500, 100)
    for sel, c, l, m, s in ((np.ones(len(r), bool), CC['E'], 'All conditions', 'v', '-'), (t, CC['A'], 'Fully ripe, partly filled', 'o', (0, (4, 1.5)))):
        v = np.exp(r[sel].groupby(level='seed').mean()); ax[0].plot(v.index, v, color=c, ls=s, marker=m, ms=5, mec=INK, mew=.4, label=l)
        ax[1].semilogx(xx, [gm(np.log((U.E[sel] + x * 1e-6) / (U.D[sel] + x * 1e-6))) for x in xx], color=c, ls=s, lw=1.3, label=l)
    ax[0].axhline(1, color=INK2, lw=.6); ax[0].set(xlabel='Road seed', ylabel='Index ratio, E / D', ylim=(.5, 1.05), xticks=range(3001, 3006))
    ax[1].axvline(15, color=INK2, lw=.7, ls='--'); ax[1].text(16.5, .892, '15 \u00b5J', va='top')
    ax[1].set(xlabel='Added energy floor [\u00b5J]', ylabel='Index ratio, E / D', ylim=(.70, .90))
    h, l = ax[0].get_legend_handles_labels(); fig.legend(h, l, ncol=2, loc='lower center', bbox_to_anchor=(0.5, -0.07), handlelength=2.4)
    fig.tight_layout(rect=(0, 0.06, 1, 1)); save(fig, 9)


def fig_tire():
    fig, ax = pair()
    for z, k, lab in ((ax[0], 'ED', 'Index ratio, E / D'), (ax[1], 'guard', 'Index ratio, guard on / off')):
        for i, (x, c, l) in enumerate(((L, '#b9cfe8', 'Linear tire'), (N, CC['E'], 'Unilateral tire'))):
            y = ratios(x)[k]; v = np.exp([y.mean(), *y.groupby(level='road').mean(), *y.groupby(level='fill').mean()])
            z.bar(np.arange(6) + .18 * (2 * i - 1), v, .34, color=c, ec=INK, lw=.4, label=l)
        z.axhline(1, color=INK2, lw=.7, ls='--'); z.grid(axis='x', visible=False)
        z.set(xticks=range(6), xticklabels=['All', 'Class C', 'Class D', 'Class E', 'Full', 'Partial'], ylim=(0, 1.2), ylabel=lab)
    h, l = ax[0].get_legend_handles_labels(); fig.legend(h, l, ncol=2, loc='lower center', bbox_to_anchor=(0.5, -0.07), handlelength=1.4)
    fig.tight_layout(rect=(0, 0.06, 1, 1)); save(fig, 13)


def fig_mc():
    fig, ax = pair(); g = pd.read_csv('../ESM_3/figure_data/Fig9_data.csv'); left = np.zeros(4)
    for arr, c, l, tc in ((g.bri_ratio < 1, LOW, 'Index lower', 'white'), (g.bri_ratio == 1, '#d4d4d4', 'Tied', INK), (g.bri_ratio > 1, HIGH, 'Index higher', 'white')):
        y = arr.groupby(g.scenario).sum().values; ax[0].barh(range(4), y, left=left, color=c, ec=INK, lw=.4, label=l, height=.6)
        for i, x in enumerate(y): ax[0].text(left[i] + x / 2, i, str(x), ha='center', va='center', color=tc)
        left += y
    ax[0].set(yticks=range(4), yticklabels=['MC1', 'MC2', 'MC3', 'MC4'], ylim=(3.5, -.95), xlim=(0, 200), xlabel='Number of trials'); ax[0].grid(axis='y', visible=False)
    ax[0].legend(ncol=3, loc='upper center', handlelength=1.1, columnspacing=1.2, borderaxespad=.1)
    for (n, x), c, s in zip(g.groupby('scenario'), (CC['A'], CC['B'], CC['C'], CC['E']), ('-', (0, (4, 1.5)), (0, (1.2, 1)), (0, (5, 1.2, 1, 1.2)))):
        ax[1].plot(np.sort(x.peak_ratio), np.arange(1, 201) / 2, color=c, ls=s, label=n, lw=1.3)
    ax[1].axvline(1.1, color=INK2, lw=.7, ls='--'); ax[1].text(1.115, 3, '1.10', va='bottom')
    ax[1].set(xlabel='Peak acceleration ratio, E / D', ylabel='Cumulative share [%]', ylim=(0, 102)); ax[1].legend(loc='upper left')
    fig.tight_layout(); save(fig, 15)


if __name__ == '__main__':
    fig_paths(); fig_tick(); fig_road(); fig_tail(); fig_map(); fig_limits(); fig_seed(); fig_tire(); fig_mc()
