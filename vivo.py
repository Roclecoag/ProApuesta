#!/usr/bin/env python3
"""Escribe vivo.json con los marcadores de los partidos ya empezados y sin resultado en datos/.
Uso: python3 vivo.py salida.json   Imprime SEGUIR si hay partidos en juego o por empezar pronto; si no, FIN."""
import json, subprocess, sys
from datetime import datetime, timedelta, timezone

ahora = datetime.now(timezone.utc)
hora = lambda s: datetime.fromisoformat(s.replace('Z', '+00:00'))
faltan = {}
for n in json.load(open('datos/index.json'))['concursos']:
    d = json.load(open(f'datos/{n}.json'))
    for m in d['progol'] + d.get('revancha', []):
        e = m.get('espn')
        if e and not m.get('resultado') and ahora - timedelta(days=5) < hora(e['hora']) < ahora + timedelta(minutes=40):
            faltan[str(e['id'])] = e
p, falla = {}, False
for liga, dia in sorted({(e['liga'], e['dia']) for e in faltan.values()}):
    u = f'https://site.api.espn.com/apis/site/v2/sports/soccer/{liga}/scoreboard?dates={dia}'
    o = subprocess.run(['curl', '-sS', '-m', '20', u], capture_output=True, text=True).stdout
    try:
        eventos = json.loads(o)['events']
    except (ValueError, KeyError):
        falla = True
        print('sin respuesta', liga, dia, o[:80], file=sys.stderr)
        continue
    for x in eventos:
        if str(x['id']) not in faltan:
            continue
        t = {c['homeAway']: c for c in x['competitions'][0]['competitors']}
        g, s = [int(t[k].get('score') or 0) for k in ('home', 'away')], x['status']
        if s['type']['name'] == 'STATUS_FULL_TIME':
            p[str(x['id'])] = {'g': g, 'fin': True}
        elif s['type']['state'] == 'in' and s.get('period', 1) <= 2:
            p[str(x['id'])] = {'g': g, 't': 'Medio tiempo' if s['type']['name'] == 'STATUS_HALFTIME' else 'En vivo ' + s.get('displayClock', ''), 'q': s.get('period', 1)}
if falla and not p:
    sys.exit('ESPN no respondió')
json.dump({'a': ahora.strftime('%FT%TZ'), 'p': p}, open(sys.argv[1], 'w'))
activos = [i for i, e in faltan.items() if not p.get(i, {}).get('fin') and ahora - hora(e['hora']) < timedelta(hours=3)]
print('SEGUIR' if activos else 'FIN')
