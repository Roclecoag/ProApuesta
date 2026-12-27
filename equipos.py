#!/usr/bin/env python3
"""Datos duros de ESPN por partido: casa y fuera, últimos 6, momios, historial y goleadores.
ALERTA avisa si el pick deja fuera un resultado que los datos de casa y fuera apoyan más que el cubierto.
Mientras el concurso siga abierto, también guarda los momios sin margen en el campo mom.
Uso: python3 equipos.py datos/828.json   (los partidos deben tener el campo espn)"""
import datetime, json, subprocess, sys
from concurrent.futures import ThreadPoolExecutor

B = 'https://site.api.espn.com/apis/site/v2/sports/soccer/'
def pide(u):
    o = subprocess.run(['curl', '-sS', '--compressed', '-m', '30', B + u], capture_output=True, text=True).stdout
    try:
        return json.loads(o)
    except ValueError:
        return {}
gol = lambda x: int(float(x['score']['value'] if isinstance(x['score'], dict) else x['score']))
dec = lambda a: 1 + (float(a) / 100 if float(a) > 0 else 100 / -float(a))

def equipo(liga, t, antes):
    r, u = {'home': [0] * 5, 'away': [0] * 5}, []
    for e in sorted(pide(f"{liga}/teams/{t['id']}/schedule").get('events', []), key=lambda e: e['date']):
        c = e['competitions'][0]
        if not c['status']['type']['completed'] or e['date'] >= antes:
            continue
        a = next(x for x in c['competitors'] if x['team']['id'] == t['id'])
        b = next(x for x in c['competitors'] if x['team']['id'] != t['id'])
        x, y, z = gol(a), gol(b), r[a['homeAway']]
        k = 0 if x > y else 1 if x == y else 2
        z[k] += 1; z[3] += x; z[4] += y
        u.append(f"{'GEP'[k]} {x}-{y} {'vs' if a['homeAway'] == 'home' else 'en'} {b['team']['displayName']}")
    h, w = r['home'], r['away']
    return h, w, f"{t['displayName']}: puntos {3*(h[0]+w[0])+h[1]+w[1]} en {sum(h[:3]+w[:3])} | casa G-E-P-GF-GC {h} | fuera {w} | {u[-6:]}"

def alarma(m, h, w):
    """Compara el pick con los datos: cómo le va al local en casa y al visitante fuera."""
    n = sum(h[:3]) + sum(w[:3])
    if n < 8 or not m.get('pick'):
        return 'datos L/E/V: muestra corta'
    q = {'L': (h[0] + w[2]) / n * 100, 'E': (h[1] + w[1]) / n * 100, 'V': (h[2] + w[0]) / n * 100}
    s = 'datos L/E/V ' + str([round(q[k]) for k in 'LEV']) + ' pick ' + m['pick']
    a = [f"{k} sin cubrir pesa más que {c}" for k in 'LEV' if k not in m['pick'] for c in m['pick'] if q[k] > q[c] + 3]
    return s + (' | ALERTA: ' + '; '.join(a) if a else ' | coherente')

def partido(m):
    if not m.get('espn'):
        return f"{m['local']} - {m['visitante']}: sin espn"
    l = m['espn']['liga']; d = pide(f"{l}/summary?event={m['espn']['id']}"); s = [f"\n## {m['local']} - {m['visitante']}"]
    if 'header' not in d:
        return s[0] + ' sin respuesta'
    r = {}
    for c in sorted(d['header']['competitions'][0]['competitors'], key=lambda c: c['homeAway'] != 'home'):
        x = equipo(l, c['team'], m['espn']['hora']); s.append(x[2]); r[c['homeAway']] = x
    s.append(alarma(m, r['home'][0], r['away'][1]))
    p = (d.get('pickcenter') or [{}])[0]
    q = [(p.get(k) or {}).get('moneyLine') for k in ('homeTeamOdds', 'drawOdds', 'awayTeamOdds')]
    if None not in q:
        o = [dec(x) for x in q]; t = sum(1 / x for x in o)
        if abierto:
            m['mom'] = {k: round(100 / x / t, 1) for k, x in zip('LEV', o)}
        s.append(f"momios {[round(x, 2) for x in o]} sin margen L/E/V {[round(100 / x / t, 1) for x in o]}")
    for x in d.get('seasonseries') or []:
        s.append('historial: ' + '; '.join(e['date'][:10] + ' ' + ' - '.join(f"{k['team']['displayName']} {k.get('score')}" for k in e['competitors']) for e in x.get('events', [])))
    for t in d.get('leaders') or []:
        for k in t.get('leaders', [])[:1]:
            s.append(f"goleadores {t['team']['displayName']}: " + ', '.join(f"{x['athlete']['displayName']} {x.get('displayValue')}" for x in k.get('leaders', [])[:2]))
    return '\n'.join(s)

d = json.load(open(sys.argv[1]))
abierto = datetime.datetime.now(datetime.timezone.utc) < datetime.datetime.fromisoformat(d['cierre'])
with ThreadPoolExecutor(6) as ex:
    print('\n'.join(ex.map(partido, d['progol'] + d.get('revancha', []))))
if abierto:
    with open(sys.argv[1], 'w') as f:
        json.dump(d, f, ensure_ascii=False, indent=1)
