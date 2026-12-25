-- La ś del protoslavo è una consonante, non una s con l'accento (24 dicembre 2026). Il parser toglieva l'acuto dal titolo
-- delle pagine dovunque, e *vьśь «all, the whole of» finiva nella voce di *vьsь «hamlet, village», con il russo весь «tutto»
-- (SEGNI_SU_VOCALE in import/wiktionary.py). Le voci già nel database con la s al posto di ś cambiano lemma qui, prima
-- dell'import, e restano la stessa riga con il loro indirizzo (slug_di() scrive ś e s allo stesso modo), le glosse e i
-- legami: altrimenti l'import creava una voce nuova accanto a quella vecchia. *vьsь resta il villaggio: la voce di *vьśь la
-- crea l'import, o è quella di *vьsь@all, se c'è.
-- Solo le voci intatte di Wiktionary, e solo se la voce con ś non c'è ancora. Con lo storico sospeso, come nell'import: non
-- è lavoro della redazione. Ripetibile: dopo il primo giro non trova più niente.
select set_config('app.import', 'on', true);

update lessema l
   set id_esterno = 'enwikt:sla-pro:*' || c.nuovo, lemma = c.nuovo
  from (values ('vьsь@all', 'vьśь'), ('vьsako', 'vьśako'), ('vьsakъ', 'vьśakъ'), ('vьsamo', 'vьśamo'), ('vьsegъda', 'vьśegъda'),
               ('vьsemogy', 'vьśemogy'), ('vьsěmo', 'vьśěmo'), ('vьsǫdu', 'vьśǫdu'), ('vьsьde', 'vьśьde'),
               ('sědъ', 'śědъ'), ('sěpati', 'śěpati'), ('sěrъ', 'śěrъ'), ('sěrь', 'śěrь')) c(chiave, nuovo)
 where l.id_esterno = 'enwikt:sla-pro:*' || c.chiave
   and l.provenienza = 'wiktionary' and l.stato_editoriale = 'importato'
   and not exists (select 1 from lessema x where x.lingua = 'sla-pro' and x.lemma = c.nuovo);
