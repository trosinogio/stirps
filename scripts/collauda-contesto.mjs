// L'etichettatore di lib/contesto.ts dà le stesse etichette di import/apprendi_contesto.py sulle frasi di prova scritte
// con il modello (lib/modelli/contesto-it.prova.json.gz). Senza modello non c'è niente da provare.
//   node scripts/collauda-contesto.mjs [modello.json.gz]
import { existsSync, readFileSync } from 'node:fs';
import { gunzipSync } from 'node:zlib';
import { Etichettatore } from '../lib/contesto.ts';

const leggi = (p) => JSON.parse((p.endsWith('.gz') ? gunzipSync(readFileSync(p)) : readFileSync(p)).toString('utf8'));
const percorso = process.argv[2] ?? new URL('../lib/modelli/contesto-it.json.gz', import.meta.url).pathname;
if (!existsSync(percorso)) {
  console.log('contesto: nessun modello, niente da provare');
  process.exit(0);
}
const et = new Etichettatore(leggi(percorso));
const casi = leggi(percorso.replace('.json', '.prova.json'));
let diverse = 0;
for (const c of casi) {
  const classi = new Map(Object.entries(c.classi));
  for (const [att, ott] of [[c.etichette, et.etichetta(c.forme)], [c.con_classi, et.etichetta(c.forme, classi)]]) {
    if (JSON.stringify(att) !== JSON.stringify(ott)) {
      if (++diverse <= 3) console.error('diverse:', c.forme.join(' '), '\n  python:', att.join(' '), '\n  ts:    ', ott.join(' '));
    }
  }
}
console.log(`contesto: ${casi.length} frasi, ${diverse} con etichette diverse tra Python e TypeScript`);
process.exit(diverse ? 1 : 0);
