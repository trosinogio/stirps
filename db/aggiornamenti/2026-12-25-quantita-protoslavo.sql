-- La quantità delle vocali protoslave non sta nel titolo delle pagine (25 dicembre 2026): il parser la toglie (*pokāzati è
-- *pokazati), e legge come ě la ĕ di *netrĕbьnъ (SEGNI_SU_VOCALE e BREVE_PER_PIPA in import/wiktionary.py). Le voci con il
-- segno che non avevano un doppione cambiano lemma qui, prima dell'import, e restano la stessa riga con il loro indirizzo
-- (slug_di() toglie tutti i segni), le glosse e i legami: altrimenti l'import creava una voce nuova accanto a quella vecchia.
-- Lo stesso per le due che sono un omografo della voce senza il segno: *mǭka «flour» è *mǫka:2 (*mǫka è «torment»), *pāxati
-- «to plow» è *paxati:2 (*paxati è «to sweep»). Le altre 91 avevano il doppione: le toglie l'import, e pulisci_wiktionary()
-- dà alla voce che resta l'indirizzo senza numero, quando lo teneva quella con il segno (*vīno → sla-pro/vino).
-- Solo le voci intatte di Wiktionary, e solo se la voce nuova non c'è ancora. Con lo storico sospeso, come nell'import: non
-- è lavoro della redazione. Ripetibile: dopo il primo giro non trova più niente.
select set_config('app.import', 'on', true);

update lessema l
   set id_esterno = 'enwikt:sla-pro:*' || c.nuovo, lemma = c.nuovo
  from (values ('astrǭbъ', 'astrǫbъ'), ('ga̋lębь', 'galębь'), ('korbī', 'korbi'), ('namĕtъ', 'namětъ'), ('netrĕbьnъ', 'netrěbьnъ'),
               ('ni̋-kъda že', 'ni-kъda že'), ('plūťe', 'pluťe'), ('pokāzati', 'pokazati'), ('prilāgāti', 'prilagati'),
               ('pőlziti', 'polziti'), ('ranīna', 'ranina'), ('tīmnā', 'timna'), ('tъ ji̋stъjь', 'tъ jistъjь'), ('vīňaga', 'viňaga'),
               ('vъnǭtro', 'vъnǫtro'), ('ājьčьnica', 'ajьčьnica'), ('őlkota', 'olkota'), ('žārā', 'žara')) c(chiave, nuovo)
 where l.id_esterno = 'enwikt:sla-pro:*' || c.chiave
   and l.provenienza = 'wiktionary' and l.stato_editoriale = 'importato'
   and not exists (select 1 from lessema x where x.lingua = 'sla-pro' and x.lemma = c.nuovo);

-- *pāxati@plow, dove c'è (nel pacchetto di prima era una voce a sé), ha già l'omografo 2; altrimenti è *pāxati
update lessema l
   set id_esterno = 'enwikt:sla-pro:*' || c.nuovo || ':2', lemma = c.nuovo
  from (select distinct on (v.nuovo) v.chiave, v.nuovo
          from (values (1, 'mǭka', 'mǫka'), (1, 'pāxati@plow', 'paxati'), (2, 'pāxati', 'paxati')) v(ordine, chiave, nuovo)
          join lessema x on x.id_esterno = 'enwikt:sla-pro:*' || v.chiave
         where x.provenienza = 'wiktionary' and x.stato_editoriale = 'importato'
         order by v.nuovo, v.ordine) c
 where l.id_esterno = 'enwikt:sla-pro:*' || c.chiave
   and not exists (select 1 from lessema x where x.id_esterno = 'enwikt:sla-pro:*' || c.nuovo || ':2');
