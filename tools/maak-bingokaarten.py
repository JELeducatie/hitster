#!/usr/bin/env python3
"""Maakt een PDF met unieke Hitster-bingokaarten (A4, een kaart per pagina).
Gebruik:  python3 maak-bingokaarten.py [A|B] [aantal]     (standaard: A 35)
Kaart nummer N is altijd dezelfde kaart (vaste seed), dus opnieuw genereren geeft dezelfde kaarten."""
import sys, random, subprocess, html, os, tempfile

SIDE = (sys.argv[1] if len(sys.argv) > 1 else 'A').upper()
N = int(sys.argv[2]) if len(sys.argv) > 2 else 35
HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

CATS = {
 'A': [('green', '🎤', 'groep / solo', 'Groep of soloartiest?'),
       ('pink', '?', 'vóór 2000?', 'Vóór 2000? (ja of nee)'),
       ('yellow', '4', '± 4 jaar', 'Jaar, max. 4 ernaast'),
       ('purple', "0's", 'decennium', 'Decennium'),
       ('cyan', '2', '± 2 jaar', 'Jaar, max. 2 ernaast')],
 'B': [('green', '♫', 'titel', 'Songtitel'),
       ('pink', '◎', 'exact jaar', 'Exact jaar'),
       ('yellow', '🎤', 'artiest', 'Groep of zanger(es)'),
       ('purple', "0's", 'decennium', 'Decennium'),
       ('cyan', '3', '± 3 jaar', 'Jaar, max. 3 ernaast')],
}[SIDE]
COLORS = [c[0] for c in CATS]
INFO = {c[0]: c for c in CATS}

LINES = [[r*5+c for c in range(5)] for r in range(5)] + [[r*5+c for r in range(5)] for c in range(5)] \
      + [[0, 6, 12, 18, 24], [4, 8, 12, 16, 20]]

def make_card(seed):
    rnd = random.Random(seed * 7919 + (1 if SIDE == 'B' else 0))
    for _ in range(10000):
        a = [c for c in COLORS for _ in range(5)]
        rnd.shuffle(a)
        if all(len({a[i] for i in l}) >= 3 for l in LINES):
            return tuple(a)
    raise SystemExit('geen geldige kaart gevonden')

cards, seen, seed = [], set(), 0
while len(cards) < N:
    seed += 1
    c = make_card(seed)
    if c not in seen:
        seen.add(c); cards.append(c)

CSS = """
@page{size:A4;margin:0}
*{box-sizing:border-box}
html,body{margin:0;padding:0;font-family:-apple-system,'Helvetica Neue',Arial,sans-serif;color:#111}
.page{width:210mm;height:297mm;padding:9mm 11mm 8mm;page-break-after:always;position:relative;overflow:hidden}
.head{display:flex;justify-content:space-between;align-items:flex-end;border-bottom:.6mm solid #111;padding-bottom:1.5mm;margin-bottom:3mm}
.title{font-size:8mm;font-weight:900;letter-spacing:.5mm}
.nr{font-size:6mm;font-weight:800}
.naam{font-size:4mm;margin-left:6mm;flex:1;border-bottom:.3mm solid #111;height:6mm;max-width:70mm;position:relative}
.naam span{position:absolute;left:0;top:-3mm;font-size:2.6mm;color:#555}
.top{display:flex;gap:6mm;height:103mm}
.grid{display:grid;grid-template-columns:repeat(5,17.6mm);grid-template-rows:repeat(5,17.6mm);gap:1.3mm;width:92.4mm;height:92.4mm}
.cell{border:.4mm solid #222;border-radius:1.6mm;display:flex;flex-direction:column;align-items:center;justify-content:center;line-height:1}
.cell b{font-size:6.2mm;font-weight:900}
.cell small{font-size:1.9mm;margin-top:.8mm;font-weight:700;text-transform:uppercase;letter-spacing:.1mm}
.green{background-color:#bdf5c8;background-image:repeating-linear-gradient(45deg,rgba(0,90,30,.18) 0 .5mm,transparent .5mm 1.8mm)}
.pink{background-color:#fbc4ec;background-image:radial-gradient(rgba(150,0,100,.28) .45mm,transparent .5mm);background-size:2.2mm 2.2mm}
.yellow{background-color:#fff3a8}
.purple{background-color:#d9c6ff;background-image:repeating-linear-gradient(45deg,rgba(70,20,150,.18) 0 .4mm,transparent .4mm 1.8mm),repeating-linear-gradient(-45deg,rgba(70,20,150,.18) 0 .4mm,transparent .4mm 1.8mm)}
.cyan{background-color:#bdeeff;background-image:repeating-linear-gradient(0deg,rgba(0,80,120,.2) 0 .45mm,transparent .45mm 1.8mm)}
.side{flex:1;font-size:3.1mm;line-height:1.25}
.side h3{margin:0 0 1.2mm;font-size:3.6mm;text-transform:uppercase;letter-spacing:.3mm}
.leg{display:flex;align-items:center;gap:2mm;margin-bottom:.6mm}
.leg .cell{width:7mm;height:7mm;flex:none}
.leg .cell b{font-size:3.4mm}
.leg .cell small{display:none}
.leg span{font-weight:700}
ol{margin:0 0 2mm;padding-left:4.5mm}
ol li{margin-bottom:.6mm}
.goal{border:.4mm solid #111;border-radius:1.5mm;padding:1.2mm 2.5mm;margin-top:1mm;font-size:3.1mm}
.goal div{display:flex;justify-content:space-between}
.tab{margin-top:2mm}
.cols{display:flex;gap:6mm}
.col{flex:1}
.tabh{display:flex;font-size:2.8mm;font-weight:800;text-transform:uppercase;letter-spacing:.2mm;color:#444;padding:0 0 .6mm}
.tabh div:first-child{width:11mm}
.row{display:flex;height:7.2mm;border-top:.3mm solid #777}
.row:last-child{border-bottom:.3mm solid #777}
.row div:first-child{width:11mm;border-right:.3mm solid #777;font-weight:800;font-size:4mm;padding:1.5mm 0 0 2mm;color:#333}
.row div:last-child{flex:1}
"""

def cell(col):
    _, ic, lab, _q = INFO[col]
    return f'<div class="cell {col}"><b>{html.escape(ic)}</b><small>{html.escape(lab)}</small></div>'

def page(n, card):
    grid = ''.join(cell(c) for c in card)
    leg = ''.join(f'<div class="leg">{cell(c[0])}<span>{html.escape(c[3])}</span></div>' for c in CATS)
    def col(a, b):
        return '<div class="col"><div class="tabh"><div>Nr.</div><div>Mijn antwoord</div></div>' + ''.join(f'<div class="row"><div>{i}</div><div></div></div>' for i in range(a, b)) + '</div>'
    rows = '<div class="cols">' + col(1, 21) + col(21, 41) + '</div>'
    return f'''<div class="page">
<div class="head"><div class="title">HITSTER BINGO</div><div class="naam"><span>naam</span></div><div class="nr">kaart {n}</div></div>
<div class="top"><div class="grid">{grid}</div>
<div class="side"><h3>De vragen</h3>{leg}
<h3 style="margin-top:1.5mm">Zo speel je</h3>
<ol><li>Schrijf je antwoord op bij het rondenummer.</li>
<li>Zie je het goede antwoord? Dan kruis je een vakje aan met <b>die kleur en dat teken</b> en schrijf je het <b>rondenummer</b> in dat vakje.</li>
<li>Schrijf in pen. Een rij is recht of schuin. Roep <b>BINGO</b> en kom naar de docent.</li></ol>
<div class="goal"><div><b>Fase 1</b><span>bingo: 1 rij vol</span></div><div><b>Fase 2</b><span>2 rijen vol</span></div><div><b>Fase 3</b><span>3 rijen vol</span></div><div><b>Fase 4</b><span>hele kaart vol</span></div></div>
</div></div>
<div class="tab">{rows}</div>
</div>'''

doc = f'<!doctype html><html lang="nl"><meta charset="utf-8"><title>Hitster bingokaarten kant {SIDE}</title><style>{CSS}</style><body>' \
      + ''.join(page(i + 1, c) for i, c in enumerate(cards)) + '</body></html>'

out_html = os.path.join(tempfile.gettempdir(), f'bingokaarten-{SIDE}.html')
open(out_html, 'w').write(doc)
out_pdf = os.path.join(HERE, f'bingokaarten-kant{SIDE}-{N}.pdf')
chrome = '/Applications/Google Chrome.app/Contents/MacOS/Google Chrome'
subprocess.run([chrome, '--headless=new', '--no-pdf-header-footer', '--print-to-pdf=' + out_pdf,
                '--virtual-time-budget=4000', 'file://' + out_html], check=True, stderr=subprocess.DEVNULL)
print('klaar:', out_pdf, '-', len(cards), 'unieke kaarten')
