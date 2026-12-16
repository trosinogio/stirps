import type { NextRequest } from 'next/server';
import { analizzaTesto, classiForme } from '@/lib/dati';
import { isLang } from '@/lib/i18n';
import { etichettatore } from '@/lib/modello-contesto';
import { contaForme, contaFormeNelContesto, formeDelTesto } from '@/lib/parole';

// L'analisi di un testo: riceve il testo, lo divide in forme e chiede al database le loro origini. Con il modello del
// contesto (lib/contesto.ts) ogni parola porta la sua parte del discorso, e il database sceglie l'omografo che le
// corrisponde (la articolo, non la nota); le classi delle parole che il modello non conosce le dà il dizionario
export async function POST(req: NextRequest) {
  const corpo = (await req.json().catch(() => null)) as { testo?: unknown; lang?: unknown } | null;
  const testo = typeof corpo?.testo === 'string' ? corpo.testo : '';
  const lang = typeof corpo?.lang === 'string' && isLang(corpo.lang) ? corpo.lang : 'it';
  const et = etichettatore();
  if (et) {
    const { frasi, forme: tutte } = formeDelTesto(testo);
    if (!tutte.length) return Response.json(null);
    const { forme, pos, conteggi } = contaFormeNelContesto(frasi, et, await classiForme(tutte));
    return Response.json(await analizzaTesto(forme, conteggi, lang, pos));
  }
  const { forme, conteggi } = contaForme(testo);
  if (!forme.length) return Response.json(null);
  return Response.json(await analizzaTesto(forme, conteggi, lang));
}
