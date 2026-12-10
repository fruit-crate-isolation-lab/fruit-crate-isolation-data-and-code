"""Fig. 1 of the article: pictorial views (a) installed on the light truck, (b) cut-away of the isolation platform.

Combines the two SVG drawings, removes in-art notes (moved to the caption), sets lettering to
about 8 pt at 174 mm print width, adds panel letters, and writes vector PDF/EPS plus 600-dpi TIFF/PNG.
First run, inside scripts/journal/pictorials:  mkdir out; python fig_installed.py; python fig_platform.py
Requires playwright (Chromium) and poppler-utils (pdftocairo, pdftops) and ImageMagick (convert).
"""
import re
import subprocess
from pathlib import Path
from playwright.sync_api import sync_playwright

HERE = Path(__file__).resolve().parent
SRC = HERE / 'pictorials' / 'out'          # SVGs written by pictorials/fig_installed.py and fig_platform.py
OUT = HERE.parents[1] / 'journal_figures'
W = 1800.0
FS = {'27.0': '30.0', '28.0': '31.0'}


def body(svg: str, crop_h: float) -> str:
    inner = re.sub(r'^<svg[^>]*>', '', svg.strip())
    inner = re.sub(r'</svg>\s*$', '', inner)
    # drop the italic notes and the small in-art battery label
    inner = re.sub(r'<text[^>]*font-size="19\.0"[^>]*>.*?</text>', '', inner, flags=re.S)
    inner = re.sub(r'<text[^>]*font-size="17\.0"[^>]*>.*?</text>', '', inner, flags=re.S)
    for a, b in FS.items():
        inner = inner.replace(f'font-size="{a}"', f'font-size="{b}"')
    # hairlines: at least 1.1 px (0.106 mm at 174 mm print width)
    inner = re.sub(r'stroke-width="([\d.]+)"',
                   lambda m: 'stroke-width="%s"' % (m.group(1) if float(m.group(1)) == 0 or float(m.group(1)) >= 1.1 else '1.1'), inner)
    # make the background rect fit the crop
    inner = inner.replace('<rect width="100%" height="100%" fill="#ffffff"/>', '', 1)
    return inner


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    a = (SRC / 'fig_installed.svg').read_text()
    b = (SRC / 'fig_platform.svg').read_text()
    ha, hb = 925.0, 1000.0
    # unique ids for the second drawing's gradients
    b = re.sub(r'id="cg(\d+)"', r'id="pg\1"', b)
    b = re.sub(r'url\(#cg(\d+)\)', r'url(#pg\1)', b)
    off_a, off_b = 45.0, 45.0 + ha + 40.0
    H = off_b + hb - 30.0
    lab = ("<text x='{x}' y='{y}' font-family=\"Arial, 'Liberation Sans', Helvetica, sans-serif\" font-size='36' "
           "font-weight='bold' fill='#000'>{s}</text>")
    svg = (f'<svg xmlns="http://www.w3.org/2000/svg" width="{W:.0f}" height="{H:.0f}" viewBox="0 0 {W:.0f} {H:.0f}">'
           f'<rect width="100%" height="100%" fill="#ffffff"/>'
           f'<g transform="translate(0,{off_a - 40:.0f})"><svg x="0" y="0" width="{W:.0f}" height="{ha:.0f}" viewBox="0 0 {W:.0f} {ha:.0f}" overflow="hidden">{body(a, ha)}</svg></g>'
           f'<g transform="translate(0,{off_b - 70:.0f})"><svg x="0" y="0" width="{W:.0f}" height="{hb:.0f}" viewBox="0 0 {W:.0f} {hb:.0f}" overflow="hidden">{body(b, hb)}</svg></g>'
           + lab.format(x=8, y=40, s='a') + lab.format(x=8, y=off_b - 4, s='b') + '</svg>')
    (OUT / 'Fig1_source.svg').write_text(svg)
    wmm = 174.0
    hmm = wmm * H / W
    html = (f'<html><head><style>@page{{size:{wmm}mm {hmm:.2f}mm;margin:0}}html,body{{margin:0;padding:0}}'
            f'body>svg{{display:block;width:{wmm}mm;height:{hmm:.2f}mm}}</style></head><body>{svg}</body></html>')
    with sync_playwright() as p:
        br = p.chromium.launch()
        pg = br.new_page()
        pg.set_content(html)
        pg.wait_for_timeout(300)
        pg.pdf(path=str(OUT / 'Fig1_raw.pdf'), width=f'{wmm}mm', height=f'{hmm:.2f}mm', print_background=True,
               margin=dict(top='0', bottom='0', left='0', right='0'))
        br.close()
    # strip producer/creator metadata by re-writing through pdftocairo, then EPS and rasters
    subprocess.run(['pdftocairo', '-pdf', str(OUT / 'Fig1_raw.pdf'), str(OUT / 'Fig1.pdf')], check=True)
    (OUT / 'Fig1_raw.pdf').unlink()
    subprocess.run(['pdftops', '-eps', '-level3', str(OUT / 'Fig1.pdf'), str(OUT / 'Fig1.eps')], check=True)
    subprocess.run(['pdftocairo', '-png', '-r', '600', '-singlefile', str(OUT / 'Fig1.pdf'), str(OUT / 'Fig1_600')], check=True)
    subprocess.run(['convert', str(OUT / 'Fig1_600.png'), '-alpha', 'off', '-units', 'PixelsPerInch', '-density', '600',
                    '-compress', 'lzw', str(OUT / 'Fig1.tif')], check=True)
    subprocess.run(['pdftocairo', '-png', '-r', '200', '-singlefile', str(OUT / 'Fig1.pdf'), str(OUT / 'Fig1')], check=True)
    (OUT / 'Fig1_600.png').unlink()
    print('Fig1', f'{wmm} x {hmm:.1f} mm')


if __name__ == '__main__':
    main()
