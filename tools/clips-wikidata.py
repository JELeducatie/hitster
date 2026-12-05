"""YouTube-clip-id's (Wikidata P1651) ophalen via Spotify-track-id (P2207). Resultaat: tools/cache/yt-wikidata.json"""
import json, os, time, urllib.request, urllib.parse
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT = os.path.join(ROOT, 'tools', 'cache', 'yt-wikidata.json')
K = json.load(open(os.path.join(ROOT, 'kaarten.json')))
res = json.load(open(OUT)) if os.path.exists(OUT) else {}
ids = sorted({c['sp'] for c in K if c.get('sp')} - set(res.get('_done', [])))
done = res.setdefault('_done', [])
for i in range(0, len(ids), 450):
    part = ids[i:i + 450]
    q = 'SELECT ?sp ?yt WHERE { VALUES ?sp {%s} ?s wdt:P2207 ?sp . ?s wdt:P1651 ?yt . }' % ' '.join('"%s"' % x for x in part)
    for k in range(6):
        try:
            req = urllib.request.Request('https://query.wikidata.org/sparql', data=urllib.parse.urlencode({'query': q, 'format': 'json'}).encode(),
                                         headers={'User-Agent': 'HitsterThuisSpel/0.2 (prive gebruik)', 'Accept': 'application/sparql-results+json'})
            b = json.load(urllib.request.urlopen(req, timeout=120))['results']['bindings']; break
        except Exception as e:
            print('wacht', e, flush=True); time.sleep(65)
    else: continue
    for x in b: res.setdefault(x['sp']['value'], []).append(x['yt']['value'])
    done += part; json.dump(res, open(OUT, 'w'))
    print(f'{i + len(part)}/{len(ids)} · met clip: {len(res) - 1}', flush=True)
    time.sleep(65)
print('KLAAR', len(res) - 1)
