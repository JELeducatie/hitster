#!/usr/bin/env python3
"""Themalijst toevoegen: python3 tools/thema.py tools/palingsound.json pal "Palingsound"
Lijst = [titel, artiest, jaar, groep/solo]. Spotify-ids worden gezocht met de routes uit top2000.py."""
import ast, json, os, re, sys, time, unicodedata, urllib.parse, urllib.request
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
CACHE = os.path.join(ROOT, 'tools', 'cache'); os.makedirs(CACHE, exist_ok=True)
KAART = os.path.join(ROOT, 'kaarten.json')
src = ast.parse(open(os.path.join(ROOT, 'tools', 'top2000.py')).read())
keep = [x for x in src.body if isinstance(x, ast.FunctionDef) or (isinstance(x, ast.Assign) and getattr(x.targets[0], 'id', '') == 'UA')]
exec(compile(ast.Module(body=keep, type_ignores=[]), 'top2000', 'exec'))
LIST, FLAG, SET = json.load(open(sys.argv[1])), sys.argv[2], sys.argv[3]
K = json.load(open(KAART)); have = {c.get('sp') for c in K}
failed = []
for i, (t, a, y, g) in enumerate(LIST):
    if any(n(c['t']) == n(t) and same_artist(a, c['a']) for c in K): continue
    sp = None; my = None
    try:
        for route in (via_isrc, via_artist, via_album):
            for tid in route(t, a):
                s = spotify(tid); time.sleep(0.4)
                if n(s['t']).startswith(n(clean_title(t))[:12]) and same_artist(a, s['a']): sp = tid; break
            if sp: break
        time.sleep(1.1); my = mb_year(t, a)
    except Exception as e: print('fout', t, str(e)[:60])
    print(f'{i+1}/{len(LIST)} {t} – {a}: {"OK" if sp else "geen Spotify"} (lijst {y}, musicbrainz {my})', flush=True)
    if not sp: failed.append(t); continue
    if sp in have: continue
    c = {'id': f'{FLAG}-{i:03d}', 'url': f'{FLAG}:{i}', 't': t, 'a': a, 'y': y, 'g': g, 'sp': sp, 'set': SET, 'gn': 'Pop'}
    if my and abs(my - y) > 1: c['chk'] = 1
    K.append(c); have.add(sp)
pat = re.compile(r'\b(The Cats|BZN|Piet Veerman|Jan Smit|Jantje Smit|Nick & Simon|3JS|Tol & Tol|Monique Smit|Left Side)\b', re.I)
for c in K:
    if FLAG == 'pal' and pat.search(c['a']): c['pal'] = 1
json.dump(K, open(KAART, 'w'), ensure_ascii=False, separators=(',', ':'))
print('KLAAR', sum(1 for c in K if c.get(FLAG)), 'nummers met', FLAG, '· niet gevonden:', failed)
