"""La prova a rotazione del banco «pie» (indoeuropeo.py): le cinque pieghe messe insieme.

In ogni piega un sistema si allena senza le parole di prova di quella piega (e senza le loro parenti) e le ricostruisce;
messe insieme, le cinque prove coprono ogni parola una volta. Un «gruppo» è lo stesso seme (o gli stessi semi) in tutte e
cinque: la sua esattezza è quella sulle parole di tutte le pieghe, e media e deviazione standard sono tra i gruppi.

Tra due sistemi si fanno le due prove del blocco 4, con le stesse regole: tra i gruppi (il t di Student appaiato se sono gli
stessi, se no il t di Welch) e tra le parole (l'intervallo al 95% riestraendo le famiglie intere). I confronti fissati prima
dei risultati stanno in conf/stato_arte.json, sotto «pie» e «pieghe».

Accanto all'esattezza, solo descrittive: «lasca» conta per giuste le forme uguali a meno dell'accento e di quale laringale
(h₁, h₂, h₃, H), che spesso le figlie non possono dire; l'esattezza per numero di rami attestati; e quella sulle parole con un
ramo solo (la parte «altre»), che non decidono niente."""
import glob
import json
import os

from . import dati, indoeuropeo, misure, statistica
from .indoeuropeo import lasca

PARTI = ('dev', 'test', 'altre')


def forme(percorso):
    with open(percorso, encoding='utf-8') as f:
        return {k: v.split(' ') if v else [] for k, v in ((r.rstrip('\n').split('\t') + [''])[:2] for r in f)}


def allenamenti(risultati):
    """[(piega, cartella, risultati.json)] degli allenamenti da soli."""
    for k in range(indoeuropeo.PIEGHE):
        for f in sorted(glob.glob(os.path.join(glob.escape(os.path.join(risultati, 'pie')), f'piega{k}', '*', 'seme*', 'risultati.json'))):
            with open(f, encoding='utf-8') as g:
                yield k, os.path.dirname(f), json.load(g)


def dei_riflessi(r):
    return r.get('conf', {}).get('compito') == 'riflessi'


def raccogli(risultati):
    """{(sistema, fascio): {gruppo: {piega: cartella}}}: gli allenamenti da soli (fascio 1) e gli insiemi; non i modelli dei
    riflessi, che ricostruiscono le figlie."""
    base, out = os.path.join(risultati, 'pie'), {}
    for k, d, r in allenamenti(risultati):
        if not dei_riflessi(r):
            out.setdefault((os.path.basename(os.path.dirname(d)), 1), {}).setdefault(os.path.basename(d)[4:], {})[k] = d
    for k in range(indoeuropeo.PIEGHE):
        for f in glob.glob(os.path.join(glob.escape(base), f'piega{k}', 'insiemi', '*', '*', 'fascio*', 'risultati.json')):
            d = os.path.dirname(f)
            fascio, _, criterio = os.path.basename(d)[len('fascio'):].partition('-')
            gruppo = os.path.dirname(d)
            nome = os.path.basename(os.path.dirname(gruppo)) + ('~p' if criterio == 'p' else '')
            out.setdefault((nome, int(fascio)), {}).setdefault(os.path.basename(gruppo)[4:], {})[k] = d
    return out


class Banco:
    """Le parole del banco: forma giusta, piega, rami e famiglia, lette una volta."""

    def __init__(self, cartella_dati):
        self.oro, self.rami, self.famiglia, self.parte = {}, {}, {}, {}
        for r in indoeuropeo.leggi_righe(cartella_dati):
            if r['bersaglio'] != indoeuropeo.PROTO:
                continue
            k = r['chiave']
            self.oro[k], self.rami[k], self.famiglia[k] = r['protoforma'].split(' '), int(r['rami']), r['famiglia']
        for k in range(indoeuropeo.PIEGHE):
            for s in dati.leggi(cartella_dati, 'pie', f'piega{k}')[1]:
                if s.parte in PARTI:
                    self.parte[(s.parte, k, s.chiave)] = True
        self.parole = {p: {k: [c for q, h, c in self.parte if q == p and h == k] for k in range(indoeuropeo.PIEGHE)}
                       for p in PARTI}


def esiti(cartelle, banco, parte):
    """[(parola, forma ricostruita)] di un gruppo su una parte, tutte le pieghe (lo sviluppo c'è in ognuna: una volta per
    piega); None se una piega non ha le sue previsioni."""
    out = []
    for k, d in sorted(cartelle.items()):
        p = os.path.join(d, f'previsioni_{parte}.tsv')
        if not os.path.exists(p):
            return None
        f = forme(p)
        out += [(c, f.get(c, [])) for c in banco.parole[parte][k]]
    return out


def misure_del_gruppo(cartelle, banco):
    """Le misure di un gruppo con tutte e cinque le pieghe."""
    m = {}
    for parte in PARTI:
        e = esiti(cartelle, banco, parte)
        if not e:
            continue
        giuste = [banco.oro[c] == f for c, f in e]
        m[parte] = {'n': len(e), 'ACC': sum(giuste) / len(e),
                    'TED': sum(misure.distanza(banco.oro[c], f) for c, f in e) / len(e),
                    'lasca': sum(lasca(banco.oro[c]) == lasca(f) for c, f in e) / len(e)}
        if parte == 'test':
            for nome, tiene in (('2 rami', lambda r: r == 2), ('3 rami', lambda r: r == 3), ('4+ rami', lambda r: r > 3)):
                qui = [g for (c, _), g in zip(e, giuste) if tiene(banco.rami[c])]
                m[parte][nome] = sum(qui) / len(qui)
            m['esatte'] = {c: g for (c, _), g in zip(e, giuste)}
    return m


def tabella(risultati, cartella_dati):
    """{(sistema, fascio): {gruppo: misure}} per i gruppi completi, e il banco."""
    banco = Banco(cartella_dati)
    out = {}
    for sistema, gruppi in sorted(raccogli(risultati).items()):
        pieni = {g: misure_del_gruppo(c, banco) for g, c in sorted(gruppi.items()) if len(c) == indoeuropeo.PIEGHE}
        if pieni:
            out[sistema] = pieni
    return out, banco


def confronto(a, b, banco, giri=10000):
    """Due sistemi ({gruppo: misure}) sulle stesse parole: medie, il t tra i gruppi e l'intervallo tra le famiglie."""
    xa, xb = ({g: m['test']['ACC'] for g, m in s.items()} for s in (a, b))
    r = {'a': sum(xa.values()) / len(xa), 'b': sum(xb.values()) / len(xb), 'gruppi': (len(xa), len(xb))}
    if set(xa) == set(xb) and len(xa) > 1:
        _, r['t'], _, r['p'] = statistica.appaiato([xa[g] - xb[g] for g in sorted(xa)])
        r['prova'] = 't appaiato'
    elif len(xa) > 1 and len(xb) > 1:
        def sd(x):
            m = sum(x) / len(x)
            return (sum((v - m) ** 2 for v in x) / (len(x) - 1)) ** 0.5
        r['t'], _, r['p'] = statistica.welch(r['a'], sd(list(xa.values())), len(xa), r['b'], sd(list(xb.values())), len(xb))
        r['prova'] = 't di Welch'
    quote = [{c: sum(m['esatte'][c] for m in s.values()) / len(s) for c in next(iter(s.values()))['esatte']} for s in (a, b)]
    r['differenza'], r['basso'], r['alto'], r['p_famiglie'] = statistica.bootstrap_famiglie(*quote, banco.famiglia, giri)
    r['conta'] = 'p' in r and r['p'] < 0.05 and (r['basso'] > 0 or r['alto'] < 0)
    return r


def _pct(x, segno=False):
    return format(100 * x, '+.2f' if segno else '.2f').replace('.', ',')


def _media(v):
    m = sum(v) / len(v)
    return m, (sum((x - m) ** 2 for x in v) / (len(v) - 1)) ** 0.5 if len(v) > 1 else 0.0


def riassumi(risultati, cartella_dati, confronti=()):
    """La tabella dei sistemi con tutte e cinque le pieghe e i confronti fissati prima."""
    tutti, banco = tabella(risultati, cartella_dati)
    if not tutti:
        return ''
    n = sum(len(v) for v in banco.parole['test'].values())
    righe = [f'**Indoeuropeo, le cinque pieghe insieme** ({n} parole in almeno due rami; ± tra i gruppi):', '',
             '| sistema | fascio | gruppi | sviluppo ACC | prova ACC | prova TED | lasca | 2 rami | 3 rami | 4+ rami | un ramo solo |',
             '|---|---|---|---|---|---|---|---|---|---|---|']
    for (nome, fascio), gruppi in tutti.items():
        def colonna(parte, k):
            v = [m[parte][k] for m in gruppi.values() if parte in m]
            return _media(v) if v else None

        def cella(parte, k):
            c = colonna(parte, k)
            return '–' if c is None else f'{_pct(c[0])}%'
        acc, ted = colonna('test', 'ACC'), colonna('test', 'TED')
        righe.append(f'| {nome} | {fascio} | {len(gruppi)} | {cella("dev", "ACC")} | {_pct(acc[0])}% ± {_pct(acc[1])} | '
                     + f'{ted[0]:.3f}'.replace('.', ',') + ' | '
                     + ' | '.join(cella('test', k) for k in ('lasca', '2 rami', '3 rami', '4+ rami')) + f' | {cella("altre", "ACC")} |')
    riflessi = {}
    for _, _, r in allenamenti(risultati):
        if dei_riflessi(r):
            riflessi.setdefault(r['conf']['nome'], []).append(r['misure']['test'])
    for nome, mm in sorted(riflessi.items()):
        n_figlie = sum(m['n'] for m in mm)
        righe += ['', f'Il modello dei riflessi ({nome}, {len(mm)} allenamenti): dalla protoforma giusta ridà esatte il '
                  f'{_pct(sum(m["ACC"] * m["n"] for m in mm) / n_figlie)}% delle figlie delle parole di prova, distanza media '
                  + f'{sum(m["TED"] * m["n"] for m in mm) / n_figlie:.3f}.'.replace('.', ',', 1)]
    testi = []
    for c in confronti:
        a, b = ((s.partition(':')[0], int(s.partition(':')[2] or 1)) for s in (c['a'], c['b']))
        if a not in tutti or b not in tutti:
            continue
        r = confronto(tutti[a], tutti[b], banco)
        tra = (f'{r["prova"]} {r["t"]:.2f}'.replace('.', ',') + f', p {r["p"]:.2g}'.replace('.', ',')) if 'p' in r else 'un gruppo solo'
        testi.append(f'- {c["nome"]}: {c["a"]} contro {c["b"]}: {_pct(r["a"])}% contro {_pct(r["b"])}%, '
                     f'{_pct(r["differenza"], True)} punti; tra i gruppi {tra}; tra le famiglie da {_pct(r["basso"], True)} a '
                     f'{_pct(r["alto"], True)}' + f' (p {r["p_famiglie"]:.2g})'.replace('.', ',')
                     + ('; **conta**' if r['conta'] else '; non conta'))
    if testi:
        righe += ['', '**Confronti sull’indoeuropeo** (fissati prima dei risultati; contano se passano tutte e due le prove):', ''] + testi
    return '\n'.join(righe)


def confronti_fissati(stato_arte):
    return stato_arte.get('pie', {}).get('pieghe', {}).get('confronti', [])


def salva_misure(risultati, cartella_dati):
    """Le misure per gruppo in risultati/pie/pieghe.json, senza le parole: per i rapporti."""
    tutti, _ = tabella(risultati, cartella_dati)
    p = os.path.join(risultati, 'pie', 'pieghe.json')
    if tutti:
        with open(p, 'w', encoding='utf-8') as f:
            json.dump({f'{n}:{k}': {g: {x: v for x, v in m.items() if x != 'esatte'} for g, m in s.items()}
                       for (n, k), s in tutti.items()}, f, ensure_ascii=False, indent=1, sort_keys=True)
    return p
