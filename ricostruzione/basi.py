"""Due modelli di base, senza apprendimento profondo, per sapere da dove si parte:

- figlia: la protoforma è il riflesso della lingua figlia più conservativa, cioè quella che in addestramento ha la
  distanza media più piccola dalla protoforma; se la serie non ha quella lingua, la successiva;
- medoide: la protoforma è il riflesso più vicino a tutti gli altri della serie (la somma delle distanze più piccola;
  a pari merito, l'ordine delle lingue della figlia).
"""
from .misure import distanza


def ordine_figlie(lingue, addestramento):
    medie = {}
    for l in lingue:
        d = [distanza(s.figlie[l], s.proto) for s in addestramento if l in s.figlie]
        if d:
            medie[l] = sum(d) / len(d)
    return sorted(medie, key=lambda l: (medie[l], lingue.index(l)))


def figlia(serie, ordine):
    for l in ordine:
        if l in serie.figlie:
            return serie.figlie[l]
    return next(iter(serie.figlie.values()))


def medoide(serie, ordine):
    presenti = [l for l in ordine if l in serie.figlie] + sorted(l for l in serie.figlie if l not in ordine)
    return min((sum(distanza(serie.figlie[l], serie.figlie[m]) for m in presenti), i, serie.figlie[l])
               for i, l in enumerate(presenti))[2]


MODELLI = {'figlia': figlia, 'medoide': medoide}
