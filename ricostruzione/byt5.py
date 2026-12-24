"""Il metodo pubblicato per l'indoeuropeo, rifatto sul banco «pie»: ByT5 (Xue et al. 2022), un Transformer già allenato sui byte
di testi del web, rifinito sulle serie di parole affini, come in Kalinowski e Malykh (Dialogue 2026). Dichiarano il 21,6% di
forme esatte (il 13,6% senza la conversione fonetica delle figlie) su 361 serie di un banco loro, che non abbiamo trovato
pubblicato: per confrontarci lo alleniamo sulle nostre pieghe. Dell'articolo abbiamo letto solo il riassunto e gli estratti:
modello, compito e misure sono i loro, gli iperparametri sono nostri (conf/byt5_base.json).

L'ingresso è una riga di testo: «lingua: forma» per ogni figlia, separate da « | », nello stesso ordine dei nostri modelli;
l'uscita la protoforma semplificata. In addestramento le stesse parole indoeuropee dei nostri modelli (con le forme
intermedie dove non ce n'è di attestate), senza le serie d'aiuto e senza estrazioni a sorte. Il modello si sceglie sullo
sviluppo con la distanza di edit media, come gli altri; decodifica a fascio di 5.

Attenzione a leggere il suo numero: i testi su cui ByT5 è già allenato (mC4) comprendono il web, e possono comprendere le
pagine di Wiktionary da cui vengono le risposte. I nostri modelli partono da zero e non le hanno mai viste.

I risultati hanno la forma degli altri allenamenti (risultati.json, previsioni_*.tsv), così pieghe.py li mette in tabella.
Serve transformers (sul pod: scripts/runpod.sh lo installa solo per il blocco che lo usa).

    python -m ricostruzione byt5 --divisione piega0 --semi 0
"""
import json
import math
import os
import random
import time

import torch

from . import dati, indoeuropeo, misure
from .neurale import versione_codice
from .segmenti import segmenta


def testo(serie, lingue, figlie=None):
    figlie = figlie or serie.figlie or serie.intermedie
    return ' | '.join(f'{l}: {"".join(figlie[l])}' for l in lingue if l in figlie)


def crea(conf):
    """(tokenizzatore, modello): i pesi pubblicati, o un modello minuscolo a caso per le prove («prova» nella conf)."""
    from transformers import ByT5Tokenizer, T5Config, T5ForConditionalGeneration
    if conf.get('prova'):
        tok = ByT5Tokenizer()
        c = T5Config(vocab_size=len(tok), d_model=64, d_kv=16, d_ff=128, num_layers=2, num_decoder_layers=1, num_heads=4,
                     feed_forward_proj='gated-gelu', decoder_start_token_id=0, tie_word_embeddings=False)
        return tok, T5ForConditionalGeneration(c)
    return ByT5Tokenizer.from_pretrained(conf['pesi']), T5ForConditionalGeneration.from_pretrained(conf['pesi'])


@torch.no_grad()
def scrivi(modello, tok, righe, dispositivo, precisione, fascio, lung_max, dim_lotto=64):
    """Le protoforme (in segmenti) per ogni riga d'ingresso; le righe vicine per lunghezza vanno insieme."""
    modello.eval()
    ordine = sorted(range(len(righe)), key=lambda i: len(righe[i]))
    out = [None] * len(righe)
    for i in range(0, len(ordine), dim_lotto):
        qui = ordine[i:i + dim_lotto]
        x = tok([righe[j] for j in qui], return_tensors='pt', padding=True).to(dispositivo)
        with torch.autocast(torch.device(dispositivo).type, dtype=precisione, enabled=precisione is not None):
            y = modello.generate(**x, num_beams=fascio, max_new_tokens=lung_max, do_sample=False)
        for j, t in zip(qui, tok.batch_decode(y, skip_special_tokens=True)):
            out[j] = segmenta(t)
    return out


def allena(conf, divisione, seme, cartella_dati, uscita, dispositivo='cpu', registro=print):
    random.seed(seme)
    torch.manual_seed(seme)
    lingue, serie = dati.leggi(cartella_dati, 'pie', divisione)
    parti = {p: v for p in ('dev', 'test', 'altre') if (v := [s for s in serie if s.parte == p])}
    addestra = [(testo(s, lingue), ''.join(s.proto)) for s in serie if s.parte == 'train' and s.bersaglio is None
                and (s.figlie or s.intermedie)]
    tok, modello = crea(conf)
    modello = modello.to(dispositivo)
    a = conf['allenamento']
    precisione = torch.bfloat16 if dispositivo != 'cpu' else None
    lung_max = max(len(tok(y).input_ids) for _, y in addestra) + 8
    ott = torch.optim.AdamW(modello.parameters(), lr=a['lr'], weight_decay=a.get('weight_decay', 0.0))
    per_epoca = math.ceil(len(addestra) / a['lotto'])
    totale, caldo = per_epoca * a['epoche'], max(1, per_epoca * a.get('riscaldamento', 1))
    passo = torch.optim.lr_scheduler.LambdaLR(ott, lambda k: min((k + 1) / caldo, max(0.0, (totale - k) / max(1, totale - caldo))))
    caso, inizio, migliore, stato, ferme = random.Random(seme), time.time(), None, None, 0
    for epoca in range(1, a['epoche'] + 1):
        modello.train()
        indici = list(range(len(addestra)))
        caso.shuffle(indici)
        lotti = []
        for i in range(0, len(indici), a['lotto'] * 20):    # lotti di lunghezze vicine, come in neurale.per_lunghezza
            vicini = sorted(indici[i:i + a['lotto'] * 20], key=lambda j: len(addestra[j][0]))
            lotti += [vicini[k:k + a['lotto']] for k in range(0, len(vicini), a['lotto'])]
        caso.shuffle(lotti)
        somma = 0.0
        for g in lotti:
            x = tok([addestra[j][0] for j in g], return_tensors='pt', padding=True).to(dispositivo)
            y = tok([addestra[j][1] for j in g], return_tensors='pt', padding=True).input_ids.to(dispositivo)
            with torch.autocast(torch.device(dispositivo).type, dtype=precisione, enabled=precisione is not None):
                perdita = modello(**x, labels=y.masked_fill(y.eq(tok.pad_token_id), -100)).loss
            ott.zero_grad()
            perdita.backward()
            torch.nn.utils.clip_grad_norm_(modello.parameters(), 1.0)
            ott.step()
            passo.step()
            somma += perdita.item()
        prev = scrivi(modello, tok, [testo(s, lingue) for s in parti['dev']], dispositivo, precisione, 1, lung_max)
        m = misure.misura([(s.proto, p) for s, p in zip(parti['dev'], prev)])
        chiave = (m['TED'], somma)
        if migliore is None or chiave < migliore[0]:
            migliore, ferme = (chiave, epoca), 0
            stato = {k: v.detach().cpu().clone() for k, v in modello.state_dict().items()}
        else:
            ferme += 1
        registro(f'  epoca {epoca}: perdita {somma / per_epoca:.3f}, sviluppo ACC {m["ACC"]:.3f} TED {m["TED"]:.3f} '
                 f'(migliore all’epoca {migliore[1]}), {time.time() - inizio:.0f} s')
        if ferme >= a.get('pazienza', 10 ** 9):
            break
    modello.load_state_dict(stato)
    os.makedirs(uscita, exist_ok=True)
    r = {'banco': 'pie', 'divisione': divisione, 'seme': seme, 'conf': conf, 'epoca_migliore': migliore[1],
         'secondi': round(time.time() - inizio, 1), 'dispositivo': str(dispositivo), 'codice': versione_codice(),
         'parametri': sum(p.numel() for p in modello.parameters()), 'misure': {}}
    ingressi = {p: [testo(s, lingue) for s in v] for p, v in parti.items()}
    if 'test' in parti:
        parti['test_intermedie'] = parti['test']
        ingressi['test_intermedie'] = [testo(s, lingue, {**s.figlie, **s.intermedie}) for s in parti['test']]
    for p, v in parti.items():
        prev = scrivi(modello, tok, ingressi[p], dispositivo, precisione, a.get('fascio', 5), lung_max)
        r['misure'][p] = misure.misura([(s.proto, x) for s, x in zip(v, prev)])
        with open(os.path.join(uscita, f'previsioni_{p}.tsv'), 'w', encoding='utf-8') as f:
            f.writelines(f'{s.chiave}\t{" ".join(x)}\n' for s, x in zip(v, prev))
    with open(os.path.join(uscita, 'risultati.json'), 'w', encoding='utf-8') as f:
        json.dump(r, f, ensure_ascii=False, indent=1, sort_keys=True)
    return r


def tutte(conf, divisioni, semi, cartella_dati, risultati, dispositivo, registro=print):
    """Uno dopo l'altro (il modello occupa quasi tutta la scheda), saltando quelli già fatti."""
    fatti = 0
    for seme in semi:
        for d in divisioni:
            uscita = os.path.join(risultati, 'pie', d, conf['nome'], f'seme{seme}')
            if os.path.exists(os.path.join(uscita, 'risultati.json')):
                continue
            r = allena(conf, d, seme, cartella_dati, uscita, dispositivo, registro)
            fatti += 1
            registro(f'pie/{d} {conf["nome"]} seme {seme}: ACC {100 * r["misure"]["test"]["ACC"]:.2f}% TED '
                     f'{r["misure"]["test"]["TED"]:.3f} in {r["secondi"] / 60:.1f} min')
            if dispositivo != 'cpu':
                torch.cuda.empty_cache()
    return fatti


DIVISIONI = [f'piega{k}' for k in range(indoeuropeo.PIEGHE)]
