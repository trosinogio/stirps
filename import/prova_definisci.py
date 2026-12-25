#!/usr/bin/env python3
"""Collaudo di definisci.py senza rete e senza spesa: il lotto «sensi» da un pacchetto di poche voci, e l'esecuzione di un
batch con un client finto al posto di quello di Anthropic (risposte giuste, vuote, cattive, non finite, errori).

    python3 prova_definisci.py
"""
import gzip, json, os, sys, tempfile, types
from types import SimpleNamespace as S

import definisci as d

# --- il client finto: tiene le richieste mandate e risponde con la funzione `rispondi`
mandate, rispondi, cade = [], None, False


class Batch:
    def create(self, requests):
        mandate.append(requests)
        return S(id=f'finto{len(mandate)}')

    def retrieve(self, _):
        return S(processing_status='ended')

    def results(self, _):
        if cade:
            raise ConnectionError('la connessione cade mentre si leggono i risultati')
        for r in mandate[-1]:
            tipo, stop, testo = rispondi(r)
            uso = S(input_tokens=1000, output_tokens=200, cache_creation_input_tokens=None, cache_read_input_tokens=None)
            yield S(custom_id=r['custom_id'], result=S(type=tipo, error=S(error=S(type='invalid_request_error', message='no')),
                    message=S(usage=uso, stop_reason=stop, content=[S(type='thinking', thinking=''), S(type='text', text=testo)])))


finto = types.ModuleType('anthropic')
cliente = S(messages=S(batches=Batch()))
cliente.with_options = lambda max_retries: cliente if max_retries == 0 else None      # un batch non si ritenta da sé
finto.Anthropic = lambda: cliente
moduli = {'anthropic': finto}
for nome, classe in (('anthropic.types', None), ('anthropic.types.message_create_params', 'MessageCreateParamsNonStreaming'),
                     ('anthropic.types.messages', None), ('anthropic.types.messages.batch_create_params', 'Request')):
    moduli[nome] = types.ModuleType(nome)
    if classe:
        setattr(moduli[nome], classe, dict)
sys.modules.update(moduli)

with tempfile.TemporaryDirectory() as cartella:
    dati = os.path.join(cartella, 'dati')
    os.makedirs(dati)

    def pacchetto(nome, righe):
        d.scrivi_gz(''.join('\t'.join(r) + '\n' for r in righe).encode('utf-8'), os.path.join(dati, nome + '.tsv.gz'))

    def voce(chiave, lingua, lemma, pos, glossa, ricostruito='f'):
        return [chiave, lingua, lemma, '1', ricostruito, r'\N', pos, glossa]

    # --- il lotto dal pacchetto
    pacchetto('lessemi', [
        voce('enwikt:en:boiler', 'en', 'boiler', 's.', 'A person who boils something.'),
        voce('enwikt:en:zyx', 'en', 'zyx', 's.', 'a rare thing'),
        voce('enwikt:en:house', 'en', 'house', 's.', 'A structure.'),
        voce('enwikt:en:bank', 'en', 'bank', 's.', 'An institution.'),
        voce('enwikt:en:bank:2', 'en', 'bank', 's.', 'An edge of river.'),
        voce('enwikt:en:run', 'en', 'run', 'v.', 'To move swiftly.'),
        voce('enwikt:en:sun', 'en', 'sun', 's.', 'The star.'),
        voce('enwikt:it:sette', 'it', 'sette', 'num.', 'seven'),
        voce('enwikt:ine-pro:*bʰer-', 'ine-pro', 'bʰer-', 'rad.', 'to carry', 't'),
        voce('enwikt:en:muto', 'en', 'muto', 's.', r'\N'),
        voce('enwikt:la:poculum', 'la', 'poculum', 's.', 'drinking cup'), voce('enwikt:la:poclum', 'la', 'poclum', 's.', 'alternative form of pōculum'),
        voce('enwikt:la:poclom', 'la', 'poclom', 's.', '(Old-Latin) Old Latin form of pōclum (genitive x)'),
        voce('enwikt:en:bnk', 'en', 'bnk', 's.', 'Alternative spelling of bank.'), voce('enwikt:en:tuk', 'en', 'tuk', 's.', 'synonym of qwerty'),
        voce('enwikt:en:felt', 'en', 'felt', 's.', 'a form of house'), voce('enwikt:en:runlet', 'en', 'runlet', 's.', 'diminutive form of run'),
        voce('enwikt:en:ping', 'en', 'ping', 's.', 'synonym of pong'), voce('enwikt:en:pong', 'en', 'pong', 's.', 'synonym of ping'),
        voce('enwikt:en:abode', 'en', 'abode', 's.', 'Synonym of house (“where one lives”).'),
        voce('enwikt:it:set', 'it', 'set', 'num.', 'apocopic form of sette'), voce('enwikt:qqq:a', 'qqq', 'a', 's.', 'water')])
    pacchetto('sensi', [
        ['enwikt:en:boiler', json.dumps({'s': [['A person who boils something.', ''], ['A \\"steam\\" boiler.'.replace('\\', ''), ''],
                                               ['An old woman.', 'derogatory,human-sciences,slang,uncountable']]}).replace('\\', '\\\\')],
        ['enwikt:en:run', json.dumps({'s': [['To move swiftly.', 'intransitive', 'verb'], ['Act of running.', '', 'noun']]})],
        ['enwikt:en:sun', json.dumps({'s': [['The star.', '']]})],
        ['enwikt:la:poculum', json.dumps({'s': [['drinking cup', ''], ['a drink', 'figuratively']]})]])
    pacchetto('glosse_it', [['en', 'house', 'noun', '1', 'casa'], ['en', 'bank', 'noun', '1', 'banca'],
                            ['en', 'zyx', 'noun', '1', 'definizione mancante; se vuoi, aggiungila tu'], ['it', 'sette', 'adj', '1', 'sei più uno']])
    pacchetto('definizioni', [['enwikt:en:run', 'To move swiftly.', 'correre', '', 'm'], ['enwikt:en:sun', 'The star.', 'sole', '', 'm'],
                              ['enwikt:en:zyx', 'un’altra glossa', 'vecchia', '', 'm']])
    pacchetto('glosse_tradotte', [['enwikt:en:boiler', 'A person who boils something.', 'Una persona che bolle qualcosa']])
    pacchetto('frequenze_en', [['en', 'boiler', '900', '10', 'x'], ['en', 'Bank', '80', '99', 'x']])
    pacchetto('lingue', [['en', 'English'], ['it', 'Italian'], ['ine-pro', 'Proto-Indo-European'], ['qqq', 'borrowed from Provese']])

    esiti = os.path.join(cartella, 'esiti')
    os.makedirs(esiti)

    def lotto(gruppo):
        f = os.path.join(cartella, gruppo + '.jsonl.gz')
        d.lotto_sensi(dati, gruppo, f, esiti)
        return {v['chiave']: v for v in map(json.loads, gzip.open(f, 'rt', encoding='utf-8'))}

    comuni, altre, rifare = lotto('comuni'), lotto('altre'), lotto('rifare')
    # bank ha due etimologie: la pagina unica del Wikizionario non dice quale, e le due voci restano da fare
    assert set(comuni) == {'enwikt:en:boiler', 'enwikt:en:bank', 'enwikt:en:bank:2'}, set(comuni)
    # house e sette hanno la glossa di una persona, zyx solo il segnaposto e una traduzione di un'altra glossa; muto non
    # ha una glossa inglese; sun ha già la glossa di Claude e un senso solo
    rimandi = {'enwikt:it:set', 'enwikt:qqq:a', 'enwikt:la:poculum', 'enwikt:la:poclum', 'enwikt:la:poclom', *(f'enwikt:en:{x}' for x in
                                                                              ('bnk', 'tuk', 'felt', 'runlet', 'ping', 'pong', 'abode'))}
    assert set(altre) == {'enwikt:en:zyx', 'enwikt:ine-pro:*bʰer-'} | rimandi, set(altre)
    # un rimando prende il significato della parola, anche in due passi; non con omografi (bank), né se la parola manca, è una
    # forma derivata, gira in tondo o il significato c'è già; per una parola italiana il rimando basta
    assert altre['enwikt:la:poclum']['sensi'] == [[1, 'alternative form of pōculum (“drinking cup; (figuratively) a drink”)']], altre['enwikt:la:poclum']
    assert altre['enwikt:la:poclom']['sensi'][0][1].endswith('(genitive x) (“drinking cup; (figuratively) a drink”)') and altre['enwikt:la:poclum']['originale'] == 'alternative form of pōculum'
    for x in ('en:bnk', 'en:tuk', 'en:felt', 'en:runlet', 'en:ping', 'en:pong', 'en:abode', 'it:set'):
        assert altre[f'enwikt:{x}']['sensi'] == [[1, altre[f'enwikt:{x}']['originale']]], altre[f'enwikt:{x}']
    assert altre['enwikt:qqq:a']['lingua'] == 'Provese'
    assert set(rifare) == {'enwikt:en:run'}, set(rifare)
    boiler = comuni['enwikt:en:boiler']
    assert boiler['lingua'] == 'inglese' and boiler['originale'] == 'A person who boils something.', boiler
    assert d.riga(boiler, 7) == ('[7] inglese · boiler · s.\n1. A person who boils something.\n2. A "steam" boiler.\n'
                                 '3. (derogatory, slang) An old woman.'), d.riga(boiler, 7)
    assert d.riga(rifare['enwikt:en:run'], 1).endswith('1. (verb, intransitive) To move swiftly.\n2. (noun) Act of running.')
    assert d.riga(altre['enwikt:ine-pro:*bʰer-'], 1).endswith('*bʰer-\n1. to carry'), 'senza la pagina vale la glossa della voce'
    # ciò che un lotto «sensi» del registro ha già visto non rientra in nessun gruppo, neanche se è rimasto vuoto; rientra se
    # la glossa inglese è cambiata, e un confronto (con lo sforzo nel nome) non conta
    d.scrivi_gz(b'enwikt:en:run\tTo move swiftly.\tcorrere\t\tm\t1\nenwikt:en:bank\tun\xe2\x80\x99altra\tbanca\t\tm\t1\n'
                b'enwikt:en:boiler\tA person who boils something.\t\t\tm\t0\n', os.path.join(esiti, 'sensi_uno.modello.tsv.gz'))
    d.scrivi_gz(b'enwikt:en:bank:2\tx\tx\t\tm\t1\n' + ''.join(f"{k}\t{v['originale']}\tx\t\tm\t1\n" for k, v in altre.items()).encode(),
                os.path.join(esiti, 'sensi_due.modello.low.tsv.gz'))
    assert set(lotto('comuni')) == {'enwikt:en:bank', 'enwikt:en:bank:2'} and not lotto('rifare') and set(lotto('altre')) == set(altre)
    # una glossa rimasta un rimando si rifà, se ora il significato c'è; quella che dice qualcosa no
    d.scrivi_gz(''.join(f"{k}\t{altre[k]['originale']}\t{g}\t\tm\t1\n" for k, g in (('enwikt:la:poclum', 'variante di poculum'),
                ('enwikt:la:poclom', 'coppa'), ('enwikt:en:bnk', 'grafia alternativa di bank'))).encode(), os.path.join(esiti, 'sensi_tre.modello.tsv.gz'))
    rifatte = lotto('rimandi')
    assert set(rifatte) == {'enwikt:la:poclum'} and rifatte['enwikt:la:poclum']['rifare'], rifatte
    # troppi sensi: escono prima quelli rari, e i numeri restano quelli della pagina
    molti = [[f's{n}', 'obsolete' if n in (2, 5) else ''] for n in range(1, 16)]
    assert [n for n, _ in d.sensi_da_mandare(molti)] == [1, 3, 4, 6, 7, 8, 9, 10, 11, 12, 13, 14]
    assert [n for n, _ in d.sensi_da_mandare(molti[:13])] == [1, 2, 3, 4, 6, 7, 8, 9, 10, 11, 12, 13]
    assert d.sensi_da_mandare([['parola ' * 40, '']])[0][1].endswith('parola…')
    # la glossa pubblicata che tra i sensi non c'è si aggiunge in fondo, anche oltre il massimo; una che c'è già no
    donnina = [['prostitute, loose woman', '']]
    assert d.sensi_da_mandare(donnina, 'diminutive of donna (“little woman”)')[1] == [2, 'diminutive of donna (“little woman”)']
    assert len(d.sensi_da_mandare(donnina, 'a prostitute')) == 1 and d.sensi_da_mandare(molti, 'altro')[-1] == [16, 'altro']
    assert d.sensi_da_mandare([['x', 'business']])[0][1] == '(business) x', 'una materia generica da sola resta'

    # --- l'esecuzione
    def scheda(chiave, lingua, lemma, cella, sensi=1):
        return {'tipo': 'sensi', 'chiave': chiave, 'lingua': lingua, 'lemma': lemma, 'ricostruito': False, 'pos': 's.', 'translit': '',
                'originale': 'g ' + chiave, 'sensi': [[n, f'senso {n}'] for n in range(1, sensi + 1)], 'cella': cella, 'attuale': 'segreto'}

    voci = [scheda(f'a{i}', 'inglese', f'w{i}', 'comuni · en', 3) for i in range(5)] + \
           [scheda('b0', 'italiano', 'Gatto', 'comuni · it'), scheda('b1', 'italiano', 'cane', 'comuni · it')] + \
           [scheda('c0', 'inglese', 'x', 'altre · en'), scheda('d0', 'russo', 'y', 'altre · ru'), scheda('e0', 'polacco', 'z', 'altre · pl')]
    f_lotto, f_uscita = os.path.join(cartella, 'l.jsonl.gz'), os.path.join(cartella, 'u.tsv.gz')
    d.scrivi_gz(''.join(json.dumps(v) + '\n' for v in voci).encode(), f_lotto)

    def risposta(*voci):
        return json.dumps({'voci': [{'n': n, 'senso': s, 'traduzione': t} for n, s, t in voci]})

    def rispondi(r):
        testo = r['params']['messages'][0]['content']
        if 'w0' in testo:                   # il quarto manca; un senso che non c'è; una glossa con punto, apostrofo diritto
            return 'succeeded', 'end_turn', risposta((1, 2, "l'acqua."), (2, 9, 'due\ud800'), (3, 0, ''), (5, 1, 'cinque'))
        if 'Gatto' in testo:                # per una parola italiana il lemma stesso non è una glossa
            return 'succeeded', 'end_turn', risposta((1, 1, 'gatto'), (2, 1, 'animale domestico'))
        if '· x' in testo:
            return 'succeeded', 'schema_enforcement_failed', '{"voci": [{"n": 1, "sen'
        if '· y' in testo:
            return 'errored', '', ''
        return 'succeeded', 'end_turn', risposta((1, 1, 'ultima'))

    d.esegui(f_lotto, 'claude-haiku-5-5', f_uscita, sforzo='low')
    assert len(mandate) == 1 and len(mandate[0]) == 5, 'una richiesta per cella'
    for r in mandate[0]:
        p = r['params']
        assert p['max_tokens'] == 8000 and p['system'] == d.SISTEMA_SENSI and p['output_config']['effort'] == 'low'
        assert p['output_config']['format']['schema'] == d.SCHEMA_SENSI
        assert 'segreto' not in json.dumps(p), 'la glossa attuale non si mostra al modello'
    esiti = {r[0]: r for r in d.righe_tsv(f_uscita)}
    assert set(esiti) == {'a0', 'a1', 'a2', 'a4', 'b0', 'b1', 'e0'}, set(esiti)
    assert esiti['a0'] == ['a0', 'g a0', 'l’acqua', '', 'claude-haiku-5-5', '2'], esiti['a0']
    assert esiti['a1'][2:] == ['due', '', 'claude-haiku-5-5', '0'] and esiti['a2'][2] == '' and esiti['b0'][2] == ''
    # il registro tiene cinque colonne: il senso scelto non diventa mai una definizione
    registro = os.path.join(cartella, 'registro.tsv.gz')
    d.scrivi(d.leggi_tsv(f_uscita), registro)
    assert all(len(r) == 5 and r[3] == '' for r in d.righe_tsv(registro))
    # nel registro una glossa nuova non cancella la definizione che c'era, né un esito vuoto la glossa; una riga nata da
    # un'altra glossa si sostituisce
    d.scrivi({'a0': ('g a0', 'vecchia', 'una definizione', 'opus'), 'a2': ('g a2', 'resta', '', 'm'), 'e0': ('', 'c', 'vale sempre', 'opus'),
              'b1': ('altra glossa', 'x', 'vecchia definizione', 'm'), 'q': ('g q', 'non toccata', '', 'm')}, registro)
    unito = d.unisci(registro, f_uscita)
    assert unito == d.leggi_tsv(registro) and len(unito) == 8, unito
    assert unito['a0'] == ('g a0', 'l’acqua', 'una definizione', 'opus') and unito['a2'] == ('g a2', 'resta', '', 'm')
    assert unito['e0'] == ('g e0', 'ultima', 'vale sempre', 'opus') and unito['q'] == ('g q', 'non toccata', '', 'm')
    assert unito['b1'] == ('g b1', 'animale domestico', '', 'claude-haiku-5-5')
    # il secondo giro manda solo ciò che manca, e i sensi scelti nel primo restano
    rispondi = lambda r: ('succeeded', 'end_turn', risposta((1, 1, 'recuperata')))
    d.esegui(f_lotto, 'claude-haiku-5-5', f_uscita, sforzo='high')
    assert [r['params']['max_tokens'] for r in mandate[1]] == [32000] * 3, len(mandate[1])
    esiti = {r[0]: r for r in d.righe_tsv(f_uscita)}
    assert len(esiti) == 10 and esiti['a0'][5] == '2' and esiti['a3'][2] == 'recuperata' and not os.path.exists(f_uscita + '.batch')
    d.esegui(f_lotto, 'claude-haiku-5-5', f_uscita)
    assert len(mandate) == 2, 'niente da fare, niente da pagare'

    # contro il registro: una voce con la glossa è fatta, una rimasta vuota si riprova, una da rifare si manda comunque;
    # poi conta l'esito del lotto, e al secondo giro non si paga più niente
    d.scrivi({'a0': ('g a0', 'c’è', '', 'm'), 'a1': ('g a1', '', '', 'm'), 'a2': ('g a2', 'c’è', '', 'm'), 'a3': ('altra', 'c’è', '', 'm')}, registro)
    d.scrivi_gz(''.join(json.dumps({**v, **({'rifare': True} if v['chiave'] == 'a2' else {})}) + '\n' for v in voci[:5]).encode(), f_lotto)
    rispondi = lambda r: ('succeeded', 'end_turn', risposta(*((n, 1, '') for n in range(1, 5))))
    f, mandati = os.path.join(cartella, 'contro_registro.tsv.gz'), len(mandate)
    d.esegui(f_lotto, 'claude-haiku-5-5', f, registro=registro)
    assert {r[0] for r in d.righe_tsv(f)} == {'a1', 'a2', 'a3', 'a4'}, d.righe_tsv(f)
    d.esegui(f_lotto, 'claude-haiku-5-5', f, registro=registro)
    assert len(mandate) == mandati + 1, 'una voce lasciata vuota da questo lotto non si rimanda'
    assert rifare['enwikt:en:run']['rifare'] and 'rifare' not in boiler

    # chi salta una voce sposta tutte le altre: un numero doppio o un elenco che finisce prima non valgono, un buco sì
    d.scrivi_gz(''.join(json.dumps(v) + '\n' for v in voci[:5]).encode(), f_lotto)
    for numeri, buone in (((1, 1, 2, 3, 4), 0), ((1, 2, 3, 4), 0), ((1, 2, 4, 5), 4), ((1, 2, 3, 4, 5), 5)):
        rispondi = lambda r: ('succeeded', 'end_turn', risposta(*((n, 1, f'glossa {n}') for n in numeri)))
        f = os.path.join(cartella, 'numeri_' + '_'.join(map(str, numeri)) + '.tsv.gz')
        d.esegui(f_lotto, 'claude-haiku-5-5', f)
        assert len(d.righe_tsv(f)) == buone, (numeri, d.righe_tsv(f))
    # l'esecuzione cade dopo aver pagato: la seguente riprende lo stesso batch, anche se il lotto intanto è stato rifatto
    # (a1 non c'è più, a2 ha un altro senso, la glossa di a3 finisce con uno spazio e resta com'è)
    voci[3]['originale'] = 'tagliata a 200 '
    d.scrivi_gz(''.join(json.dumps(v) + '\n' for v in voci[:5]).encode(), f_lotto)
    rispondi = lambda r: ('succeeded', 'end_turn', risposta(*((n, 1, f'glossa {n}') for n in range(1, 6))))
    f, mandati, cade = os.path.join(cartella, 'ripresa.tsv.gz'), len(mandate), True
    try:
        d.esegui(f_lotto, 'claude-haiku-5-5', f)
        raise AssertionError('doveva cadere')
    except ConnectionError:
        cade = False
    voci[2]['sensi'] = [[1, 'un altro senso']]
    d.scrivi_gz(''.join(json.dumps(v) + '\n' for v in voci[:5] if v['chiave'] != 'a1').encode(), f_lotto)
    d.esegui(f_lotto, 'claude-haiku-5-5', f)
    assert len(mandate) == mandati + 1 and {r[0]: r[2] for r in d.righe_tsv(f)} == {'a0': 'glossa 1', 'a3': 'glossa 4', 'a4': 'glossa 5'}
    assert d.leggi_tsv(f)['a3'][0] == 'tagliata a 200 '
    # gli avanzi di un lotto grande vanno in gruppi piccoli
    tante = [scheda(f'z{i:03d}', 'inglese', f'w{i}', '') for i in range(100)]
    d.scrivi_gz(''.join(json.dumps(v) + '\n' for v in tante).encode(), f_lotto)
    def rispondi(r):                        # un gruppo grande con w7 è rifiutato per intero, uno piccolo passa
        testo = r['params']['messages'][0]['content']
        quante = testo.count('] inglese')
        return ('succeeded', 'refusal', '') if ' w7 ' in testo and quante > 5 else \
            ('succeeded', 'end_turn', risposta(*((n, 1, 'x') for n in range(1, quante + 1))))

    f = os.path.join(cartella, 'avanzi.tsv.gz')
    d.esegui(f_lotto, 'claude-haiku-5-5', f)
    assert len(mandate[-1]) == 3 and len(d.righe_tsv(f)) == 60, (len(mandate[-1]), len(d.righe_tsv(f)))
    restano = {f'z{i:03d}' for i in range(3, 10)}
    d.scrivi({**d.leggi_tsv(f), **{v['chiave']: (v['originale'], 'x', '', 'm') for v in tante if v['chiave'] not in restano}}, f)
    d.esegui(f_lotto, 'claude-haiku-5-5', f)
    assert len(mandate[-1]) == 2 and len(d.righe_tsv(f)) == 100, (len(mandate[-1]), len(d.righe_tsv(f)))
# --- un gruppo con le glosse scalate di una riga si trova e si toglie, dall'esito e dal registro; gli altri restano
with tempfile.TemporaryDirectory() as cartella:
    nomi = 'casa cane gatto ponte monte fiume lampada tavola sedia porta finestra strada albero foglia radice'.split()
    lotto = [{'tipo': 'sensi', 'chiave': f'{l}{i:02d}', 'lingua': l, 'lemma': f'x{i}', 'translit': '', 'originale': n, 'sensi': [[1, n]]}
             for l in ('ceco', 'lituano') for i, n in enumerate(nomi)]
    f_lotto, f, reg = (os.path.join(cartella, x) for x in ('l.jsonl.gz', 'e.tsv.gz', 'r.tsv.gz'))
    d.scrivi_gz(''.join(json.dumps(v) + '\n' for v in lotto).encode(), f_lotto)
    d.scrivi_gz(b'', os.path.join(cartella, 'glosse_tradotte.tsv.gz'))
    date = {v['chiave']: v['originale'] if v['lingua'] == 'ceco' else nomi[i % 15 - 1] for i, v in enumerate(lotto)}
    d.scrivi({k: (dict((v['chiave'], v['originale']) for v in lotto)[k], g, '', 'm', '1') for k, g in date.items()}, f)
    d.scrivi({**{k: x[:4] for k, x in d.leggi_tsv(f).items()}, 'altra': ('a', 'b', 'c', 'm'), 'lituano03': ('ponte', 'viadotto', '', 'm')}, reg)
    via = d.scalate(cartella, f_lotto, f, reg)
    assert via == {v['chiave'] for v in lotto if v['lingua'] == 'lituano'}, via
    assert set(d.leggi_tsv(f)) == {v['chiave'] for v in lotto if v['lingua'] == 'ceco'} and all(r[5] == '1' for r in d.righe_tsv(f))
    assert set(d.leggi_tsv(reg)) == set(d.leggi_tsv(f)) | {'altra', 'lituano03'}      # una glossa di un altro lotto resta

# --- il campione della giuria: le lingue grandi una per una, tutte le altre insieme solo se pesano
import giuria
gruppo, pesi = giuria.per_lingua([{'lingua': 'russo'}] * 1000 + [{'lingua': 'ceco'}] * 400 + [{'lingua': 'osco'}] * 60)
assert pesi == {'russo': 1000, 'ceco': 400} and gruppo({'lingua': 'russo'}) == 'russo' and gruppo({'lingua': 'osco'}) == giuria.ALTRE
gruppo, pesi = giuria.per_lingua([{'lingua': f'l{i}'} for i in range(50) for _ in range(500 - i)])
assert len(pesi) == 41 and pesi[giuria.ALTRE] == sum(500 - i for i in range(40, 50)) and gruppo({'lingua': 'l45'}) == giuria.ALTRE, pesi
print('definisci.py: il lotto dei sensi e un batch finto, tutto come previsto')
