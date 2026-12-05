"""Zoekt per kaart de (officiële) videoclip op YouTube en zet 'yt' (video-id) in kaarten.json.
Gebruik: python3 tools/clips.py            (alle kaarten zonder clip)
         python3 tools/clips.py 200        (maximaal 200 kaarten deze sessie)
Cache: tools/cache/yt-zoek.json (opnieuw draaien gaat verder waar hij was)."""
import json, os, re, sys, time, unicodedata, urllib.request, urllib.parse
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
KAART = os.path.join(ROOT, 'kaarten.json'); CACHE = os.path.join(ROOT, 'tools', 'cache', 'yt-zoek.json')
WD = os.path.join(ROOT, 'tools', 'cache', 'yt-wikidata.json')
UA = 'Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120 Safari/537.36'
MAX = int(sys.argv[1]) if len(sys.argv) > 1 else 99999

def n(s):
    s = unicodedata.normalize('NFD', str(s).lower()); s = ''.join(c for c in s if not unicodedata.combining(c))
    s = re.sub(r'\(.*?\)|\[.*?\]', ' ', s); s = re.sub(r'\s+-\s+(remaster|live|mono|stereo|single|radio|edit|\d{4}).*$', '', s)
    return re.sub(r'[^a-z0-9]+', ' ', s).strip()

def get(url):
    for k in range(4):
        try:
            req = urllib.request.Request(url, headers={'User-Agent': UA, 'Accept-Language': 'nl-NL,nl;q=0.9', 'Cookie': 'CONSENT=YES+1'})
            with urllib.request.urlopen(req, timeout=30) as r: return r.status, r.read().decode('utf8', 'replace')
        except urllib.error.HTTPError as e:
            if e.code in (401, 403, 404): return e.code, ''
            time.sleep(20 * (k + 1))
        except Exception: time.sleep(10 * (k + 1))
    return 0, ''

def search(q):
    st, h = get('https://www.youtube.com/results?search_query=' + urllib.parse.quote(q))
    m = re.search(r'var ytInitialData = (\{.*?\});</script>', h, re.S)
    if not m: return []
    out = []
    def walk(o):
        if isinstance(o, dict):
            if 'videoRenderer' in o:
                v = o['videoRenderer']
                out.append({'id': v.get('videoId'), 'title': ''.join(r.get('text', '') for r in v.get('title', {}).get('runs', [])),
                            'ch': ((v.get('ownerText') or {}).get('runs') or [{}])[0].get('text', ''),
                            'len': (v.get('lengthText') or {}).get('simpleText', '')})
            for x in o.values(): walk(x)
        elif isinstance(o, list):
            for x in o: walk(x)
    walk(json.loads(m.group(1))); return out[:12]

BAD = re.compile(r'lyric|tekst|karaoke|cover|reaction|reacts|remix|sped up|slowed|nightcore|tutorial|instrumental|piano version|8d audio|full album|bass boost|guitar lesson|drum cover|tribute', re.I)
def score(v, t, a):
    T, ch = v['title'], v['ch']; nt, na = n(T), n(a.split(',')[0].split(' & ')[0].split(' feat')[0])
    if not v['id'] or n(t)[:25] not in nt: return -99
    if BAD.search(T) or ch.endswith(' - Topic') or re.search(r'remaster', T, re.I): return -99   # Topic = alleen hoesje, geen clip
    m = re.match(r'(\d+):(\d+)$', v['len'] or '')
    if m and not (90 <= int(m.group(1)) * 60 + int(m.group(2)) <= 900): return -99
    if not m: return -99                      # live stream / geen lengte
    s = 0
    if na and (na in nt or na in n(ch) or n(ch).replace(' ', '') .startswith(na.replace(' ', '')[:8])): s += 3
    else: return -99
    if re.search(r'official (music )?video|officiele video|videoclip|official hd video|music video', T, re.I): s += 6
    if 'vevo' in ch.lower() or n(ch) == na: s += 3
    if re.search(r'toppop|top of the pops|avrotros|countdown|beat club', T + ' ' + ch, re.I): s += 2
    if re.search(r'official audio|audio\b|visualizer|visualiser', T, re.I): s -= 5
    if re.search(r'\blive\b|concert|unplugged|tour|festival|glastonbury|pinkpop', T, re.I): s -= 3
    return s

def embeddable(vid):
    st, _ = get('https://www.youtube.com/oembed?format=json&url=' + urllib.parse.quote('https://www.youtube.com/watch?v=' + vid))
    return st == 200

K = json.load(open(KAART))
C = json.load(open(CACHE)) if os.path.exists(CACHE) else {}
W = json.load(open(WD)) if os.path.exists(WD) else {}
todo = [c for c in K if c.get('sp') and c['sp'] not in C][:MAX]
print('kaarten:', len(K), '· al gezocht:', len(C), '· nu:', len(todo), flush=True)
for i, c in enumerate(todo):
    rec = None
    for vid in W.get(c['sp'], [])[:2]:
        if embeddable(vid): rec = {'yt': vid, 'src': 'wikidata'}; break
    if not rec:
        res = search(f"{c['a'].split(',')[0]} {re.sub(r' - .*$', '', c['t'])} official video")
        best = sorted(((score(v, c['t'], c['a']), k, v) for k, v in enumerate(res)), key=lambda x: (-x[0], x[1]))
        for sc, _, v in best[:3]:
            if sc < 3: break
            if embeddable(v['id']): rec = {'yt': v['id'], 'ytt': v['title'], 'ch': v['ch'], 'sc': sc}; break
            time.sleep(0.5)
    C[c['sp']] = rec or {}
    if i % 10 == 0: json.dump(C, open(CACHE, 'w'), ensure_ascii=False)
    print(f"{i+1}/{len(todo)} {c['a'][:25]} – {c['t'][:30]}: {(rec or {}).get('ytt', (rec or {}).get('src', '—'))}", flush=True)
    time.sleep(1.0)
json.dump(C, open(CACHE, 'w'), ensure_ascii=False)
n_ok = 0
for c in K:
    r = C.get(c.get('sp'), {})
    stil = str(r.get('ch', '')).endswith(' - Topic') or 'remaster' in str(r.get('ytt', '')).lower()
    if r.get('yt') and not stil: c['yt'] = r['yt']; n_ok += 1
    else: c.pop('yt', None)
json.dump(K, open(KAART, 'w'), ensure_ascii=False, separators=(',', ':'))
print('KLAAR · kaarten met clip:', n_ok, 'van', len(K))
