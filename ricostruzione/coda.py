"""La coda degli allenamenti per una GPU. I modelli sono piccoli: un allenamento da solo usa una parte minima della
scheda, che passa il tempo ad aspettare Python. Quindi molti allenamenti insieme, in processi separati: un elenco di
lavori (banco, divisione, configurazione, seme) in ordine di priorità, eseguiti da N processi; appena uno finisce ne
parte un altro, e la GPU non resta ferma. N lo sceglie la prova di velocità (velocita()).

Un lavoro già fatto (c'è il suo risultati.json) si salta: dopo un guasto si riparte da dove ci si era fermati. Un
lavoro fallito si ritenta una volta, in fondo alla coda.

Il cancello: una configurazione con un riferimento pubblicato (la chiave «riferimento» del suo file) va sugli altri
banchi solo se sul banco di riferimento la media dell'ACC di prova, su almeno 10 semi, non sta sotto la media
pubblicata meno una deviazione standard. Un modello che non ridà i numeri pubblicati non si usa altrove.

Il file dei lavori: una riga per gruppo, «banco divisione configurazione semi»; «#» comincia un commento.

    wikihan ufficiale conf/transformer_kim.json 0-19
"""
import collections
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import time

RADICE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
MINIMO_CANCELLO = 10

Lavoro = collections.namedtuple('Lavoro', 'banco divisione conf seme')


def semi(testo):
    """0-19 o 0,3,7: i semi degli allenamenti."""
    out = []
    for parte in testo.split(','):
        a, _, b = parte.partition('-')
        out += list(range(int(a), int(b) + 1)) if b else [int(a)]
    return out


def leggi_lavori(percorso):
    lavori = []
    with open(percorso, encoding='utf-8') as f:
        for n, riga in enumerate(f, 1):
            campi = riga.split('#', 1)[0].split()
            if not campi:
                continue
            if len(campi) != 4:
                raise ValueError(f'{percorso}:{n}: servono banco, divisione, configurazione e semi')
            banco, divisione, conf, s = campi
            lavori += [Lavoro(banco, divisione, conf, seme) for seme in semi(s)]
    return lavori


def leggi_conf(percorso):
    with open(os.path.join(RADICE, percorso) if not os.path.isabs(percorso) else percorso, encoding='utf-8') as f:
        return json.load(f)


def cartella(risultati, lavoro, nome):
    return os.path.join(risultati, lavoro.banco, lavoro.divisione, nome, f'seme{lavoro.seme}')


def fatto(risultati, lavoro, nome):
    return os.path.exists(os.path.join(cartella(risultati, lavoro, nome), 'risultati.json'))


def acc_di_prova(risultati, banco, divisione, nome):
    base = os.path.join(risultati, banco, divisione, nome)
    out = []
    if os.path.isdir(base):
        for d in sorted(os.listdir(base)):
            p = os.path.join(base, d, 'risultati.json')
            if os.path.exists(p):
                with open(p, encoding='utf-8') as f:
                    out.append(json.load(f)['misure']['test']['ACC'])
    return out


def cancello(conf, lavoro, risultati):
    """(passa, motivo). passa è None se il riferimento non ha ancora abbastanza semi."""
    rif = conf.get('riferimento')
    if not rif or (lavoro.banco, lavoro.divisione) == (rif['banco'], rif['divisione']):
        return True, 'senza cancello'
    acc = acc_di_prova(risultati, rif['banco'], rif['divisione'], conf['nome'])
    if len(acc) < MINIMO_CANCELLO:
        return None, f'sul banco di riferimento {rif["banco"]} ci sono {len(acc)} semi su almeno {MINIMO_CANCELLO}'
    media, soglia = sum(acc) / len(acc), rif['ACC'] - rif['dev_std']
    motivo = (f'{rif["banco"]}: media {100 * media:.2f}% su {len(acc)} semi, pubblicata {100 * rif["ACC"]:.2f}% ± '
              f'{100 * rif["dev_std"]:.2f}, soglia {100 * soglia:.2f}%')
    return media >= soglia, motivo


def senza_credenziali(testo):
    """Toglie da un messaggio di git l'eventuale utente e token di un indirizzo (https://utente:token@github.com)."""
    return re.sub(r'://[^/@\s]+@', '://***@', testo)


def spingi(risultati, ramo, registro=print):
    """Copia i risultati nella copia di lavoro del ramo dei risultati (accanto a questa, con git worktree) e li spinge
    su GitHub. Se non riesce (niente credenziali, niente rete) lo dice e restituisce False: i risultati restano qui."""
    copia = RADICE.rstrip('/') + '-' + ramo

    def git(*argomenti, dove=RADICE):
        try:                                            # mai fermi ad aspettare una password che nessuno scrive
            return subprocess.run(['git', *argomenti], cwd=dove, capture_output=True, text=True, timeout=600,
                                  env={**os.environ, 'GIT_TERMINAL_PROMPT': '0'})
        except (OSError, subprocess.SubprocessError) as e:
            return subprocess.CompletedProcess(argomenti, 1, '', str(e))

    if not os.path.isdir(copia):
        base = f'origin/{ramo}' if git('fetch', '-q', 'origin', ramo).returncode == 0 else 'HEAD'
        r = git('worktree', 'add', '-q', '-B', ramo, copia, base)
        if r.returncode:
            registro(f'spinta: non riesco a creare la copia del ramo {ramo}: {senza_credenziali(r.stderr.strip())[:300]}')
            return False
    shutil.copytree(risultati, os.path.join(copia, 'risultati'), dirs_exist_ok=True)
    git('add', '-f', 'risultati', dove=copia)
    if git('diff', '--cached', '--quiet', dove=copia).returncode == 0:
        return True
    identita = [] if git('config', 'user.email', dove=copia).stdout.strip() else [
        '-c', 'user.name=Coda della GPU', '-c', 'user.email=coda@localhost']
    n = sum('risultati.json' in f for _, _, f in os.walk(os.path.join(copia, 'risultati')))
    r = git(*identita, 'commit', '-q', '-m', f'Risultati della GPU: {n} allenamenti', dove=copia)
    if r.returncode == 0:
        r = git('push', '-q', 'origin', f'{ramo}:{ramo}', dove=copia)
    if r.returncode:
        registro(f'spinta non riuscita: {senza_credenziali((r.stderr or r.stdout).strip())[:300]}')
        return False
    registro(f'spinta: {n} allenamenti sul ramo {ramo}')
    return True


def comando(lavoro, risultati, dati, dispositivo, fili, epoche=None):
    c = [sys.executable, '-m', 'ricostruzione', 'allena', '--banco', lavoro.banco, '--divisione', lavoro.divisione,
         '--conf', lavoro.conf, '--semi', str(lavoro.seme), '--dispositivo', dispositivo, '--fili', str(fili),
         '--risultati', risultati, '--dati', dati]
    return c + (['--epoche', str(epoche)] if epoche else [])


def esegui(lavori, paralleli, risultati, dati, dispositivo='cuda', fili=1, epoche=None, cancelli=True, ramo=None,
           spingi_ogni=10, registro=print, attesa=2.0):
    """Esegue i lavori con paralleli processi insieme. Restituisce i conteggi (fatti, saltati, falliti, bloccati)."""
    conti = collections.Counter()
    confs, da_fare = {}, collections.deque()
    for lav in lavori:
        conf = confs.setdefault(lav.conf, leggi_conf(lav.conf))
        if fatto(risultati, lav, conf['nome']):
            conti['già fatti'] += 1
            continue
        if cancelli:
            passa, motivo = cancello(conf, lav, risultati)
            if not passa:
                conti['fermati dal cancello'] += 1
                registro(f'{lav.banco}/{lav.divisione} {conf["nome"]} seme {lav.seme}: non parte ({motivo})')
                continue
        da_fare.append(lav)
    registri = os.path.join(risultati, 'registri')
    os.makedirs(registri, exist_ok=True)
    tentativi, attivi, dall_ultima_spinta = collections.Counter(), {}, 0
    registro(f'coda: {len(da_fare)} allenamenti, {paralleli} insieme ({conti["già fatti"]} già fatti)')
    while da_fare or attivi:
        while da_fare and len(attivi) < paralleli:
            lav = da_fare.popleft()
            nome = confs[lav.conf]['nome']
            tentativi[lav] += 1
            log = open(os.path.join(registri, f'{lav.banco}_{lav.divisione}_{nome}_seme{lav.seme}.txt'), 'a',
                       encoding='utf-8')
            p = subprocess.Popen(comando(lav, risultati, dati, dispositivo, fili, epoche), cwd=RADICE, stdout=log,
                                 stderr=subprocess.STDOUT)
            attivi[p] = (lav, nome, time.time(), log)
        time.sleep(attesa)
        for p in [p for p in attivi if p.poll() is not None]:
            lav, nome, t0, log = attivi.pop(p)
            log.close()
            durata = (time.time() - t0) / 60
            etichetta = f'{lav.banco}/{lav.divisione} {nome} seme {lav.seme}'
            if p.returncode == 0 and fatto(risultati, lav, nome):
                with open(os.path.join(cartella(risultati, lav, nome), 'risultati.json'), encoding='utf-8') as f:
                    t = json.load(f)['misure']['test']
                conti['fatti'] += 1
                dall_ultima_spinta += 1
                registro(f'{etichetta}: ACC {100 * t["ACC"]:.2f}% TED {t["TED"]:.3f} in {durata:.1f} min '
                         f'({len(da_fare)} in coda, {len(attivi)} in corso)')
            elif tentativi[lav] < 2:
                registro(f'{etichetta}: fallito (uscita {p.returncode}), si ritenta in fondo alla coda')
                da_fare.append(lav)
            else:
                conti['falliti'] += 1
                registro(f'{etichetta}: fallito due volte, si lascia (vedi registri/)')
        if ramo and dall_ultima_spinta >= spingi_ogni:
            spingi(risultati, ramo, registro)
            dall_ultima_spinta = 0
    if ramo and dall_ultima_spinta:
        spingi(risultati, ramo, registro)
    return conti


def velocita(confs, banco, divisione, paralleli, epoche, dati, dispositivo='cuda', fili=1, registro=print):
    """La prova di velocità: per ogni N, N allenamenti corti insieme (le configurazioni alternate) in una cartella
    temporanea. Dai secondi per epoca di ciascuno, quanti allenamenti completi l'ora farebbe il pod con N processi.
    Consiglia il più piccolo N che arriva al 95% del massimo."""
    epoche_piene = {c: leggi_conf(c)['allenamento']['epoche'] for c in confs}
    misure = []
    for n in paralleli:
        with tempfile.TemporaryDirectory(prefix='velocita') as tmp:
            lavori = [Lavoro(banco, divisione, confs[i % len(confs)], i) for i in range(n)]
            t0 = time.time()
            esegui(lavori, n, tmp, dati, dispositivo, fili, epoche, cancelli=False, registro=lambda x: None)
            per_epoca, l_ora = collections.defaultdict(list), 0.0
            for lav in lavori:
                nome = leggi_conf(lav.conf)['nome']
                if fatto(tmp, lav, nome):
                    with open(os.path.join(cartella(tmp, lav, nome), 'risultati.json'), encoding='utf-8') as f:
                        s = json.load(f)['secondi_per_epoca']
                    per_epoca[nome].append(s)
                    l_ora += 3600 / (s * epoche_piene[lav.conf])
        m = {'paralleli': n, 'allenamenti_ora': round(l_ora, 1), 'minuti': round((time.time() - t0) / 60, 1),
             'secondi_per_epoca': {k: round(sorted(v)[len(v) // 2], 3) for k, v in per_epoca.items()},
             'riusciti': sum(len(v) for v in per_epoca.values())}
        misure.append(m)
        registro(f'{n} insieme: {m["allenamenti_ora"]} allenamenti completi l’ora; secondi per epoca '
                 f'{m["secondi_per_epoca"]} ({m["riusciti"]} riusciti su {n})')
    validi = [m for m in misure if m['riusciti'] == m['paralleli']]
    if not validi:
        return {'consigliati': None, 'misure': misure}
    massimo = max(m['allenamenti_ora'] for m in validi)
    scelta = min(m['paralleli'] for m in validi if m['allenamenti_ora'] >= 0.95 * massimo)
    registro(f'consigliati: {scelta} insieme ({massimo} allenamenti l’ora al massimo)')
    return {'consigliati': scelta, 'misure': misure}
