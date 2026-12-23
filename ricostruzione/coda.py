"""La coda degli allenamenti per una GPU. I modelli sono piccoli: un allenamento da solo usa una parte minima della
scheda, che passa il tempo ad aspettare Python. Quindi molti allenamenti insieme, in processi separati: un elenco di
lavori (banco, divisione, configurazione, seme) in ordine di priorità, eseguiti da N processi; appena uno finisce ne
parte un altro, e la GPU non resta ferma. N lo sceglie la prova di velocità (velocita()).

Un lavoro già fatto (c'è il suo risultati.json) si salta: dopo un guasto si riparte da dove ci si era fermati. Un
lavoro fallito si ritenta una volta, in fondo alla coda.

Il cancello: una configurazione con un riferimento pubblicato (la chiave «riferimento» del suo file) va sugli altri
banchi solo se sul banco di riferimento la media dell'ACC di prova, su almeno 10 semi, non sta sotto la media
pubblicata meno una deviazione standard. Un modello che non ridà i numeri pubblicati non si usa altrove. Il
riferimento può nominare un'altra configurazione («nome»): il DPD del latino, senza un numero pubblicato sui nostri dati,
dipende da quello di WikiHan.

Il file dei lavori: una riga per gruppo di allenamenti, «banco divisione configurazione semi»; «#» comincia un
commento. Una riga «insiemi» chiede gli insiemi di modelli già allenati: «insiemi banco divisione conf[+conf…] semi
dimensione fasci». I semi si dividono in gruppi consecutivi della dimensione data, e ogni gruppo è un lavoro: con più
configurazioni il gruppo i prende gli stessi semi da ciascuna (5 Transformer e 5 GRU), con dimensione 1 ogni modello
fa da solo. Un insieme parte appena ci sono i pesi di tutti i suoi membri, mentre gli altri allenamenti continuano;
un allenamento fatto ma senza pesi (dopo una ripresa su un pod nuovo) si rifà solo se un insieme ancora da fare ne ha
bisogno.

Una riga «riclassifica» riordina le candidate del fascio di quegli insiemi con un modello dei riflessi (blocco 5):
«riclassifica banco divisione conf[+conf…] semi dimensione fascio conf_riflessi semi_riflessi». I gruppi si fanno
come per gli insiemi, e il gruppo i va con l'i-esimo seme dei riflessi (tanti gruppi quanti semi). Parte quando ci
sono le candidate del gruppo e i pesi del suo modello dei riflessi, che si allena con una riga normale.

    wikihan ufficiale conf/transformer_kim.json 0-19
    insiemi wikihan ufficiale conf/transformer_kim.json+conf/gru_lu.json 20-24 5 1,5
    riclassifica wikihan ufficiale conf/gru_lu.json 20-39 1 10 conf/riflessi_jambu.json 0-19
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

from . import misure

RADICE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
MINIMO_CANCELLO = 10

Lavoro = collections.namedtuple('Lavoro', 'banco divisione conf seme')
Gruppo = collections.namedtuple('Gruppo', 'banco divisione confs semi fasci')    # un insieme di modelli allenati
# le candidate di un insieme (confs, semi, fascio) riordinate con un modello dei riflessi (conf e seme)
Riclassifica = collections.namedtuple('Riclassifica', 'banco divisione confs semi fascio riflessi seme_riflessi')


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
            if campi[0] == 'riclassifica':
                if len(campi) != 9:
                    raise ValueError(f'{percorso}:{n}: servono riclassifica, banco, divisione, configurazioni, semi, '
                                     f'dimensione, fascio, configurazione dei riflessi e semi dei riflessi')
                _, banco, divisione, confs, s, dim, fascio, riflessi, sr = campi
                tutti, dim, sr = semi(s), int(dim), semi(sr)
                if dim < 1 or len(tutti) % dim or len(tutti) // dim != len(sr):
                    raise ValueError(f'{percorso}:{n}: {len(tutti)} semi in gruppi da {dim} non fanno {len(sr)} gruppi, '
                                     f'uno per seme dei riflessi')
                lavori += [Riclassifica(banco, divisione, tuple(confs.split('+')), tuple(tutti[i * dim:(i + 1) * dim]),
                                        int(fascio), riflessi, r) for i, r in enumerate(sr)]
                continue
            if campi[0] == 'insiemi':
                if len(campi) != 7:
                    raise ValueError(f'{percorso}:{n}: servono insiemi, banco, divisione, configurazioni, semi, '
                                     f'dimensione e fasci')
                _, banco, divisione, confs, s, dim, fasci = campi
                tutti, dim = semi(s), int(dim)
                if dim < 1 or len(tutti) % dim:
                    raise ValueError(f'{percorso}:{n}: {len(tutti)} semi non si dividono in gruppi da {dim}')
                lavori += [Gruppo(banco, divisione, tuple(confs.split('+')), tuple(tutti[i:i + dim]),
                                  tuple(int(k) for k in fasci.split(','))) for i in range(0, len(tutti), dim)]
                continue
            if len(campi) != 4:
                raise ValueError(f'{percorso}:{n}: servono banco, divisione, configurazione e semi')
            banco, divisione, conf, s = campi
            lavori += [Lavoro(banco, divisione, conf, seme) for seme in semi(s)]
    return lavori


def processori():
    """I processori che il contenitore può usare davvero: la quota del cgroup se c'è, altrimenti l'affinità (nproc).
    Su un pod nproc conta spesso quelli dell'intera macchina."""
    try:
        with open('/sys/fs/cgroup/cpu.max', encoding='utf-8') as f:
            quota, periodo = f.read().split()
        if quota != 'max':
            return max(1, int(int(quota) / int(periodo)))
    except (OSError, ValueError):
        pass
    return len(os.sched_getaffinity(0))


def leggi_conf(percorso):
    with open(os.path.join(RADICE, percorso) if not os.path.isabs(percorso) else percorso, encoding='utf-8') as f:
        return json.load(f)


def nome_gruppo(nomi, n):
    """Il nome di un sistema fatto di insiemi: transformer_kim_x5+gru_lu_x5; un modello da solo: gru_lu_x1."""
    return '+'.join(f'{nome}_x{n}' for nome in nomi)


def intervallo(s):
    s = sorted(s)
    return f'{s[0]}-{s[-1]}' if len(s) > 1 and s == list(range(s[0], s[-1] + 1)) else ','.join(map(str, s))


def cartella(risultati, lavoro, nome):
    if isinstance(lavoro, (Gruppo, Riclassifica)):
        return os.path.join(risultati, lavoro.banco, lavoro.divisione, 'insiemi', nome, f'semi{intervallo(lavoro.semi)}')
    return os.path.join(risultati, lavoro.banco, lavoro.divisione, nome, f'seme{lavoro.seme}')


def pesi(risultati, lavoro, nome):
    return os.path.join(cartella(risultati, lavoro, nome), 'modello.pt')


def membri(gruppo):
    return [Lavoro(gruppo.banco, gruppo.divisione, c, s) for c in gruppo.confs for s in gruppo.semi]


def base(r):
    """L'insieme di cui una riclassificazione riordina le candidate."""
    return Gruppo(r.banco, r.divisione, r.confs, r.semi, (r.fascio,))


def riflesso(r):
    """L'allenamento del modello dei riflessi di una riclassificazione."""
    return Lavoro(r.banco, r.divisione, r.riflessi, r.seme_riflessi)


def candidate(risultati, gruppo, nome, fascio):
    """I file delle candidate di sviluppo e di prova di un insieme con il fascio."""
    d = os.path.join(cartella(risultati, gruppo, nome), f'fascio{fascio}')
    return [os.path.join(d, f'candidate_{p}.tsv.gz') for p in ('dev', 'test')]


def fasci_di(lavoro):
    return lavoro.fasci if isinstance(lavoro, Gruppo) else (lavoro.fascio,)


def fatto(risultati, lavoro, nome, servono_pesi=False):
    if isinstance(lavoro, Riclassifica):                # la prima metà: le misure le scrive concludi()
        return os.path.exists(os.path.join(cartella(risultati, lavoro, nome), 'griglia.json'))
    if isinstance(lavoro, Gruppo):
        return all(os.path.exists(os.path.join(cartella(risultati, lavoro, nome), f'fascio{k}', 'risultati.json'))
                   for k in fasci_di(lavoro))
    return (os.path.exists(os.path.join(cartella(risultati, lavoro, nome), 'risultati.json'))
            and (not servono_pesi or os.path.exists(pesi(risultati, lavoro, nome))))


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
    nome = rif.get('nome', conf['nome'])
    acc = acc_di_prova(risultati, rif['banco'], rif['divisione'], nome)
    if len(acc) < MINIMO_CANCELLO:
        return None, f'sul banco di riferimento {rif["banco"]} {nome} ha {len(acc)} semi su almeno {MINIMO_CANCELLO}'
    media, soglia = sum(acc) / len(acc), rif['ACC'] - rif['dev_std']
    motivo = (f'{rif["banco"]}, {nome}: media {100 * media:.2f}% su {len(acc)} semi, pubblicata {100 * rif["ACC"]:.2f}% ± '
              f'{100 * rif["dev_std"]:.2f}, soglia {100 * soglia:.2f}%')
    return media >= soglia, motivo


def senza_credenziali(testo):
    """Toglie da un messaggio di git l'eventuale utente e token di un indirizzo (https://utente:token@github.com)."""
    return re.sub(r'://[^/@\s]+@', '://***@', testo)


def copia_risultati(risultati, destinazione):
    """I risultati senza i pesi dei modelli, che restano sul disco del pod: sul ramo vanno misure e previsioni."""
    shutil.copytree(risultati, destinazione, dirs_exist_ok=True, ignore=shutil.ignore_patterns('*.pt', '*.pt.tmp'))


def conta_allenamenti(risultati):
    return sum('risultati.json' in f for d, _, f in os.walk(risultati)
               if f'{os.sep}insiemi{os.sep}' not in d + os.sep)


def prepara_consegna(risultati, cartella):
    """I risultati (senza i pesi) in un solo archivio, cartella/risultati.tgz, scritto in un file temporaneo e poi
    rinominato: chi lo scarica (dal pod, per HTTP) non lo trova mai a metà. Serve quando il pod non ha credenziali
    per GitHub: i risultati li ritira e li spinge sul ramo chi lo segue da fuori (ritira())."""
    import tarfile
    os.makedirs(cartella, exist_ok=True)
    finale = os.path.join(cartella, 'risultati.tgz')
    with tarfile.open(finale + '.tmp', 'w:gz') as t:
        t.add(risultati, arcname='risultati', filter=lambda m: None if m.name.endswith(('.pt', '.pt.tmp')) else m)
    os.replace(finale + '.tmp', finale)
    return finale


def scarica_consegna(url, destinazione):
    """Scarica l'archivio dei risultati da url e lo estrae in destinazione (solo file e cartelle normali, dentro
    destinazione): restituisce la cartella risultati estratta."""
    import tarfile
    import urllib.request
    os.makedirs(destinazione, exist_ok=True)
    archivio = os.path.join(destinazione, 'risultati.tgz')
    richiesta = urllib.request.Request(url, headers={'User-Agent': 'stirps-ricostruzione/1.0'})   # il proxy di RunPod
    with urllib.request.urlopen(richiesta, timeout=300) as r, open(archivio, 'wb') as f:          # rifiuta Python-urllib
        shutil.copyfileobj(r, f)
    with tarfile.open(archivio) as t:
        t.extractall(destinazione, filter='data')
    return os.path.join(destinazione, 'risultati')


def ritira(url, ramo, remoto='origin', registro=print):
    """Ritira i risultati consegnati da un pod (scarica_consegna) e li spinge sul ramo con spingi()."""
    with tempfile.TemporaryDirectory(prefix='ritiro') as tmp:
        cartella = scarica_consegna(url, tmp)
        registro(f'ritirati {conta_allenamenti(cartella)} allenamenti da {url}')
        return spingi(cartella, ramo, registro, remoto)


def spingi(risultati, ramo, registro=print, remoto='origin'):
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
        base = f'{remoto}/{ramo}' if git('fetch', '-q', remoto, ramo).returncode == 0 else 'HEAD'
        r = git('worktree', 'add', '-q', '-B', ramo, copia, base)
        if r.returncode:
            registro(f'spinta: non riesco a creare la copia del ramo {ramo}: {senza_credenziali(r.stderr.strip())[:300]}')
            return False
    copia_risultati(risultati, os.path.join(copia, 'risultati'))
    git('add', '-f', 'risultati', dove=copia)
    if git('diff', '--cached', '--quiet', dove=copia).returncode == 0:
        return True
    identita = [] if git('config', 'user.email', dove=copia).stdout.strip() else [
        '-c', 'user.name=Coda della GPU', '-c', 'user.email=coda@localhost']
    n = conta_allenamenti(os.path.join(copia, 'risultati'))
    r = git(*identita, 'commit', '-q', '-m', f'Risultati della GPU: {n} allenamenti', dove=copia)
    if r.returncode == 0:
        r = git('push', '-q', remoto, f'{ramo}:{ramo}', dove=copia)
    if r.returncode:
        registro(f'spinta non riuscita: {senza_credenziali((r.stderr or r.stdout).strip())[:300]}')
        return False
    registro(f'spinta: {n} allenamenti sul ramo {ramo}')
    return True


def comando(lavoro, risultati, dati, dispositivo, fili, epoche=None):
    if isinstance(lavoro, Riclassifica):
        return [sys.executable, '-m', 'ricostruzione', 'riclassifica', '--banco', lavoro.banco, '--divisione',
                lavoro.divisione, '--conf', ','.join(lavoro.confs), '--semi', ','.join(map(str, lavoro.semi)),
                '--fascio', str(lavoro.fascio), '--riflessi', lavoro.riflessi, '--seme-riflessi',
                str(lavoro.seme_riflessi), '--dispositivo', dispositivo, '--fili', str(fili), '--risultati', risultati,
                '--dati', dati]
    if isinstance(lavoro, Gruppo):
        return [sys.executable, '-m', 'ricostruzione', 'insieme', '--banco', lavoro.banco, '--divisione',
                lavoro.divisione, '--conf', ','.join(lavoro.confs), '--semi', ','.join(map(str, lavoro.semi)),
                '--fasci', ','.join(map(str, lavoro.fasci)), '--dispositivo', dispositivo, '--fili', str(fili),
                '--risultati', risultati, '--dati', dati]
    c = [sys.executable, '-m', 'ricostruzione', 'allena', '--banco', lavoro.banco, '--divisione', lavoro.divisione,
         '--conf', lavoro.conf, '--semi', str(lavoro.seme), '--dispositivo', dispositivo, '--fili', str(fili),
         '--risultati', risultati, '--dati', dati]
    return c + (['--epoche', str(epoche)] if epoche else [])


def esegui(lavori, paralleli, risultati, dati, dispositivo='cuda', fili=1, epoche=None, cancelli=True, ramo=None,
           spingi_ogni=10, registro=print, attesa=2.0, consegna=None):
    """Esegue i lavori con paralleli processi insieme. Ogni spingi_ogni lavori i risultati vanno sul ramo (se c'è) e
    nell'archivio da ritirare (se c'è la cartella della consegna). Restituisce i conteggi (fatti, saltati, falliti,
    bloccati)."""
    conti = collections.Counter()
    confs, da_fare = {}, collections.deque()

    def pubblica():
        if consegna:
            prepara_consegna(risultati, consegna)
        if ramo:
            spingi(risultati, ramo, registro)

    def conf(c):
        return confs.setdefault(c, leggi_conf(c))

    def nome(lav):
        if isinstance(lav, Riclassifica):
            return nome(base(lav)) + '+' + conf(lav.riflessi)['nome']
        if isinstance(lav, Gruppo):
            return nome_gruppo([conf(c)['nome'] for c in lav.confs], len(lav.semi))
        return conf(lav.conf)['nome']

    def etichetta(lav):
        if isinstance(lav, Riclassifica):
            return (f'{lav.banco}/{lav.divisione} riclassifica {nome(lav)} semi {intervallo(lav.semi)}, riflessi seme '
                    f'{lav.seme_riflessi}')
        if isinstance(lav, Gruppo):
            return f'{lav.banco}/{lav.divisione} insieme {nome(lav)} semi {intervallo(lav.semi)}'
        return f'{lav.banco}/{lav.divisione} {nome(lav)} seme {lav.seme}'

    def chiave(m):
        return m.banco, m.divisione, conf(m.conf)['nome'], m.seme

    def pronto(lav):
        if isinstance(lav, Riclassifica):
            b = base(lav)
            return (all(os.path.exists(p) for p in candidate(risultati, b, nome(b), lav.fascio))
                    and os.path.exists(pesi(risultati, riflesso(lav), nome(riflesso(lav)))))
        return not isinstance(lav, Gruppo) or all(os.path.exists(pesi(risultati, m, nome(m))) for m in membri(lav))

    def servono_a(lav):
        """Gli allenamenti di cui un lavoro ancora da fare ha bisogno dei pesi."""
        if isinstance(lav, Riclassifica):
            return [riflesso(lav)]
        return membri(lav) if isinstance(lav, Gruppo) else []

    # i membri degli insiemi e i modelli dei riflessi ancora da usare: per loro un allenamento senza i pesi non conta
    # come fatto
    servono = {chiave(m) for g in lavori if not isinstance(g, Lavoro) and not fatto(risultati, g, nome(g))
               for m in servono_a(g)}
    for lav in lavori:
        serve = isinstance(lav, Lavoro) and chiave(lav) in servono
        if fatto(risultati, lav, nome(lav), serve):
            conti['già fatti'] += 1
            continue
        if cancelli:
            esiti = [cancello(conf(c), lav, risultati) for c in (lav.confs if not isinstance(lav, Lavoro) else [lav.conf])]
            if not all(passa for passa, _ in esiti):
                conti['fermati dal cancello'] += 1
                registro(f'{etichetta(lav)}: non parte ({"; ".join(m for passa, m in esiti if not passa)})')
                continue
        da_fare.append(lav)
    registri = os.path.join(risultati, 'registri')
    os.makedirs(registri, exist_ok=True)
    tentativi, attivi, dall_ultima_spinta = collections.Counter(), {}, 0
    n_insiemi = sum(isinstance(l, Gruppo) for l in da_fare)
    n_ricl = sum(isinstance(l, Riclassifica) for l in da_fare)
    registro(f'coda: {len(da_fare) - n_insiemi - n_ricl} allenamenti, {n_insiemi} insiemi e {n_ricl} riclassificazioni, '
             f'{paralleli} insieme ({conti["già fatti"]} già fatti)')
    if da_fare:
        misure.prepara()                                # la cache di LingPy, prima dei processi insieme
    while da_fare or attivi:
        while len(attivi) < paralleli:
            lav = next((l for l in da_fare if pronto(l)), None)
            if lav is None:
                break
            da_fare.remove(lav)
            tentativi[lav] += 1
            n = nome(lav)
            file = (f'{lav.banco}_{lav.divisione}_riclassifica_{n}_semi{intervallo(lav.semi)}.txt'
                    if isinstance(lav, Riclassifica) else
                    f'{lav.banco}_{lav.divisione}_insiemi_{n}_semi{intervallo(lav.semi)}.txt' if isinstance(lav, Gruppo)
                    else f'{lav.banco}_{lav.divisione}_{n}_seme{lav.seme}.txt')
            log = open(os.path.join(registri, file), 'a', encoding='utf-8')
            p = subprocess.Popen(comando(lav, risultati, dati, dispositivo, fili, epoche), cwd=RADICE, stdout=log,
                                 stderr=subprocess.STDOUT)
            attivi[p] = (lav, n, time.time(), log)
        if not attivi:                                  # niente in corso e niente pronto: i membri non arriveranno
            for lav in da_fare:
                conti['falliti'] += 1
                registro(f'{etichetta(lav)}: non può partire, mancano i pesi di qualche membro')
            da_fare.clear()
            break
        time.sleep(attesa)
        for p in [p for p in attivi if p.poll() is not None]:
            lav, n, t0, log = attivi.pop(p)
            log.close()
            durata = (time.time() - t0) / 60
            if p.returncode == 0 and fatto(risultati, lav, n, isinstance(lav, Lavoro) and chiave(lav) in servono):
                conti['fatti'] += 1
                dall_ultima_spinta += 1
                if isinstance(lav, Riclassifica):
                    with open(os.path.join(cartella(risultati, lav, n), 'griglia.json'), encoding='utf-8') as f:
                        b, w, acc = json.load(f)['ottimo']
                    esito = f'ottimo sullo sviluppo con {b} candidate e peso {w}: ACC {100 * acc:.2f}%'
                elif isinstance(lav, Gruppo):
                    esito = []
                    for k in fasci_di(lav):
                        with open(os.path.join(cartella(risultati, lav, n), f'fascio{k}', 'risultati.json'),
                                  encoding='utf-8') as f:
                            t = json.load(f)['misure']['test']
                        esito.append(f'fascio {k} ACC {100 * t["ACC"]:.2f}% TED {t["TED"]:.3f}')
                    esito = ', '.join(esito)
                else:
                    with open(os.path.join(cartella(risultati, lav, n), 'risultati.json'), encoding='utf-8') as f:
                        t = json.load(f)['misure']['test']
                    esito = f'ACC {100 * t["ACC"]:.2f}% TED {t["TED"]:.3f}'
                registro(f'{etichetta(lav)}: {esito} in {durata:.1f} min ({len(da_fare)} in coda, {len(attivi)} in corso)')
            elif tentativi[lav] < 2:
                registro(f'{etichetta(lav)}: fallito (uscita {p.returncode}), si ritenta in fondo alla coda')
                da_fare.append(lav)
            else:
                conti['falliti'] += 1
                registro(f'{etichetta(lav)}: fallito due volte, si lascia (vedi registri/)')
        if dall_ultima_spinta >= spingi_ogni:
            pubblica()
            dall_ultima_spinta = 0
    if dall_ultima_spinta:
        pubblica()
    return conti


def velocita(confs, banco, divisione, paralleli, epoche, dati, dispositivo='cuda', fili=1, registro=print):
    """La prova di velocità: per ogni N, N allenamenti corti insieme (le configurazioni alternate) in una cartella
    temporanea. Dai secondi per epoca di ciascuno, quanti allenamenti completi l'ora farebbe il pod con N processi.
    Consiglia il più piccolo N che arriva al 95% del massimo."""
    epoche_piene = {c: leggi_conf(c)['allenamento']['epoche'] for c in confs}
    prove = []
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
        prove.append(m)
        registro(f'{n} insieme: {m["allenamenti_ora"]} allenamenti completi l’ora; secondi per epoca '
                 f'{m["secondi_per_epoca"]} ({m["riusciti"]} riusciti su {n})')
    validi = [m for m in prove if m['riusciti'] == m['paralleli']]
    if not validi:
        return {'consigliati': None, 'misure': prove}
    massimo = max(m['allenamenti_ora'] for m in validi)
    scelta = min(m['paralleli'] for m in validi if m['allenamenti_ora'] >= 0.95 * massimo)
    registro(f'consigliati: {scelta} insieme ({massimo} allenamenti l’ora al massimo)')
    return {'consigliati': scelta, 'misure': prove}
