"""Che cosa l'esattezza non dice (descrittivo: non entra in nessuna scelta). Tre misure e una lista:

- scala: quanto sale il conto delle forme giuste ammettendo una differenza in più alla volta (accento, quale laringale,
  laringale presente o no, palatale o velare, grado e/o). Solo indoeuropeo;
- radice: quante volte la forma proposta comincia con la radice giusta, anche se la parola intera è sbagliata. Vale per le
  parole che hanno sopra una radice nel pacchetto di Stirps; accanto, la stessa misura sulle protoforme vere (quanto è
  severa) e su radici scelte a caso (quanto è larga). Solo indoeuropeo;
- rami: l'esattezza per numero di rami attestati (di figlie, per il latino), con la differenza tra poche e molte
  riestraendo le famiglie di parole;
- spia: le figlie che il modello dei riflessi trova più improbabili, partendo dalla protoforma vera, con la distanza media
  dalla forma attesa e il segno se le glosse inglesi non hanno una parola in comune (la regola del senso di Stirps). Chi
  sta in cima è spesso rifatto, composto o messo nella serie sbagliata: va letto a mano, mai tolto in automatico.

uso: python analisi/limiti.py scala|radice|rami <risultati> pie|latino <sistema> [...]
     python analisi/limiti.py spia <risultati> pie|latino <modello dei riflessi> <uscita.tsv>
<sistema> è il nome di un allenamento (pie_gru) o di un insieme; con «~p» in coda la sua riclassificazione."""
import collections
import csv
import glob
import gzip
import os
import random
import re
import statistics
import sys
import unicodedata

RADICE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, RADICE)
from ricostruzione import indoeuropeo as I  # noqa: E402

STIRPS = os.environ.get('STIRPS', os.path.join(os.path.dirname(RADICE), 'stirps'))
LARINGALE = re.compile('^h̥?[₁₂₃]$|^H')
ROMANZE = ('ro', 'fr', 'it', 'es', 'pt')


def senza_accento(seg):
    """Toglie l'accento dalle vocali e dalle sonanti; l'acuto di ḱ e ǵ è parte della lettera."""
    fuori = (unicodedata.normalize('NFD', x) for x in seg)
    return [unicodedata.normalize('NFC', d if d[0] in 'kg' else d.replace('\u0301', '')) for d in fuori]


def palatali(seg):
    return [unicodedata.normalize('NFC', unicodedata.normalize('NFD', x).replace('\u0301', '')) for x in seg]


def tipo(seg):
    return ['H' if LARINGALE.match(x) else x for x in seg]


def senza_laringali(seg):
    return [x for x in seg if not LARINGALE.match(x)]


def grado(seg):
    return ['E' if x in ('e', 'o', 'ē', 'ō') else x for x in seg]


PASSI = [('forma esatta', None), ('accento', lambda s: s), ('quale laringale', tipo),
         ('laringale presente o no', senza_laringali), ('palatale o velare', lambda s: palatali(senza_laringali(s))),
         ('grado e/o', lambda s: grado(palatali(senza_laringali(s))))]


def distanza(a, b):
    p = list(range(len(b) + 1))
    for i, x in enumerate(a, 1):
        q = [i]
        for j, y in enumerate(b, 1):
            q.append(min(p[j] + 1, q[-1] + 1, p[j - 1] + (x != y)))
        p = q
    return p[-1]


def leggi_serie(banco):
    """{chiave: (famiglia, protoforma, {lingua: forma})} delle parole di prova."""
    if banco == 'pie':
        return {r['chiave']: (r['famiglia'], r['protoforma'].split(' '), {l: r[l] for l in I.FIGLIE if r[l] != '-'})
                for r in I.leggi_righe(os.path.join(RADICE, 'dati')) if r['tipo'] == 'prova'}
    with open(os.path.join(RADICE, 'dati', 'latino.tsv'), encoding='utf-8', newline='') as f:
        return {r['chiave']: (r['famiglia'], r['protoforma'].split(' '), {l: r[l] for l in ROMANZE if r[l] != '-'})
                for r in csv.DictReader(f, delimiter='\t', quoting=csv.QUOTE_NONE)}


def file_di(risultati, banco, sistema, parte='test'):
    divisione = 'piega?' if banco == 'pie' else 'famiglia'
    nome, p = glob.escape(sistema.removesuffix('~p')), sistema.endswith('~p')
    base = os.path.join(risultati, banco, divisione)
    trovati = glob.glob(os.path.join(base, nome, 'seme*', f'previsioni_{parte}.tsv')) if not p else []
    fascio = 'fascio10' + ('-p' if p else '')
    return sorted(trovati or glob.glob(os.path.join(base, 'insiemi', nome, '*', fascio, f'previsioni_{parte}.tsv')))


def previsioni(file):
    for p in file:
        with open(p, encoding='utf-8') as f:
            for r in f:
                k, forma = (r.rstrip('\n').split('\t') + [''])[:2]
                yield k, forma.split(' ')


def scala(risultati, banco, sistemi):
    serie = leggi_serie(banco)
    for s in sistemi:
        tot, conta = 0, collections.Counter()
        for k, p in previsioni(file_di(risultati, banco, s)):
            o = serie[k][1]
            tot += 1
            for nome, f in PASSI:
                conta[nome] += p == o if f is None else f(senza_accento(o)) == f(senza_accento(p))
        print(f'{s}: {tot} previsioni; ' + ', '.join(f'{n} {100 * conta[n] / tot:.1f}%' for n, _ in PASSI))


def ossa(seg):
    """Lo scheletro di una forma: consonanti e sonanti in ordine, senza e, o, accenti e laringali; i vale y, u vale w."""
    fuori = []
    for x in seg:
        d = unicodedata.normalize('NFD', x)
        if LARINGALE.match(x) or d[0] in 'eo':
            continue
        d = unicodedata.normalize('NFC', d) if d[0] in 'kg' else re.sub('[\u0301\u0304\u0325]', '', d)
        fuori.append({'i': 'y', 'u': 'w'}.get(d, d))
    return fuori


def comincia(forma, radice):
    a, b = ossa(forma), ossa(radice)
    # la s mobile: *(s)ker- sta anche sotto una parola senza s, e viceversa
    mobile = len(b) > 2 and b[0] == 's' and a[:len(b) - 1] == b[1:] or a[:1] == ['s'] and a[1:1 + len(b)] == b
    return bool(b) and (a[:len(b)] == b or mobile)


def leggi_stirps():
    """(glosse inglesi, primo etimo di ogni voce) dal pacchetto dati di Stirps."""
    def righe(nome):
        with gzip.open(os.path.join(STIRPS, 'dati', nome), 'rt', encoding='utf-8') as f:
            for r in f:
                yield r.rstrip('\n').split('\t')
    voci = {c[0]: (c[1], c[2], None if len(c) < 8 or c[7] in ('', '\\N') else c[7]) for c in righe('lessemi.tsv.gz')}
    accolte = {c[0] for c in righe('ipotesi.tsv.gz') if c[3] == 'accolta'}
    padre = {}
    for c in righe('relazioni.tsv.gz'):
        if c[1] in accolte and c[5] == '1':
            padre.setdefault(c[2], c[3])
    return voci, padre


def radici_di(serie):
    """La prima radice indoeuropea sopra ogni parola, in segmenti, se ha almeno due consonanti o sonanti."""
    voci, padre = leggi_stirps()
    fuori = {}
    for k in serie:
        visti, q = set(), k
        while q in padre and q not in visti:
            visti.add(q)
            q = padre[q]
            v = voci.get(q)
            if v and v[0] == 'ine-pro' and v[1].endswith('-'):
                r = I.protoforma(v[1].rstrip('-')) if '~' not in v[1] and '/' not in v[1] else None
                if r and len(ossa(r)) > 1:                      # di *h₁es- resta una s sola: troppo poco per dire che è lei
                    fuori[k] = r
                break
    return fuori


def radice(risultati, banco, sistemi):
    serie = leggi_serie(banco)
    radici = radici_di(serie)
    vere = {k for k, r in radici.items() if comincia(serie[k][1], r)}
    diverse = {tuple(r) for r in radici.values()}
    a_caso = statistics.mean(comincia(serie[k][1], q) for k, r in radici.items() for q in diverse if q != tuple(r))
    print(f'parole con una radice {len(radici)} su {len(serie)}; la misura riconosce la radice nel {100 * len(vere) / len(radici):.1f}% '
          f'delle protoforme vere e nel {100 * a_caso:.1f}% degli abbinamenti con la radice di un\'altra parola')
    for s in sistemi:
        esatte, giuste = [], []
        for k, p in previsioni(file_di(risultati, banco, s)):
            if k in vere:
                esatte.append(p == serie[k][1])
                giuste.append(comincia(p, radici[k]))
        print(f'{s}: {len(esatte)} previsioni; forma esatta {100 * statistics.mean(esatte):.1f}%, '
              f'radice giusta {100 * statistics.mean(giuste):.1f}%')


def rami(risultati, banco, sistemi):
    serie = leggi_serie(banco)
    quanti = {k: len({I.RAMO[l] for l in f} if banco == 'pie' else f) for k, (_, _, f) in serie.items()}
    molti = 5 if banco == 'pie' else 4
    for s in sistemi:
        esatte = collections.defaultdict(list)
        for k, p in previsioni(file_di(risultati, banco, s)):
            esatte[k].append(p == serie[k][1])
        media = {k: statistics.mean(v) for k, v in esatte.items()}
        gruppi, famiglie = collections.defaultdict(list), collections.defaultdict(list)
        for k in media:
            gruppi[min(quanti[k], 6)].append(media[k])
            famiglie[serie[k][0]].append(k)
        print(f'{s}: ' + ', '.join(f'{n}{"+" if n == 6 else ""}: {100 * statistics.mean(v):.1f}% ({len(v)})'
                                   for n, v in sorted(gruppi.items())))

        def differenza(kk):
            pochi = statistics.mean(media[k] for k in kk if quanti[k] == 2)
            return pochi - statistics.mean(media[k] for k in kk if quanti[k] >= molti)
        caso, elenco = random.Random(7), sorted(famiglie.values())
        d = sorted(differenza([k for f in caso.choices(elenco, k=len(elenco)) for k in f]) for _ in range(2000))
        print(f'   2 meno {molti} o più: {100 * differenza(list(media)):+.1f} punti, da {100 * d[50]:+.1f} a {100 * d[1949]:+.1f} '
              'riestraendo le famiglie')


def spia(risultati, banco, modello, uscita):
    sys.path.insert(0, os.path.join(STIRPS, 'import'))
    from controlla_sensi import legate, parole
    from ricostruzione import serie as S
    serie = leggi_serie(banco)
    pacchetto = S.Pacchetto(os.path.join(STIRPS, 'dati'))
    voci, _ = leggi_stirps()
    attese = collections.defaultdict(list)
    for parte in (('test',) if banco == 'pie' else ('dev', 'test')):
        for p in file_di(risultati, banco, modello, parte):
            with open(p, encoding='utf-8') as f:
                for r in f:
                    k, lingua, forma = (r.rstrip('\n').split('\t') + ['', ''])[:3]
                    if k in serie and lingua in serie[k][2]:
                        attese[(k, lingua)].append(forma.split(' '))
    figlie = {}
    for k in {k for k, _ in attese}:
        if banco == 'pie':
            attestate, _ = I.discendenti(pacchetto, k, set(I.FIGLIE), set(I.INTERMEDIE))
            figlie[k] = {l: c for l, (c, _) in I.posti(attestate).items()}
        else:
            figlie[k] = {l: c[2] for l, c in pacchetto.riflessi(k, set(ROMANZE), S.COMPITI['latino']['profondita'])[0].items()}
    righe = []
    for (k, lingua), pp in attese.items():
        v = serie[k][2][lingua].split(' ')
        f = figlie[k].get(lingua)
        a, b = parole(voci[k][2] or ''), parole((voci[f][2] if f else None) or '')
        righe.append((sum(distanza(p, v) / max(len(p), len(v)) for p in pp) / len(pp), 'senza glossa' if not a or not b else
                      'evidente' if legate(a, b) else 'non evidente', k, lingua, f or '', ''.join(v),
                      collections.Counter(''.join(p) for p in pp).most_common(1)[0][0], voci[k][2] or '', (voci[f][2] if f else '') or ''))
    righe.sort(key=lambda r: (-r[0], r[2], r[3]))
    with open(uscita, 'w', encoding='utf-8') as f:
        f.write('distanza\tsenso\tprotoforma\tlingua\tfiglia\tforma\tattesa\tglossa della protoforma\tglossa della figlia\n')
        for r in righe:
            f.write('\t'.join([f'{r[0]:.3f}', *r[1:]]) + '\n')
    print(f'{len(righe)} figlie in {uscita}')


if __name__ == '__main__':
    comando, risultati, banco, *resto = sys.argv[1:]
    {'scala': scala, 'radice': radice, 'rami': rami, 'spia': spia}[comando](risultati, banco, *([resto] if comando != 'spia' else resto))
