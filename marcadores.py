#!/usr/bin/env python3
"""Liga cada partido con ESPN (campo espn) y anota los finales a 90 minutos.
Uso: python3 marcadores.py datos/2365.json 20261226 20261227 ..."""
import json, subprocess, sys, unicodedata
from concurrent.futures import ThreadPoolExecutor

LIGAS = ('mex.1 mex.2 eng.1 eng.2 eng.fa eng.league_cup sco.1 esp.1 esp.2 ita.1 ita.2 ger.1 ger.2 fra.1 fra.2 ned.1 bel.1 '
         'por.1 tur.1 gre.1 aut.1 den.1 swe.1 nor.1 usa.1 arg.1 bra.1 col.1 chi.1 uefa.champions uefa.europa uefa.europa.conf '
         'uefa.nations concacaf.champions fifa.world fifa.friendly').split()
ALIAS = {'standard lieja': 'standard liege', 'union sg': 'union st gilloise'}

def nz(s):
    s = unicodedata.normalize('NFD', s.lower())
    return ' '.join(''.join(c if c.isalnum() else ' ' for c in s if not unicodedata.combining(c)).split())

def igual(a, b):
    a, b = ALIAS.get(nz(a), nz(a)), nz(b)
    return a == b or set(a.split()) <= set(b.split())

def pide(x):
    liga, dia = x
    u = f'https://site.api.espn.com/apis/site/v2/sports/soccer/{liga}/scoreboard?dates={dia}'
    o = subprocess.run(['curl', '-sS', '-m', '20', u], capture_output=True, text=True).stdout
    try:
        return [(liga, dia, e) for e in json.loads(o).get('events', [])]
    except ValueError:
        print('SIN RESPUESTA', liga, dia)
        return []

ruta, dias = sys.argv[1], sys.argv[2:]
with ThreadPoolExecutor(6) as ex:
    ev = [e for r in ex.map(pide, [(l, d) for l in LIGAS for d in dias]) for e in r]
d = json.load(open(ruta))
for g in ('progol', 'revancha'):
    for i, m in enumerate(d[g], 1):
        m.pop('vivo', None)
        hallados = {}
        for liga, dia, e in ev:
            t = {q['homeAway']: q for q in e['competitions'][0]['competitors']}
            if igual(m['local'], t['home']['team']['displayName']) and igual(m['visitante'], t['away']['team']['displayName']):
                hallados[e['id']] = (liga, dia, e, t)
        if len(hallados) != 1:
            print(g, i, m['local'], '-', m['visitante'], 'REVISAR: coincidencias', len(hallados))
            continue
        liga, dia, e, t = next(iter(hallados.values()))
        m['espn'] = {'liga': liga, 'id': e['id'], 'dia': dia, 'hora': e['date']}
        st, a, b = e['status']['type']['name'], int(t['home']['score'] or 0), int(t['away']['score'] or 0)
        if st == 'STATUS_FULL_TIME' and not m.get('resultado'):
            m['marcador'], m['resultado'] = f'{a}-{b}', 'L' if a > b else 'V' if a < b else 'E'
        print(g, i, t['home']['team']['displayName'], a, b, t['away']['team']['displayName'], st, e['date'])
json.dump(d, open(ruta, 'w'), ensure_ascii=False, indent=1)
