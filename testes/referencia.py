import sys, json, time; sys.path.insert(0, '.')
from sapata import caso, calculo, ruptura as R
c = caso.ler('exemplos/sapata_centrada.json'); t = time.time(); r = calculo.calcular(c)
f = [dict(z0=0, z1=.5, phi=28, c=8, gama=18), dict(z0=.5, z1=1.2, phi=34, c=0, gama=19), dict(z0=1.2, z1=1e9, phi=20, c=15, gama=9)]
h = R.homogeneo(f, 2)
print(round(time.time() - t, 2), 's', [round(r[k], 4) for k in ('FS_v', 'FS_h', 's', 'rot')], round(r['critica_s']['rec']['zona'], 3), [round(h[k], 4) for k in ('phi', 'c', 'gama')])
