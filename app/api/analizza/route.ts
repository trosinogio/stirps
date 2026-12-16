import type { NextRequest } from 'next/server';
import { analizzaTesto } from '@/lib/dati';
import { isLang } from '@/lib/i18n';
import { etichettatore } from '@/lib/modello-contesto';
import { contaForme, contaFormeNelContesto, formeDelTesto } from '@/lib/parole';

// L'analisi di un testo: riceve il testo, lo divide in forme e chiede al database le loro origini. Con il modello del
// contesto (lib/contesto.ts), se c'è, ogni parola porta la sua parte del discorso e il database sceglie l'omografo che le
// corrisponde (la articolo, non la nota). Le classi del dizionario per le parole che il modello non conosce
// (classi_forme()) non si chiedono: nella misura del 16 dicembre 2026 valevano 0,1 punti, non una query in più
export async function POST(req: NextRequest) {
  const corpo = (await req.json().catch(() => null)) as { testo?: unknown; lang?: unknown } | null;
  const testo = typeof corpo?.testo === 'string' ? corpo.testo : '';
  const lang = typeof corpo?.lang === 'string' && isLang(corpo.lang) ? corpo.lang : 'it';
  const et = etichettatore();
  if (et) {
    const { frasi } = formeDelTesto(testo);
    const { forme, pos, conteggi } = contaFormeNelContesto(frasi, et);
    if (!forme.length) return Response.json(null);
    return Response.json(await analizzaTesto(forme, conteggi, lang, pos));
  }
  const { forme, conteggi } = contaForme(testo);
  if (!forme.length) return Response.json(null);
  return Response.json(await analizzaTesto(forme, conteggi, lang));
}
