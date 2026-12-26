-- Le voci uscite dal pacchetto se ne vanno davvero (24 dicembre 2026). Una parola ricostruita che stava in due voci
-- (*h₂nḗr e *h₂nḗr@man) nel pacchetto è una voce sola, ma nel database la seconda restava, senza parole sotto, se aveva una
-- glossa italiana di Claude: 73 delle parole unite, e altre 16 voci, nella prova dell'import. La glossa e la definizione importate non trattengono più una
-- voce; una definizione o un'area della redazione sì. La stessa pulizia gira di nuovo dopo le etimologie dei dizionari
-- (scripts/inizializza-db.mjs), e cerca prima le voci uscite: da quattro minuti e mezzo a due secondi.
-- Funzioni rigenerate da db/05_import_wiktionary.sql. Ripetibile.
create or replace function voce_intatta(p_id bigint) returns boolean
language sql stable as $$
  select not exists (select 1 from relazione x where x.etimo_id = p_id or x.esito_id = p_id)
     and not exists (select 1 from ipotesi h where h.esito_id = p_id)
     and not exists (select 1 from attestazione a where a.lessema_id = p_id)
     and not exists (select 1 from accezione c where c.lessema_id = p_id)
     and not exists (select 1 from connessione c where c.da_id = p_id or c.a_id = p_id)
     and not exists (select 1 from rimando m where m.lessema_id = p_id)
     and not exists (select 1 from glossa g where g.lessema_id = p_id
                      and not (g.provenienza in ('wikizionario', 'wikidata', 'traduzione-automatica', 'claude')
                               and g.stato_editoriale = 'importato'))
     and not exists (select 1 from definizione d where d.lessema_id = p_id
                      and not (d.provenienza = 'claude' and d.stato_editoriale = 'importato'))
     and not exists (select 1 from area_radice a where a.lessema_id = p_id and a.provenienza <> 'claude')
$$;

create or replace function togli_voci_uscite() returns int
language plpgsql as $$
declare
  n int;
begin
  if (select count(*) from stg_lessema) < 1000 then
    raise exception 'tabelle di appoggio vuote o parziali: la pulizia richiede un import completo';
  end if;
  perform set_config('app.import', 'on', true);
  with uscite as materialized (
    select l.id from lessema l
     where l.provenienza = 'wiktionary' and l.stato_editoriale = 'importato' and l.id_esterno is not null
       and not exists (select 1 from stg_lessema s where s.chiave = l.id_esterno))
  delete from lessema l using uscite u where l.id = u.id and voce_intatta(u.id);
  get diagnostics n = row_count;
  return n;
end $$;
comment on function togli_voci_uscite() is 'Toglie le voci di Wiktionary che il pacchetto non ha più, se nessuno le ha toccate; dà quante sono.';

create or replace function pulisci_wiktionary() returns jsonb
language plpgsql as $$
declare
  r jsonb := '{}';
  n int;
  rec record;
begin
  if (select count(*) from stg_lessema) < 1000 then
    raise exception 'tabelle di appoggio vuote o parziali: la pulizia richiede un import completo';
  end if;
  perform set_config('app.import', 'on', true);

  -- 1. ipotesi importate che Wiktionary non dà più: senza fonti e senza archi toccati dalla redazione
  --    (cancellarle porta via a cascata i loro archi importati)
  delete from ipotesi h
   where h.provenienza = 'wiktionary' and h.stato_editoriale = 'importato' and h.id_esterno is not null
     and not exists (select 1 from stg_ipotesi s where s.chiave = h.id_esterno)
     and not exists (select 1 from rimando m where m.ipotesi_id = h.id)
     and not exists (select 1 from relazione x where x.ipotesi_id = h.id
                      and (x.provenienza <> 'wiktionary' or x.stato_editoriale <> 'importato'
                           or exists (select 1 from rimando m where m.relazione_id = x.id)));
  get diagnostics n = row_count;
  r := r || jsonb_build_object('ipotesi_tolte', n);

  -- 2. se l'ipotesi accolta era una di quelle, torna accolta quella che Wiktionary indica ora
  with da_promuovere as (
    select distinct on (h.esito_id) h.id
      from ipotesi h join stg_ipotesi s on s.chiave = h.id_esterno
     where s.stato = 'accolta' and h.stato = 'alternativa'
       and h.provenienza = 'wiktionary' and h.stato_editoriale = 'importato'
       and not exists (select 1 from ipotesi x where x.esito_id = h.esito_id and x.stato = 'accolta')
     order by h.esito_id, h.id)
  update ipotesi h set stato = 'accolta' from da_promuovere p where h.id = p.id;
  get diagnostics n = row_count;
  r := r || jsonb_build_object('ipotesi_tornate_accolte', n);

  -- 3. voci importate rimaste senza legami
  r := r || jsonb_build_object('lessemi_tolti', togli_voci_uscite());

  -- 4. le traslitterazioni rimaste in sospeso perché l'indirizzo era occupato da un doppione ora tolto
  with nuove as (
    select l.id, s.translit, slug_di(l.lingua, l.lemma, s.translit, l.omografo, l.ricostruito) as nuovo
      from lessema l join stg_lessema s on s.chiave = l.id_esterno
     where s.translit is not null and l.translit is distinct from s.translit
       and l.provenienza = 'wiktionary' and l.stato_editoriale = 'importato'),
  libere as (
    select distinct on (n.nuovo) n.id, n.translit from nuove n
     where not exists (select 1 from lessema y where y.id <> n.id and y.slug = n.nuovo)
     order by n.nuovo, n.id)
  update lessema l set translit = f.translit from libere f where l.id = f.id;
  get diagnostics n = row_count;
  r := r || jsonb_build_object('traslitterazioni_completate', n);

  -- 5. i numeri di omografo dati solo perché l'indirizzo era occupato da un doppione ora tolto: si tolgono,
  --    così gli indirizzi dipendono dai dati e non dalla storia del database
  n := 0;
  for rec in select l.id, s.omografo from lessema l join stg_lessema s on s.chiave = l.id_esterno
              where l.omografo > s.omografo and l.provenienza = 'wiktionary' and l.stato_editoriale = 'importato'
              order by l.id loop
    begin
      update lessema set omografo = rec.omografo where id = rec.id;
      n := n + 1;
    exception when unique_violation then
      null;                                  -- l'indirizzo è ancora occupato: il numero resta
    end;
  end loop;
  r := r || jsonb_build_object('omografi_rinumerati', n);
  return r;
end $$;
comment on function pulisci_wiktionary() is 'Dopo un import completo: toglie ipotesi e voci importate che Wiktionary non dà più, se nessuno le ha toccate.';
