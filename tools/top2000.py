#!/usr/bin/env python3
"""Top 2000 koppelen aan kaarten.json en ontbrekende nummers toevoegen.

Gebruik (vanuit de map hitster-bingo):
  python3 tools/top2000.py 2025 1 100      # editie 2025, plek 1 t/m 100 aanvullen
  python3 tools/top2000.py 2025 101 300    # volgende sessie

Wat het doet:
 1. haalt de Top 2000 van die editie op bij NPO Radio 2 (wordt bewaard in tools/cache/)
 2. zet bij elke kaart die in de lijst staat het veld t2k = plek
 3. zoekt voor ontbrekende nummers in het opgegeven bereik:
    Wikidata (Spotify-ID, jaar, groep/solo, genre) -> Spotify-embed (controle) -> MusicBrainz (jaar)
 4. voegt gevonden nummers toe (set 'Top 2000'), en schrijft een rapport met wat niet lukte
"""
import json, os, re, sys, time, unicodedata, urllib.parse, urllib.request

ED, LO, HI = sys.argv[1], int(sys.argv[2]), int(sys.argv[3])
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
CACHE = os.path.join(ROOT, 'tools', 'cache'); os.makedirs(CACHE, exist_ok=True)
KAART = os.path.join(ROOT, 'kaarten.json')
UA = 'HitsterThuisSpel/0.2 (prive gebruik)'

def get(url, ua=UA, tries=5):
    for k in range(tries):
        try:
            req = urllib.request.Request(url, headers={'User-Agent': ua, 'Accept': 'application/json'})
            with urllib.request.urlopen(req, timeout=30) as r:
                return r.read().decode('utf8', 'replace')
        except Exception as e:
            if k == tries - 1: raise
            time.sleep((30 if '429' in str(e) else 3) * (k + 1))

def cached(name, fn):
    p = os.path.join(CACHE, name)
    if os.path.exists(p): return json.load(open(p))
    v = fn(); json.dump(v, open(p, 'w')); return v

def n(s):
    s = unicodedata.normalize('NFD', str(s).lower()); s = ''.join(c for c in s if not unicodedata.combining(c))
    s = re.sub(r'\(.*?\)|\[.*?\]', '', s); s = re.sub(r'\s+-\s+.*$', '', s); s = re.sub(r'^the ', '', s.strip())
    return re.sub(r'[^a-z0-9]', '', s)

def arts(a):
    return [n(x) for x in re.split(r',|&| feat\.? | ft\.? | en | and | x | met | vs\.? | with ', str(a).lower()) if n(x)]

def same_artist(a, b):
    return any(x == y or (len(x) > 3 and len(y) > 3 and (x in y or y in x)) for x in arts(a) for y in arts(b))

def clean_title(t):
    t = re.sub(r'\s*\((albumversie|album version|single version|live|remaster.*?|edit|radio edit)\)', '', t, flags=re.I)
    return t.strip()

# ---------- 1. lijst ----------
chart = cached(f'npo-top2000-{ED}.json', lambda: json.loads(get(f'https://www.nporadio2.nl/api/charts/npo-radio-2-top-2000-van-{ED}-12-25', 'Mozilla/5.0')))
T = [(p['position']['current'], p['track']['title'], p['track']['artist']) for p in chart['positions']]
print('lijst', ED, ':', len(T), 'nummers')

# ---------- 2. bestaande kaarten koppelen ----------
K = json.load(open(KAART))
for c in K: c.pop('t2k', None)
idx = {}
for c in K: idx.setdefault(n(c['t']), []).append(c)
missing = []
for pos, t, a in T:
    hit = [c for c in idx.get(n(clean_title(t)), []) if same_artist(a, c['a'])]
    for c in hit: c['t2k'] = min(c.get('t2k', 9999), pos)
    if not hit: missing.append((pos, t, a))
print('al in kaarten:', sum(1 for c in K if 't2k' in c), '| ontbrekend in bereik', LO, '-', HI, ':', sum(LO <= m[0] <= HI for m in missing))

# ---------- 3. opzoeken ----------
GENREMAP = [('Kerst', r'christmas|kerst'), ('Soundtrack', r'soundtrack|film score|musical'),
            ('Levenslied & Schlager', r'levenslied|schlager|smartlap|nederpop.*lied'),
            ('Hiphop', r'hip.?hop|rap'), ('R&B', r'r&b|rhythm and blues|contemporary r'), ('Dance', r'dance|house|techno|trance|electro|edm|eurodance'),
            ('Disco, Soul & Funk', r'disco|soul|funk|motown'), ('Jazz & Blues', r'jazz|blues|swing'),
            ('Country & Folk', r'country|folk|bluegrass|americana'), ('Latin & Wereld', r'latin|reggae|salsa|samba|world|ska'),
            ('Rock', r'rock|metal|punk|grunge|new wave|post-punk|indie|alternative'), ('Pop', r'pop|singer-songwriter|ballad|chanson')]
def genre_of(labels):
    s = ' | '.join(labels).lower()
    for g, rx in GENREMAP:
        if re.search(rx, s): return g
    return None
artist_genre = {}
for c in K:
    if c.get('gn') and c['gn'] != 'Overig': artist_genre.setdefault(n(c['a'].split(',')[0]), c['gn'])

def wd_api(params):
    return json.loads(get('https://www.wikidata.org/w/api.php?' + urllib.parse.urlencode({**params, 'format': 'json'})))
def wd_entities(ids, props='claims|labels'):
    out = {}
    ids = list(ids)
    for i in range(0, len(ids), 40):
        out.update(wd_api({'action': 'wbgetentities', 'ids': '|'.join(ids[i:i+40]), 'props': props, 'languages': 'nl|en'}).get('entities', {}))
        time.sleep(0.5)
    return out
def claim_vals(e, p):
    out = []
    for c in e.get('claims', {}).get(p, []):
        v = c.get('mainsnak', {}).get('datavalue', {}).get('value')
        if v is not None: out.append(v)
    return out
def label(e):
    L = e.get('labels', {}); return (L.get('en') or L.get('nl') or {}).get('value', '')

def wikidata(t, a):
    cands = []
    for q in dict.fromkeys([clean_title(t), re.sub(r'\s*\(.*?\)', '', t).strip()]):
        for lang in ('en', 'nl'):
            r = wd_api({'action': 'wbsearchentities', 'search': q, 'language': lang, 'type': 'item', 'limit': 15})
            cands += [x['id'] for x in r.get('search', []) if n(x.get('label', '')) == n(q)]
            time.sleep(0.4)
    cands = list(dict.fromkeys(cands))
    if not cands: return None
    E = wd_entities(cands)
    perf_ids = {v['id'] for e in E.values() for v in claim_vals(e, 'P175') if isinstance(v, dict)}
    P = wd_entities(perf_ids) if perf_ids else {}
    best = None
    for qid, e in E.items():
        perfs = [P.get(v['id'], {}) for v in claim_vals(e, 'P175') if isinstance(v, dict)]
        if not any(same_artist(a, label(p)) for p in perfs): continue
        sp = [v for v in claim_vals(e, 'P2207') if isinstance(v, str)]
        years = [int(v['time'][1:5]) for v in claim_vals(e, 'P577') if isinstance(v, dict) and v.get('time', '')[1:5].isdigit()]
        perf = next((p for p in perfs if same_artist(a, label(p))), {})
        kinds = {v['id'] for v in claim_vals(perf, 'P31') if isinstance(v, dict)}
        g = 'solo' if 'Q5' in kinds else ('groep' if kinds else None)
        gids = [v['id'] for v in claim_vals(e, 'P136') + claim_vals(perf, 'P136') if isinstance(v, dict)]
        cand = {'qid': qid, 'sp': sp, 'wy': min(years) if years else None, 'g': g, 'genres': gids}
        if best is None or (cand['sp'] and not best['sp']): best = cand
    if best and best['genres']:
        G = wd_entities(best['genres'][:10], 'labels'); best['genres'] = [label(x) for x in G.values()]
    return best

def spotify(tid):
    h = get('https://open.spotify.com/embed/track/' + tid, 'Mozilla/5.0')
    m = re.search(r'<script id="__NEXT_DATA__"[^>]*>(.*?)</script>', h, re.S)
    e = json.loads(m.group(1))['props']['pageProps']['state']['data']['entity']
    rd = (e.get('releaseDate') or {}).get('isoString', '')
    return {'t': e.get('name'), 'a': ', '.join(x['name'] for x in e.get('artists', [])), 'sy': int(rd[:4]) if rd[:4].isdigit() else None}

def mb_year(t, a):
    first = arts(a)[0] if arts(a) else a
    q = 'recording:"%s" AND artist:"%s"' % (clean_title(t).replace('"', ''), str(a).split(',')[0].replace('"', ''))
    j = json.loads(get('https://musicbrainz.org/ws/2/recording/?fmt=json&limit=100&query=' + urllib.parse.quote(q)))
    best = None
    for r in j.get('recordings', []):
        if n(r.get('title', '')) != n(clean_title(t)): continue
        names = ' '.join(c['name'] for c in r.get('artist-credit', []) if isinstance(c, dict) and 'name' in c)
        if not same_artist(a, names): continue
        d = r.get('first-release-date') or ''
        if d[:4].isdigit(): best = min(best or 9999, int(d[:4]))
    return best

def via_isrc(t, a):
    # Deezer zoeken -> ISRC -> MusicBrainz url-relaties -> Spotify-ids
    q = 'artist:"%s" track:"%s"' % (str(a).split(',')[0].split(' & ')[0], clean_title(t))
    j = json.loads(get('https://api.deezer.com/search?limit=10&q=' + urllib.parse.quote(q)))
    if not j.get('data'):
        j = json.loads(get('https://api.deezer.com/search?limit=10&q=' + urllib.parse.quote(str(a).split(',')[0] + ' ' + clean_title(t))))
    ids = []
    for x in j.get('data', [])[:8]:
        if n(x['title']) != n(clean_title(t)) or not same_artist(a, x['artist']['name']): continue
        d = json.loads(get('https://api.deezer.com/track/%d' % x['id'])); isrc = d.get('isrc')
        if not isrc: continue
        time.sleep(1.1)
        try: m = json.loads(get('https://musicbrainz.org/ws/2/isrc/%s?fmt=json&inc=url-rels' % isrc))
        except Exception: continue
        for r in m.get('recordings', []):
            for rel in r.get('relations', []):
                u = (rel.get('url') or {}).get('resource', '')
                if 'open.spotify.com/track/' in u: ids.append(u.rsplit('/', 1)[-1].split('?')[0])
        if len(ids) >= 3: break
    return list(dict.fromkeys(ids))

def npo_years():
    import csv, subprocess
    csvp = os.path.join(CACHE, f'TOP2000-{ED}.csv')
    if not os.path.exists(csvp):
        xls = os.path.join(CACHE, f'TOP2000-{ED}.xls')
        if not os.path.exists(xls):
            u = (chart.get('downloadUrls') or {}).get('excelUrl')
            if not u: return {}
            open(xls, 'wb').write(urllib.request.urlopen(urllib.request.Request(u, headers={'User-Agent': UA}), timeout=60).read())
        subprocess.run(['soffice', '--headless', '--convert-to', 'csv', '--outdir', CACHE, xls], capture_output=True)
    out = {}
    if os.path.exists(csvp):
        for row in csv.reader(open(csvp, encoding='utf8', errors='replace')):
            if len(row) >= 4 and row[0].strip().isdigit() and row[3].strip()[:4].isdigit(): out[int(row[0])] = int(row[3].strip()[:4])
    return out

def vote_year(votes, pref=None):
    # votes: lijst jaartallen uit verschillende bronnen; kies het jaar met de meeste steun (±1), gelijkspel -> NPO, dan vroegste
    votes = [v for v in votes if v]
    if not votes: return None, False
    sc = {v: sum(1 for w in votes if abs(w - v) <= 1) for v in set(votes)}
    best = max(sc.values())
    tops = sorted(v for v in sc if sc[v] == best)
    y = pref if pref in tops else tops[0]
    return y, best >= 2

NPOY = npo_years()
print('NPO-jaartallen:', len(NPOY))
def via_album(t, a):
    # Deezer -> albumtitel -> Wikidata-album met Spotify-album-id (P2205) -> tracklijst in Spotify-embed
    first = str(a).split(',')[0]
    j = json.loads(get('https://api.deezer.com/search?limit=15&q=' + urllib.parse.quote(first + ' ' + clean_title(t))))
    albums = []
    for x in j.get('data', []):
        if n(x['title']) == n(clean_title(t)) and same_artist(a, x['artist']['name']): albums.append(x['album']['title'])
    ids = []
    for alb in list(dict.fromkeys(n(x) for x in albums))[:4]:
        r = wd_api({'action': 'wbsearchentities', 'search': alb, 'language': 'en', 'type': 'item', 'limit': 10}); time.sleep(0.5)
        qs = [x['id'] for x in r.get('search', []) if n(x.get('label', '')) == alb]
        if not qs: continue
        E = wd_entities(qs)
        for e in E.values():
            for aid in [v for v in claim_vals(e, 'P2205') if isinstance(v, str)][:2]:
                try:
                    h = get('https://open.spotify.com/embed/album/' + aid, 'Mozilla/5.0')
                    m = re.search(r'<script id="__NEXT_DATA__"[^>]*>(.*?)</script>', h, re.S)
                    tl = json.loads(m.group(1))['props']['pageProps']['state']['data']['entity'].get('trackList', [])
                except Exception: continue
                for tr in tl:
                    if n(tr.get('title', '')).startswith(n(clean_title(t))) and 'live' not in tr.get('title', '').lower():
                        ids.append(tr['uri'].rsplit(':', 1)[-1]); break
                time.sleep(0.4)
        if ids: break
    return ids

def via_artist(t, a):
    # Wikidata-artiest met Spotify-artiest-id (P1902) -> top 10 nummers in Spotify-embed
    ids = []
    for name in dict.fromkeys([str(a).split(',')[0], re.split(r' & | and | feat', str(a))[0]]):
        r = wd_api({'action': 'wbsearchentities', 'search': name, 'language': 'en', 'type': 'item', 'limit': 5}); time.sleep(0.5)
        qs = [x['id'] for x in r.get('search', []) if n(x.get('label', '')) == n(name)]
        if not qs: continue
        for e in wd_entities(qs).values():
            for aid in [v for v in claim_vals(e, 'P1902') if isinstance(v, str)][:1]:
                try:
                    h = get('https://open.spotify.com/embed/artist/' + aid, 'Mozilla/5.0')
                    m = re.search(r'<script id="__NEXT_DATA__"[^>]*>(.*?)</script>', h, re.S)
                    tl = json.loads(m.group(1))['props']['pageProps']['state']['data']['entity'].get('trackList', [])
                except Exception: continue
                for tr in tl:
                    if n(tr.get('title', '')).startswith(n(clean_title(t))) and 'live' not in tr.get('title', '').lower() and tr.get('uri'):
                        ids.append(tr['uri'].rsplit(':', 1)[-1])
                time.sleep(0.4)
        if ids: break
    return ids

lk = cached(f'lookup-{ED}.json', lambda: {})
todo = [m for m in missing if LO <= m[0] <= HI]
for k, (pos, t, a) in enumerate(todo):
    key = f'{pos}|{t}|{a}'
    if key in lk and (lk[key].get('sp') or lk[key].get('isrc_done')): continue
    rec = {'pos': pos, 't': t, 'a': a}
    try:
        w = wikidata(t, a); rec['wd'] = w
        def tryids(ids):
            for tid in ids:
                try: s = spotify(tid)
                except Exception: continue
                time.sleep(0.4)
                if n(s['t']).startswith(n(clean_title(t))[:12]) and same_artist(a, s['a']):
                    rec['sp'] = tid; rec['sy'] = s['sy']; return True
        if not tryids((w or {}).get('sp', [])):
            rec['isrc_done'] = 1
            if not tryids(via_isrc(t, a)) and not tryids(via_artist(t, a)): tryids(via_album(t, a))
        time.sleep(1.1); rec['my'] = mb_year(t, a)
    except Exception as e:
        rec['err'] = str(e)[:80]
    lk[key] = rec; json.dump(lk, open(os.path.join(CACHE, f'lookup-{ED}.json'), 'w'))
    print(f'{k+1}/{len(todo)}  #{pos} {t} – {a}:', 'OK' if rec.get('sp') else 'geen Spotify', flush=True)

# ---------- 4. toevoegen ----------
have = {c['sp'] for c in K}
added, failed = [], []
for pos, t, a in todo:
    r = lk.get(f'{pos}|{t}|{a}', {})
    w = r.get('wd') or {}
    years = [y for y in (w.get('wy'), r.get('my'), r.get('sy'), NPOY.get(pos)) if y]
    if not r.get('sp') or not years:
        failed.append((pos, t, a, 'geen Spotify-link' if not r.get('sp') else 'geen jaar')); continue
    if r['sp'] in have: continue
    y, confirmed = vote_year([w.get('wy'), r.get('my'), r.get('sy'), NPOY.get(pos)], NPOY.get(pos))
    gn = artist_genre.get(n(a.split(',')[0])) or genre_of(w.get('genres', [])) or 'Overig'
    c = {'id': f't2k-{ED}-{pos:04d}', 'url': f'top2000:{ED}:{pos}', 't': clean_title(t), 'a': a, 'y': y, 'g': w.get('g'),
         'sp': r['sp'], 'set': 'Top 2000', 'gn': gn, 't2k': pos}
    if not confirmed: c['chk'] = 1
    K.append(c); have.add(r['sp']); added.append(c)
# jaartal van eerder toegevoegde Top 2000-kaarten opnieuw bepalen met dezelfde stemregel
for c in K:
    if not str(c.get('id', '')).startswith(f't2k-{ED}-'): continue
    r = next((v for v in lk.values() if v.get('pos') == c['t2k'] and v.get('sp') == c['sp']), None)
    if not r: continue
    w = r.get('wd') or {}
    y, ok = vote_year([w.get('wy'), r.get('my'), r.get('sy'), NPOY.get(c['t2k'])], NPOY.get(c['t2k']))
    if y: c['y'] = y
    if ok: c.pop('chk', None)
    else: c['chk'] = 1
# handmatige jaarcorrecties (tools/top2000-correcties.json) gaan altijd voor
CORR = os.path.join(ROOT, 'tools', 'top2000-correcties.json')
if os.path.exists(CORR):
    cj = json.load(open(CORR))
    for c in K:
        if c.get('id') in cj: c['y'] = cj[c['id']]['y']; c.pop('chk', None)
json.dump(K, open(KAART, 'w'), ensure_ascii=False, separators=(',', ':'))
rep = os.path.join(ROOT, 'tools', f'top2000-{ED}-rapport.txt')
with open(rep, 'a') as f:
    f.write(f'\n=== {time.strftime("%Y-%m-%d %H:%M")} · plek {LO}-{HI} ===\n')
    f.write(f'toegevoegd: {len(added)}\n')
    for c in added: f.write(f"  + #{c['t2k']:>4} {c['t']} – {c['a']} ({c['y']}){'  ⚠ jaar onzeker' if c.get('chk') else ''}\n")
    f.write(f'niet gelukt: {len(failed)}\n')
    for p, t, a, why in failed: f.write(f'  - #{p:>4} {t} – {a}: {why}\n')
print('\nKLAAR · toegevoegd', len(added), '· niet gelukt', len(failed), '· kaarten nu', len(K), '· in Top 2000', sum(1 for c in K if 't2k' in c))
print('rapport:', rep)
