-- =====================================================================
--  Dizionario etimologico — collaudo dell'import da Wiktionary
--  Si esegue dopo aver caricato import/esempio/ con import/collauda.sh.
-- =====================================================================
\set ON_ERROR_STOP on
\o /dev/null
set client_min_messages = notice;

create function pg_temp.verifica(p_ok boolean, p_cosa text) returns void language plpgsql as $$
begin
  if p_ok is true then raise notice 'OK      %', p_cosa;
  else raise exception 'FALLITO %', p_cosa; end if;
end $$;

create function pg_temp.antenati_slug(p text) returns text[] language sql as $$
  select array_agg(l.slug order by a.profondita, l.slug) from antenati(lx(p), '{accolta,alternativa}', true) a join lessema l on l.id = a.lessema_id
$$;

\echo '— catene'
select pg_temp.verifica(pg_temp.antenati_slug('it/carne') @> array['la/caro', 'itc-pro/karo'],
  'carne < caro < *karō: la catena si legge dal testo');
select pg_temp.verifica((select forma_citata from relazione where esito_id = lx('it/carne') and etimo_id = lx('la/caro')) = 'carnem',
  'la forma citata conserva la grafia di Wiktionary (carnem)');
select pg_temp.verifica(pg_temp.antenati_slug('it/carne') @> array[(select slug from lessema where id_esterno = 'enwikt:ine-pro:*(s)ker-@cut')],
  'la catena arriva alla radice dichiarata, *(s)ker- «tagliare», non al nodo generico delle omografe');
select pg_temp.verifica((select tipo from relazione where esito_id = lx('itc-pro/karo')
                                and etimo_id = (select id from lessema where id_esterno = 'enwikt:ine-pro:*(s)ker-@cut')) in ('derivazione', 'generico'),
  'dalla radice si arriva per formazione o per legame indeterminato, mai per eredità: niente falsi allotropi');
select pg_temp.verifica(pg_temp.antenati_slug('it/abate') @> array['la/abbas', 'arc/abba']
                        and pg_temp.antenati_slug('it/abate') && array['grc/abba', 'grc/abbas'],
  'abate < latino tardo abbās < greco ἀββα, ἀββᾶς < aramaico: il latino tardo confluisce nel latino');

\echo '— alternative e incertezza'
select pg_temp.verifica(
  (select h.stato = 'accolta' and h.confidenza = 2 from ipotesi h where h.esito_id = lx('it/terrazzo') and h.etichetta = 'Wiktionary'),
  'terrazzo: «From terra, or from *terraceus» è l’unica ipotesi: accolta, ma solo possibile (certezza 2)');
select pg_temp.verifica(
  (select h.stato = 'accolta' and h.confidenza = 3 from ipotesi h where h.esito_id = lx('it/chiaroscuro') and h.etichetta = 'Wiktionary'),
  'chiaroscuro: «oscuro (“dark, obscure”)» non è un dubbio, le glosse tra virgolette non contano');
select pg_temp.verifica(
  exists (select 1 from ipotesi h join lessema l on l.id = h.esito_id
           where l.lingua = 'it' and l.lemma = 'curva' and h.stato = 'accolta' and h.origine = 'ignota'),
  'curva: «Unknown» è un’ipotesi accolta di origine ignota, non un vuoto');
select pg_temp.verifica(
  (select array_agg(e.lemma order by r.ordine) from relazione r join lessema e on e.id = r.etimo_id
    join ipotesi h on h.id = r.ipotesi_id and h.stato = 'accolta' where r.esito_id = lx('it/fotografia')) = array['foto-', '-grafia']
  and exists (select 1 from relazione r join lessema e on e.id = r.etimo_id join lessema x on x.id = r.esito_id
               where x.lingua = 'it' and x.lemma = 'foto-' and e.lingua = 'grc'),
  'fotografia = foto- + -grafia: una formazione di soli elementi si lega agli elementi, e foto- risale al greco');
select pg_temp.verifica(
  (select tipo from relazione where esito_id = lx('la-vul/terraceus') and etimo_id = lx('la/terra')) = 'generico',
  '*terraceus < terra: tra due parole diverse del latino non c’è eredità');
select pg_temp.verifica(
  exists (select 1 from ipotesi h where h.esito_id = lx('it/cicisbeo') and h.origine = 'onomatopea')
  and not exists (select 1 from relazione r where r.esito_id = lx('it/cicisbeo')),
  'cicisbeo: onomatopea, nessun etimo');

\echo '— formazioni'
select pg_temp.verifica(
  (select tipo = 'derivazione' and affisso = '-avo' from relazione where esito_id = lx('it/centavo') and etimo_id = lx('it/cento')),
  'centavo < cento + -avo: derivazione, l’affisso resta testo dell’arco');
select pg_temp.verifica(
  (select tipo = 'derivazione' and affisso = 'retro-' from relazione where esito_id = lx('it/retrovirus') and etimo_id = lx('it/virus')),
  'retrovirus < retro- + virus');
select pg_temp.verifica(
  (select tipo from relazione where esito_id = lx('it/torta-2') and etimo_id = lx('it/torto')) = 'retroformazione',
  'torta² < torto: retroformazione, e il secondo etimo di torta è un omografo');

\echo '— la redazione prevale'
select pg_temp.verifica(
  (select stato from ipotesi where esito_id = lx('it/fegato') and etichetta = 'principale') = 'accolta'
  and (select stato from ipotesi where esito_id = lx('it/fegato') and etichetta = 'Wiktionary') = 'alternativa',
  'fegato: l’ipotesi di redazione resta accolta, quella di Wiktionary entra come alternativa');
select pg_temp.verifica((select provenienza from lessema where slug = 'it/fegato') = 'redazione',
  'il lessema di redazione non cambia provenienza');
select pg_temp.verifica(
  (select count(*) from lessema where lemma = 'cifra' and lingua in ('la', 'la-med')) = 1,
  'la cifra di Wiktionary (latino) si riconosce nel lat. mediev. cifra del seme: nessun doppione');
select pg_temp.verifica(
  (select nota_lingua from ipotesi where esito_id = lx('it/carne') and etichetta = 'Wiktionary') = 'en',
  'le note di Wiktionary dichiarano la loro lingua');

\echo '— calcoli sui dati importati'
select pg_temp.verifica(
  exists (select 1 from mv_allotropi where (a_id, b_id) in ((lx('it/posare'), lx('it/pausare')), (lx('it/pausare'), lx('it/posare')))),
  'posare e pausare: allotropi dallo stesso pauso (latino tardo e latino sono la stessa voce)');
select pg_temp.verifica((select count(*) from v_validazione_wiktionary) = 5, 'la vista di validazione risponde');

\echo '— chiusura delle catene (latino e francese antico)'
select pg_temp.verifica(
  exists (select 1 from ipotesi h join relazione r on r.ipotesi_id = h.id
           where h.esito_id = lx('la/caro') and h.id_esterno = 'enwikt:la:caro#wikt' and r.etimo_id = lx('itc-pro/karo') and r.tipo = 'eredita'),
  'caro ha la sua etimologia dalla voce latina: eredità da *karō');
select pg_temp.verifica(
  not exists (select 1 from antenati(lx('it/carne'), '{accolta}', true) a join lessema l on l.id = a.lessema_id
               where l.lingua = 'ine-pro' and 'generico' = any(a.tipi))
  and exists (select 1 from antenati(lx('it/carne'), '{accolta}', true) a join lessema l on l.id = a.lessema_id where l.lingua = 'ine-pro'),
  'carne arriva alla radice indoeuropea senza legami indeterminati');
select pg_temp.verifica(
  exists (select 1 from mv_allotropi where (a_id, b_id) in ((lx('it/burro'), lx('it/butirro')), (lx('it/butirro'), lx('it/burro')))),
  'burro e butirro sono allotropi: la voce del francese antico bure dichiara l’eredità da butyrum');
select pg_temp.verifica(
  (select string_agg(e.slug, ',') from relazione r join lessema e on e.id = r.etimo_id where r.esito_id = lx('it/fondare') and r.provenienza = 'wiktionary') = 'la/fundo-2'
  and (select string_agg(e.slug, ',') from relazione r join lessema e on e.id = r.etimo_id where r.esito_id = lx('it/fondere') and r.provenienza = 'wiktionary') = 'la/fundo',
  'omografi latini: fondare da fundō² (fundāre), fondere da fundō¹ (fundere), distinti dall’infinito citato');
select pg_temp.verifica(
  (select tipo from relazione where esito_id = lx('la/apertus') and etimo_id = lx('la/aperio')) = 'derivazione'
  and not exists (select 1 from mv_allotropi where (a_id, b_id) in ((lx('it/aperto'), lx('it/aprire')), (lx('it/aprire'), lx('it/aperto')))),
  'il participio resta una parola: aperto < apertus < aperiō per derivazione, e aperto non è allotropo di aprire');
select pg_temp.verifica(
  (select tipo from relazione where esito_id = lx('la/illorum') and etimo_id = lx('la/ille')) = 'generico'
  and not exists (select 1 from mv_allotropi where (a_id, b_id) in ((lx('it/egli'), lx('it/loro')), (lx('it/loro'), lx('it/egli')))),
  'loro < illōrum, forma di ille: legame indeterminato, e loro non è allotropo di egli');

\echo '— chiusura sul greco antico'
select pg_temp.verifica(pg_temp.antenati_slug('it/burro') @> array['grc/bouturon', 'grc/bous', 'grc/turos'],
  'burro < butyrum < βούτυρον, composto di βοῦς «vacca» e τυρός «formaggio»: la chiusura legge le voci greche');
select pg_temp.verifica(pg_temp.antenati_slug('it/burro') @> array['ine-pro/tuh2ros', 'ine-pro/gwows'],
  'con più passaggi la catena prosegue dentro il greco fino al protoindoeuropeo: *gʷṓws «vacca», *tuh₂-ró-s «formaggio»');
select pg_temp.verifica(not exists (select 1 from relazione x join ipotesi h on h.id = x.ipotesi_id
                                     where x.esito_id = lx('grk-pro/gwous') and h.stato = 'accolta' and x.etimo_id <> lx('ine-pro/gwows')),
  'un inciso tra parentesi («compare Mycenaean qo-o») non interrompe la catena: *gʷous < *gʷṓws');
select pg_temp.verifica((select count(*) from lessema where lingua = 'grc' and slug ~ '[^ -~]') = 0,
  'le parole greche citate senza traslitterazione hanno comunque un indirizzo in caratteri latini');
select pg_temp.verifica((select count(*) from lessema where lingua = 'arc' and slug like 'arc/abba%') = 1,
  'una sola voce aramaica per אבא: i segni vocalici non creano doppioni');

\echo '— latino e greco interi (--intere la,grc)'
select pg_temp.verifica(lx('la/carus') is not null
                        and not exists (select 1 from relazione x where x.etimo_id = lx('la/carus') and x.provenienza = 'wiktionary'),
  'una voce latina che nessuna catena italiana raggiunge entra lo stesso: cārus');
select pg_temp.verifica(pg_temp.antenati_slug('la/carus') @> array['itc-pro/karos', 'ine-pro/keh2ros'],
  'e porta con sé la sua catena: cārus < *kāros < *kéh₂ros');
select pg_temp.verifica(pg_temp.antenati_slug('la/fundus') @> array['itc-pro/fundos', 'ine-pro/bhudhmnos'],
  'fundus < *fundos < *bʰudʰ-(m)n-o-s: anche le voci intere chiudono le catene fino al protoindoeuropeo');
select pg_temp.verifica((select count(*) from lessema where lingua = 'la' and slug like 'la/fundo%') >= 2,
  'gli omografi latini entrano ciascuno con la sua etimologia (fundō, fundere e fundō, fundāre)');
select pg_temp.verifica(pg_temp.antenati_slug('la/levir') @> array['ine-pro/dayh2wer']
                        and pg_temp.antenati_slug('grc/daer') @> array['ine-pro/dayh2wer'],
  'lēvir e δαήρ, «cognato», entrano interi e si ritrovano nella stessa radice *dayh₂wḗr');
select pg_temp.verifica(not exists (select 1 from lessema where slug in ('la/baba', 'la-vul/baba')),
  'una forma ricostruita che nessuna catena cita resta fuori, anche con il latino intero (*baba)');
select pg_temp.verifica((select glossa from lessema where slug = 'la/caros') = 'heavy sleep, stupor, torpor'
                        and not exists (select 1 from ipotesi where esito_id = lx('la/caros')),
  'un lemma latino senza etimologia entra lo stesso, con la sua glossa e senza catena: la lingua è completa (cāros)');
select pg_temp.verifica(not exists (select 1 from lessema where lemma in ('A', '☉', 'Ϝ')) and lx('la/carus') is not null,
  'non sono parole e restano fuori: lettere isolate (A, Ϝ) e simboli (☉)');
select pg_temp.verifica(
  (select chiave_indice is null from lessema where lingua = 'grc' and lemma = 'ϝοῖκος')
  and exists (select 1 from lessema l join lingua g on g.codice = l.lingua
               where l.lemma = '𐠀𐠙' and l.lingua = 'grc-arp' and g.varieta_di = 'grc' and l.chiave_indice is not null),
  'ϝοῖκος resta una voce del greco, fuori dall''indice a 24 lettere; il sillabario cipriota è greco arcadocipriota, con il suo indice');

\echo '— glosse italiane dal Wikizionario e prime attestazioni'
select pg_temp.verifica(
  (select testo from glossa where lessema_id = lx('it/carne') and lingua = 'it' and provenienza = 'wikizionario') like 'l''insieme dei tessuti muscolari%',
  'carne ha una glossa italiana dal Wikizionario');
select pg_temp.verifica(
  (nodo_json(lx('it/carne'), 'it', true)->>'glossa_lingua') = 'it' and (nodo_json(lx('it/carne'), 'en', true)->>'glossa_lingua') = 'en',
  'l’interfaccia italiana mostra la glossa italiana, quella inglese resta inglese');
select pg_temp.verifica(
  (select testo from glossa where lessema_id = lx('la/caro') and lingua = 'it') = 'carne',
  'anche gli etimi hanno la glossa italiana: lat. caro «carne»');
select pg_temp.verifica(
  not exists (select 1 from glossa where lessema_id in (lx('it/torta'), lx('it/torta-2')) and provenienza = 'wikizionario'),
  'due omografi con la stessa parte del discorso (torta, torta²): nessuna glossa indovinata');
select pg_temp.verifica(
  not exists (select 1 from glossa where lessema_id = lx('it/fegato') and provenienza = 'wikizionario'),
  'fegato ha già la glossa italiana di redazione: il Wikizionario non la duplica');
select pg_temp.verifica(
  exists (select 1 from jsonb_array_elements(scheda('it/carne', true, 'it')->'strati') x where x->>'codice' = 'wikizionario'),
  'la voce cita il Wikizionario tra le fonti quando ne mostra le glosse');
create temp table glosse_prima as select count(*) as n from glossa where provenienza = 'wikizionario';
select importa_glosse_wikizionario();
select pg_temp.verifica((select count(*) from glossa where provenienza = 'wikizionario') = (select n from glosse_prima),
  'reimport delle glosse idempotente');
do $$
declare v_v bigint; v_s bigint; v_u bigint;
begin
  -- due omografi inglesi di parte del discorso diversa (brew: verbo e sostantivo) e una parola senza omografi
  insert into lessema (lingua, lemma, omografo, pos, glossa, glossa_lingua, provenienza, stato_editoriale, id_esterno)
    values ('en', 'provabrew', 1, 'v.', 'to make beer', 'en', 'wiktionary', 'importato', 'enwikt:en:provabrew') returning id into v_v;
  insert into lessema (lingua, lemma, omografo, pos, glossa, glossa_lingua, provenienza, stato_editoriale, id_esterno)
    values ('en', 'provabrew', 2, 's.', 'an overhanging hill', 'en', 'wiktionary', 'importato', 'enwikt:en:provabrew:2') returning id into v_s;
  insert into lessema (lingua, lemma, omografo, pos, glossa, glossa_lingua, provenienza, stato_editoriale, id_esterno)
    values ('en', 'provavuota', 1, 's.', 'something', 'en', 'wiktionary', 'importato', 'enwikt:en:provavuota') returning id into v_u;
  insert into stg_wikizionario values ('en', 'provabrew', 'noun', 1, 'fermentazione, infusione'),
    ('en', 'provavuota', 'noun', 1, 'definizione mancante; se vuoi, aggiungila tu');
  -- una glossa del Wikizionario già scritta che non vale più
  insert into glossa (lessema_id, lingua, testo, provenienza, stato_editoriale) values (v_s, 'it', 'fermentazione, infusione', 'wikizionario', 'importato');
  perform importa_glosse_wikizionario();
  perform pg_temp.verifica(
    not exists (select 1 from glossa where lessema_id in (v_v, v_s, v_u) and provenienza = 'wikizionario'),
    'niente glossa del Wikizionario a una parola con omografi (brew², «ciglio di un colle», non è «infusione»), né il segnaposto «definizione mancante»; una glossa vecchia che non vale più se ne va');
  raise exception using errcode = 'P0098', message = 'annulla';
exception when sqlstate 'P0098' then null;
end $$;
do $$
declare v_n bigint;
begin
  -- un numerale: il Wikizionario lo scrive come aggettivo (e come sostantivo, la cifra)
  insert into lessema (lingua, lemma, omografo, pos, glossa, glossa_lingua, provenienza, stato_editoriale, id_esterno)
    values ('it', 'provacinque', 1, 'num.', 'five', 'en', 'wiktionary', 'importato', 'enwikt:it:provacinque') returning id into v_n;
  insert into stg_wikizionario values ('it', 'provacinque', 'adj', 1, 'numero naturale che segue quattro e precede sei'),
    ('it', 'provacinque', 'noun', 1, 'cifra 5');
  perform importa_glosse_wikizionario();
  perform pg_temp.verifica(
    (select testo from glossa where lessema_id = v_n and provenienza = 'wikizionario') = 'numero naturale che segue quattro e precede sei',
    'un numerale prende la glossa dell''aggettivo del Wikizionario (cinque: «numero naturale che segue quattro e precede sei», non «cardinale» di Wikidata)');
  raise exception using errcode = 'P0098', message = 'annulla';
exception when sqlstate 'P0098' then null;
end $$;
select pg_temp.verifica(
  (select anno_da = 1590 and precisione = 'esatta' and provenienza = 'wiktionary' from attestazione where lessema_id = lx('it/pizza')),
  'pizza: prima attestazione 1590, secondo Wiktionary');

\echo '— glosse aggiuntive: Wikidata e traduzione automatica'
-- come nel caricamento: le glosse aggiuntive vengono sempre dopo quelle del Wikizionario
select importa_glosse_aggiuntive();
select pg_temp.verifica((select testo || '|' || provenienza from glossa where lessema_id = lx('it/pausare') and lingua = 'it') = 'fare una pausa|wikidata',
  'una definizione di Wikidata per una parola italiana senza glossa, con la stessa parte del discorso');
select pg_temp.verifica(not exists (select 1 from glossa where lessema_id = lx('it/centavo') and lingua = 'it' and provenienza = 'wikidata'),
  'Wikidata non entra se la parte del discorso non corrisponde (aggettivo per un sostantivo)');
select pg_temp.verifica(not exists (select 1 from glossa where lessema_id = lx('it/cento') and lingua = 'it' and provenienza = 'wikidata'),
  'una «glossa» di Wikidata che comincia con la maiuscola è un''etichetta, non una definizione: non entra');
select pg_temp.verifica((select testo || '|' || provenienza from glossa where lessema_id = lx('la/mobilis') and lingua = 'it') = 'mobile, sciolto|traduzione-automatica',
  'la traduzione automatica dà una glossa italiana a un etimo che non ne ha, dichiarata come tale');
select pg_temp.verifica((select testo || '|' || provenienza from glossa where lessema_id = lx('la/caro') and lingua = 'it') = 'carne|wikizionario',
  'la traduzione automatica non scavalca il Wikizionario');
select pg_temp.verifica((nodo_json(lx('la/mobilis'), 'it')->>'glossa_automatica')::boolean
                        and not (nodo_json(lx('la/caro'), 'it')->>'glossa_automatica')::boolean,
  'le glosse tradotte automaticamente sono segnate come tali');
create temp table glosse_xmin as select id, xmin::text as x from glossa;
select importa_glosse_wikizionario();
select importa_glosse_aggiuntive();
select pg_temp.verifica((select count(*) from glossa where provenienza in ('wikidata', 'traduzione-automatica')) = 2,
  'un nuovo import delle glosse rimette le stesse glosse aggiuntive, senza doppioni');
select pg_temp.verifica(
  (select count(*) from glosse_xmin p join glossa g on g.id = p.id and g.xmin::text = p.x) = (select count(*) from glosse_xmin)
  and (select count(*) from glossa) = (select count(*) from glosse_xmin),
  'e non riscrive nessuna glossa');

\echo '— genealogia delle lingue'
do $$
declare v_l text; v_a text; v_v text;
begin
  -- un antenato sbagliato nel database (scritto a mano, che salta una fase) cede a quello del pacchetto, e una lingua
  -- che il database fa varietà di una famiglia («lingua … (non precisata)») smette di esserlo
  select s.codice, s.antenato into v_l, v_a from stg_lingua s join lingua l on l.codice = s.codice
   where s.antenato is not null and s.antenato <> 'ine-pro' order by s.codice limit 1;
  update lingua set antenato = 'ine-pro' where codice = v_l;
  insert into lingua (codice, nome, sigla) values ('zzf', 'lingua di prova (non precisata)', 'zzf') on conflict do nothing;
  select s.codice into v_v from stg_lingua s join lingua l on l.codice = s.codice
   where s.varieta_di is null and s.codice <> v_l and l.antenato is null order by s.codice limit 1;
  update lingua set varieta_di = 'zzf' where codice = v_v;
  perform importa_wiktionary();
  perform pg_temp.verifica(v_l is not null and (select antenato from lingua where codice = v_l) = v_a,
    'l''antenato di una lingua è quello del pacchetto, anche dove il database ne aveva un altro');
  perform pg_temp.verifica(v_v is not null and (select varieta_di is null from lingua where codice = v_v),
    'una lingua non è una varietà di una famiglia');
  raise exception using errcode = 'P0098', message = 'annulla';
exception when sqlstate 'P0098' then null;
end $$;

\echo '— traslitterazioni finte'
do $$
declare v_id bigint := lx('it/carne'); v_r bigint; v_o bigint; v_pulito text;
begin
  -- una traslitterazione che è un pezzo di glossa (tucca, «liquid lard(?)») fa l'indirizzo; il pacchetto non la dà più
  update lessema set translit = 'liquid lard(?)' where id = v_id;
  perform pg_temp.verifica((select slug from lessema where id = v_id) <> 'it/carne', 'una traslitterazione finta cambia l''indirizzo');
  -- e lo stesso su una forma ricostruita con pedici e lettere modificatrici (*bʰōw-, «literally»: ine-pro/literally)
  v_r := (select l.id from lessema l join stg_lessema s on s.chiave = l.id_esterno
           where l.ricostruito and l.provenienza = 'wiktionary' and s.translit is null and l.lemma ~ '[₁₂₃ʰʷ]'
           order by l.id limit 1);
  update lessema set translit = 'literally' where id = v_r;
  -- e se l'indirizzo pulito è già di un'altra voce (*bʰōw- e *bʰow-: ine-pro/bhow), al primo numero d'omografo libero
  v_o := (select l.id from lessema l join stg_lessema s on s.chiave = l.id_esterno
           where l.ricostruito and l.provenienza = 'wiktionary' and s.translit is null and l.lemma ~ '[₁₂₃ʰʷ]'
             and l.id <> v_r and l.omografo = 1
           order by l.id limit 1);
  v_pulito := (select slug_di(lingua, lemma, null, omografo, ricostruito) from lessema where id = v_o);
  update lessema set translit = 'idem' where id = v_o;
  insert into lessema (lingua, lemma, omografo, ricostruito, provenienza)
    select lingua, norm(lemma), 1, true, 'redazione' from lessema where id = v_o;
  perform pg_temp.verifica((select count(*) from lessema where slug = v_pulito) = 1,
    'una voce della redazione occupa l''indirizzo pulito');
  perform importa_wiktionary();
  perform pg_temp.verifica((select translit is null and slug = 'it/carne' from lessema where id = v_id),
    'il nuovo import toglie la traslitterazione finta da un lemma in alfabeto latino, e l''indirizzo torna quello giusto');
  perform pg_temp.verifica(v_r is not null and (select translit is null and slug not like '%literally%' from lessema where id = v_r),
    'e da una forma ricostruita in alfabeto latino con pedici e lettere modificatrici');
  perform pg_temp.verifica((select translit is null and omografo = 2 and slug = slug_di(lingua, lemma, null, 2, ricostruito)
                              from lessema where id = v_o),
    'se l''indirizzo pulito è di un''altra voce, la traslitterazione finta va via e la voce passa al primo omografo libero');
  raise exception using errcode = 'P0098', message = 'annulla';
exception when sqlstate 'P0098' then null;
end $$;

\echo '— reimport'
-- con gli stessi dati un nuovo import non riscrive niente: ogni riga riscritta occupa spazio fino al vacuum
create temp table righe_prima as
  select 'lessema' as t, id, xmin::text as x from lessema where provenienza = 'wiktionary'
  union all select 'ipotesi', id, xmin::text from ipotesi where provenienza = 'wiktionary'
  union all select 'relazione', id, xmin::text from relazione where provenienza = 'wiktionary';
select importa_wiktionary();
select pg_temp.verifica(
  (select count(*) from righe_prima p
    where p.x is distinct from case p.t when 'lessema' then (select xmin::text from lessema where id = p.id)
                                        when 'ipotesi' then (select xmin::text from ipotesi where id = p.id)
                                        else (select xmin::text from relazione where id = p.id) end) = 0
  and (select count(*) from righe_prima) > 100,
  'un nuovo import con gli stessi dati non riscrive nessuna voce, ipotesi o arco: lo spazio non cresce');
create temp table prima as select count(*) as n from relazione where provenienza = 'wiktionary';
update relazione set stato_editoriale = 'rivisto'
 where esito_id = lx('it/carne') and etimo_id = lx('la/caro') and provenienza = 'wiktionary';
select importa_wiktionary();
select pg_temp.verifica((select count(*) from relazione where provenienza = 'wiktionary') = (select n from prima),
  'reimport idempotente: stesso numero di archi');
select pg_temp.verifica(
  (select count(*) from relazione where esito_id = lx('it/carne') and etimo_id = lx('la/caro')) = 1
  and (select stato_editoriale from relazione where esito_id = lx('it/carne') and etimo_id = lx('la/caro')) = 'rivisto',
  'un arco rivisto dalla redazione sopravvive al reimport, senza doppioni');

-- un'ipotesi verificata dalla redazione, i cui archi sono rimasti «importato», non perde la sua catena
create temp table verificata as
  select h.id, (select count(*) from relazione x where x.ipotesi_id = h.id) as archi
    from ipotesi h where h.esito_id = lx('it/burro') and h.provenienza = 'wiktionary' and h.stato = 'accolta' limit 1;
insert into rimando (opera_id, sv, posizione, ipotesi_id)
  select (select id from opera where sigla = 'DELI'), 'burro', 'accoglie', id from verificata;
update ipotesi set stato_editoriale = 'verificato' where id = (select id from verificata);
select importa_wiktionary();
select pg_temp.verifica(
  (select archi from verificata) > 0
  and (select count(*) from relazione x join verificata v on v.id = x.ipotesi_id) = (select archi from verificata),
  'un''ipotesi verificata conserva al reimport i suoi archi importati');

-- un abbinamento largo non deve fondere parole diverse: Τύρος (la città) non è τυρός (il formaggio).
-- Come in produzione: la città c'è già quando il formaggio arriva per la prima volta
delete from relazione where etimo_id = lx('grc/turos') or esito_id = lx('grc/turos');
delete from lessema where id = lx('grc/turos');
insert into lessema (lingua, lemma, omografo, ricostruito, translit, glossa, glossa_lingua, provenienza, stato_editoriale, id_esterno)
  values ('grc', 'Τύρος', 1, false, 'Túros', 'Tyre', 'en', 'wiktionary', 'importato', 'enwikt:grc:Τύρος');
select importa_wiktionary();
select pg_temp.verifica(
  (select count(*) from lessema where lingua = 'grc' and lemma = 'τυρός') = 1
  and (select glossa from lessema where lingua = 'grc' and lemma = 'Τύρος') = 'Tyre'
  and (select bool_or(e.lemma = 'τυρός') and not bool_or(e.lemma = 'Τύρος')
         from relazione x join lessema e on e.id = x.etimo_id where x.esito_id = lx('grc/bouturon')),
  'un nuovo import non fonde parole diverse per maiuscola o accento: Τύρος non è τυρός');

\echo '— dizionari del Perseus (Lewis & Short, LSJ)'
select pg_temp.verifica(
  (select l.provenienza = 'perseus' and l.glossa = 'grasshopper, locust, cricket' and l.glossa_lingua = 'en'
          and l.stato_editoriale = 'importato' and l.translit = 'akrís' and l.id_esterno = 'perseus:lsj:n3486'
     from lessema l where l.slug = 'grc/akris')
  and not exists (select 1 from ipotesi where esito_id = lx('grc/akris')),
  'un lemma che ha solo il dizionario entra con la sua glossa, come strato «perseus», senza catena: ἀκρίς, «cavalletta»');
select pg_temp.verifica(
  (select lemma from lessema where slug = 'grc/akris-2') = 'ἄκρις'
  and (select provenienza from lessema where slug = 'la/carus') = 'wiktionary'
  and (select lemma || ' ' || provenienza from lessema where slug = 'la/carus-2') = 'Carus perseus',
  'due parole con lo stesso indirizzo (ἀκρίς e ἄκρις, carus e Carus): la nuova prende il numero d''omografo libero');
select pg_temp.verifica(
  (select glossa from lessema where slug = 'la/abactus') is null
  and (select glossa from lessema where slug = 'la/abactus-2') = 'a driving away, robbing',
  'gli omografi del dizionario entrano nel suo ordine (abactus¹, abactus²)');
select pg_temp.verifica(
  not exists (select 1 from lessema where provenienza = 'perseus' and lemma in ('carus', 'levir', 'τυρός', 'δαήρ'))
  and (select count(*) from lessema where lingua = 'la' and lemma = 'levir') = 1,
  'i lemmi che Wiktionary ha già restano fuori, anche se il pacchetto li elenca (carus, lēvir, τυρός, δαήρ)');
select pg_temp.verifica(
  exists (select 1 from jsonb_array_elements(scheda('grc/akris', true, 'it')->'strati') x
           where x->>'codice' = 'perseus' and x->>'licenza' = 'CC BY-SA 4.0' and x->>'attribuzione' like '%perseus.tufts.edu%')
  and exists (select 1 from jsonb_array_elements(scheda('grc/akris', true, 'en')->'strati') x
               where x->>'codice' = 'perseus' and x->>'attribuzione' like 'Contains headwords%'),
  'la pagina della voce cita il Perseus e la licenza CC BY-SA 4.0, in italiano e in inglese');
create temp table d_prima as select id, slug, glossa from lessema where provenienza = 'perseus';
select pg_temp.verifica(
  (select (r->>'voci_nuove')::int = 0 and (r->>'voci_tolte')::int = 0 and (r->>'voci_aggiornate')::int = 0
     from importa_dizionari() r)
  and (select count(*) from lessema l join d_prima p on p.id = l.id and p.slug = l.slug
                                                    and p.glossa is not distinct from l.glossa) = (select count(*) from d_prima)
  and (select count(*) from lessema where provenienza = 'perseus') = (select count(*) from d_prima),
  'un nuovo import dei dizionari non cambia niente: stesse voci, stessi indirizzi');
insert into stg_glossa_tradotta values ('perseus:lsj:n3486', 'grasshopper, locust, cricket', 'cavalletta, locusta, grillo'),
                                       ('perseus:lsj:n3485', 'hill-top', 'cima');   -- tradotta da una glossa che non c'è più
select importa_glosse_wikizionario();
select importa_glosse_aggiuntive();
select pg_temp.verifica(
  (select testo from glossa where lessema_id = lx('grc/akris') and lingua = 'it' and provenienza = 'traduzione-automatica')
    = 'cavalletta, locusta, grillo'
  and (nodo_json(lx('grc/akris'), 'it')->>'glossa_automatica')::boolean,
  'anche le voci dei dizionari ricevono la glossa tradotta, segnata ≈');
select pg_temp.verifica(not exists (select 1 from glossa where lessema_id = lx('grc/akris-2') and lingua = 'it'),
  'una traduzione fatta da una glossa inglese diversa da quella di oggi non si usa (ἄκρις: «hill-top», non «hill-top, mountain peak»)');
-- Wiktionary arriva a una parola che c'era solo nel dizionario
insert into stg_lessema (chiave, lingua, lemma, omografo, ricostruito, translit, pos, glossa)
  values ('enwikt:grc:βαβαί', 'grc', 'βαβαί', 1, false, 'babaí', 'inter.', 'bless me!');
select importa_wiktionary();
select importa_dizionari();
select pg_temp.verifica(
  (select provenienza || ' ' || lemma from lessema where slug = 'grc/babai') = 'wiktionary βαβαί'
  and not exists (select 1 from lessema where provenienza = 'perseus' and lemma = 'βαβαί'),
  'quando Wiktionary arriva a una parola del dizionario, la voce del dizionario gli cede il posto e l''indirizzo (βαβαί)');
-- … e a una che la redazione ha già toccato
insert into glossa (lessema_id, lingua, testo, provenienza, stato_editoriale)
  values (lx('la/carus-2'), 'it', 'cognome romano', 'redazione', 'rivisto');
insert into stg_lessema (chiave, lingua, lemma, omografo, ricostruito, translit, pos, glossa)
  values ('enwikt:la:Carus', 'la', 'Carus', 1, false, null, 'np', 'a Roman cognomen');
select importa_wiktionary();
select importa_dizionari();
select pg_temp.verifica(
  (select count(*) from lessema where lingua = 'la' and lemma = 'Carus') = 1
  and (select provenienza from lessema where slug = 'la/carus-2') = 'perseus'
  and (select testo from glossa where lessema_id = lx('la/carus-2') and lingua = 'it') = 'cognome romano',
  'una voce del dizionario toccata dalla redazione resta, e Wiktionary la abbina senza doppioni (Carus)');
delete from stg_dizionario where chiave = 'perseus:ls:n8';
select importa_dizionari();
select pg_temp.verifica(
  not exists (select 1 from lessema where id_esterno = 'perseus:ls:n8')
  and (select glossa from lessema where slug = 'la/abactus-2') = 'a driving away, robbing',
  'una voce del dizionario che il pacchetto non ha più si toglie, se nessuno l''ha toccata; le altre restano dove sono');
-- una voce del dizionario che il pacchetto non ha più ma che una catena di Wiktionary usa resta, e la sua etimologia
-- non si toglie e rimette (orbatio, etimo dell'inglese orbation). Tutto si annulla alla fine
do $$
begin
  insert into lessema (lingua, lemma, provenienza, stato_editoriale, id_esterno)
    values ('la', 'provaorbatio', 'wiktionary', 'importato', 'enwikt:la:provaorbatio');
  with h as (insert into ipotesi (esito_id, etichetta, provenienza, stato_editoriale)
             values (lx('la/abactus-2'), 'Lewis & Short', 'perseus', 'importato') returning id)
  insert into relazione (ipotesi_id, esito_id, etimo_id, tipo, provenienza, stato_editoriale)
    select id, lx('la/abactus-2'), lx('grc/akris'), 'generico', 'perseus', 'importato' from h;
  with h as (insert into ipotesi (esito_id, etichetta, provenienza, stato_editoriale)
             values (lx('la/provaorbatio'), 'Wiktionary', 'wiktionary', 'importato') returning id)
  insert into relazione (ipotesi_id, esito_id, etimo_id, tipo, provenienza, stato_editoriale)
    select id, lx('la/provaorbatio'), lx('la/abactus-2'), 'generico', 'wiktionary', 'importato' from h;
  create temp table d_ipotesi on commit drop as
    select id from ipotesi where esito_id = lx('la/abactus-2') and provenienza = 'perseus';
  delete from stg_dizionario where chiave = (select id_esterno from lessema where slug = 'la/abactus-2');
  perform importa_dizionari();
  perform pg_temp.verifica(
    exists (select 1 from lessema where slug = 'la/abactus-2')
    and (select count(*) from ipotesi h join d_ipotesi d on d.id = h.id) = 1,
    'una voce del dizionario usata da una catena di Wiktionary resta con la sua etimologia, senza riscriverla (orbatio)');
  raise exception using errcode = 'P0098', message = 'annulla';
exception when sqlstate 'P0098' then null;
end $$;

\echo '— stime della prima attestazione dai dizionari'
select pg_temp.verifica(
  (select a.stima and a.anno_da = -184 and a.testo = 'Plauto' and a.banca_dati = 'Lewis & Short' and a.confidenza = 3
          and a.url like 'https://scaife.perseus.org/library/urn:cts:latinLit:phi0119%'
     from attestazione a where a.lessema_id = lx('la/carus') and a.id_esterno like 'stima:%')
  and exists (select 1 from autore where lingua = 'la' and sigla = 'phi0119' and nome = 'Plauto'),
  'carus: almeno dal 184 a.C., Plauto secondo il Lewis & Short, con il link all''opera; l''autore è nella tabella autore');
select pg_temp.verifica(
  (select a.precisione = 'secolo' and a.anno_da = -701 and a.confidenza = 2
     from attestazione a where a.lessema_id = lx('grc/akris-2') and a.stima),
  'una voce del dizionario riceve la sua stima (ἄκρις: Omero, VIII sec. a.C., confidenza 2 per la data per secolo)');
select pg_temp.verifica(not exists (select 1 from attestazione a where a.lessema_id = lx('la/caro') and a.stima),
  'un lemma con più voci nel dizionario (caro) non riceve stime: non si sa a quale voce vadano');
create temp table stime_xmin as select id, xmin::text as x from attestazione where stima;
select importa_stime();
select pg_temp.verifica(
  (select count(*) from stime_xmin p join attestazione a on a.id = p.id and a.xmin::text = p.x) = (select count(*) from stime_xmin)
  and (select count(*) from attestazione where stima) = (select count(*) from stime_xmin),
  'un nuovo import delle stime con gli stessi dati non riscrive niente');
delete from stg_stima where lemma = 'carus';
select importa_stime();
select pg_temp.verifica(not exists (select 1 from attestazione a where a.lessema_id = lx('la/carus') and a.stima),
  'una stima che il pacchetto non ha più si toglie');

\echo '— traduzioni e definizioni di Claude'
truncate stg_definizione;
insert into stg_definizione
select l.id_esterno, coalesce(l.glossa, ''), v.t, v.d, 'claude-opus-5-5'
  from lessema l
  join (values ('la/mobilis', 'mobile, movibile', 'Che si può muovere o spostare; in senso figurato, mutevole.'),
               ('la/caro', 'carne', 'La carne, come sostanza del corpo e come cibo.'),
               ('it/pausare', 'sostare', 'Fare una pausa, interrompere per breve tempo un’attività.'),
               ('it/centavo', 'centavo', 'Moneta divisionale di vari paesi dell’America Latina.')) v(s, t, d) on l.slug = v.s;
insert into stg_definizione
select id_esterno, 'una glossa che non c''è più', 'caro', 'Definizione nata da un''altra glossa.', 'claude-opus-5-5'
  from lessema where slug = 'la/carus';
-- una definizione nata senza glossa (una radice, *tréyes) resta quando la voce riceve una glossa («three»)
insert into stg_definizione
select id_esterno, '', null, 'Definizione nata senza glossa.', 'claude-opus-5-5'
  from lessema where glossa is not null and provenienza = 'wiktionary'
   and slug not in ('la/mobilis', 'la/caro', 'it/pausare', 'it/centavo', 'la/carus') order by slug limit 1;
select importa_glosse_aggiuntive();
select importa_definizioni();
select pg_temp.verifica(exists (select 1 from definizione where testo = 'Definizione nata senza glossa.' and provenienza = 'claude'),
  'una definizione nata senza glossa resta quando la voce riceve una glossa');
select pg_temp.verifica((select testo || '|' || provenienza from glossa where lessema_id = lx('la/mobilis') and lingua = 'it') = 'mobile, movibile|claude'
                        and (nodo_json(lx('la/mobilis'), 'it')->>'glossa_automatica')::boolean,
  'la traduzione di Claude prende il posto di quella di OPUS-MT, ed è segnata come automatica');
select pg_temp.verifica((select testo || '|' || provenienza from glossa where lessema_id = lx('la/caro') and lingua = 'it') = 'carne|wikizionario'
                        and exists (select 1 from definizione where lessema_id = lx('la/caro') and provenienza = 'claude'),
  'Claude non scavalca la glossa del Wikizionario, ma la definizione entra');
select pg_temp.verifica((select testo || '|' || provenienza from glossa where lessema_id = lx('it/pausare') and lingua = 'it') = 'fare una pausa|wikidata',
  'per una parola italiana la definizione breve di Wikidata viene prima della traduzione di Claude');
select pg_temp.verifica(not exists (select 1 from glossa where lessema_id = lx('it/centavo') and provenienza = 'claude')
                        and exists (select 1 from definizione where lessema_id = lx('it/centavo')),
  'per una parola italiana una «traduzione» uguale al lemma non diventa glossa; la definizione sì');
select pg_temp.verifica(not exists (select 1 from definizione where lessema_id = lx('la/carus'))
                        and not exists (select 1 from glossa where lessema_id = lx('la/carus') and provenienza = 'claude'),
  'una definizione nata da un''altra glossa non entra: aspetta quella nuova');
select pg_temp.verifica(
  (select l->>'definizione' = 'Che si può muovere o spostare; in senso figurato, mutevole.' and (l->>'definizione_automatica')::boolean
          and l->>'definizione_modello' = 'claude-opus-5-5' and l->>'definizione_lingua' = 'it'
     from (select scheda('la/mobilis')->'lessema' as l) x)
  and exists (select 1 from jsonb_array_elements(scheda('la/mobilis')->'strati') e where e->>'codice' = 'claude'),
  'la scheda porta la definizione, automatica, con il modello; lo strato di Claude è tra le fonti della pagina');
select pg_temp.verifica((scheda('la/mobilis', false, 'en')->'lessema'->>'definizione_lingua') = 'it',
  'sul sito inglese la definizione resta in italiano, dichiarata come tale');
create temp table definizioni_xmin as select id, xmin::text as x from definizione;
create temp table glosse_claude_xmin as select id, xmin::text as x from glossa where provenienza = 'claude';
select importa_glosse_aggiuntive();
select importa_definizioni();
select pg_temp.verifica(
  (select count(*) from definizione d join definizioni_xmin x on x.id = d.id and x.x = d.xmin::text) = (select count(*) from definizioni_xmin)
  and (select count(*) from definizione) = (select count(*) from definizioni_xmin)
  and (select count(*) from glossa g join glosse_claude_xmin x on x.id = g.id and x.x = g.xmin::text) = (select count(*) from glosse_claude_xmin),
  'un nuovo import delle definizioni con gli stessi dati non riscrive niente');
update definizione set testo = 'Che si muove; mutevole, incostante.', stato_editoriale = 'rivisto' where lessema_id = lx('la/mobilis');
truncate stg_definizione;
select importa_glosse_aggiuntive();
select importa_definizioni();
select pg_temp.verifica(
  (select testo = 'Che si muove; mutevole, incostante.' and provenienza = 'claude' from definizione where lessema_id = lx('la/mobilis'))
  and not (scheda('la/mobilis')->'lessema'->>'definizione_automatica')::boolean
  and not exists (select 1 from definizione where lessema_id = lx('la/caro')),
  'una definizione rivista dalla redazione resta, senza il segno ≈; quelle che il pacchetto non ha più si tolgono');
select pg_temp.verifica((select testo || '|' || provenienza from glossa where lessema_id = lx('la/mobilis') and lingua = 'it') = 'mobile, sciolto|traduzione-automatica',
  'senza la traduzione di Claude torna quella di OPUS-MT');


\echo '— pronunce'
truncate stg_pronuncia;
insert into stg_pronuncia
select id_esterno, '{"i": [["/ˈka.ro/", "Classical-Latin"], ["[ˈkaː.ro]", "Ecclesiastical-Latin"]], "s": "ca‧ro", "a": "LL-caro.wav"}'
  from lessema where slug = 'la/caro';
select importa_pronunce();
select pg_temp.verifica((select ipa->0->>0 || '|' || (ipa->1->>1) || '|' || sillabazione || '|' || audio from pronuncia where lessema_id = lx('la/caro'))
                        = '/ˈka.ro/|Ecclesiastical-Latin|ca‧ro|LL-caro.wav',
  'la pronuncia entra: le trascrizioni IPA con la varietà, la sillabazione, l''audio');
select pg_temp.verifica((select (r->>'nuove')::int + (r->>'cambiate')::int from (select importa_pronunce() as r) x) = 0,
  'una pronuncia uguale non si riscrive');
truncate stg_pronuncia;
create temp table esito_pronunce as select importa_pronunce() as r;   -- la cancellazione si vede dall'istruzione dopo
select pg_temp.verifica((select (r->>'tolte')::int from esito_pronunce) = 1
                        and not exists (select 1 from pronuncia where lessema_id = lx('la/caro')),
  'una pronuncia che Wiktionary non dà più si toglie');


\echo '— sensi'
truncate stg_sensi;
insert into stg_sensi
select id_esterno, '{"t": "carō f (genitive carnis); third declension", "s": [["flesh, meat", ""], ["the body", "figuratively"]]}'
  from lessema where slug = 'la/caro';
select importa_sensi();
select pg_temp.verifica((select testa || '|' || (sensi->1->>1) from sensi where lessema_id = lx('la/caro')) = 'carō f (genitive carnis); third declension|figuratively',
  'la riga delle forme e le accezioni con le etichette d''uso entrano');
select pg_temp.verifica((select (r->>'nuove')::int + (r->>'cambiate')::int from (select importa_sensi() as r) x) = 0,
  'accezioni uguali non si riscrivono');

\echo '— traslitterazioni nuove'
do $$
begin
  insert into lessema (lingua, lemma, omografo, translit, provenienza, stato_editoriale, id_esterno)
    values ('grc', 'ζζα', 1, 'zza', 'wiktionary', 'importato', 'prova:zza'), ('grc', 'ζζβ', 1, 'zzb', 'wiktionary', 'importato', 'prova:zzb');
  insert into stg_lessema (chiave, lingua, lemma, omografo, ricostruito, translit)
    values ('prova:zza', 'grc', 'ζζα', 1, false, 'zzz'), ('prova:zzb', 'grc', 'ζζβ', 1, false, 'zzz');
  perform importa_wiktionary();
  perform pg_temp.verifica((select count(*) from lessema where slug = 'grc/zzz') = 1,
    'due voci che con la traslitterazione nuova andrebbero allo stesso indirizzo: ne cambia una, e l''import non si ferma');
  raise exception using errcode = 'P0098', message = 'annulla';
exception when sqlstate 'P0098' then null;
end $$;

\echo '— omografi rinumerati tra due pacchetti'
do $$
begin
  -- nel database la riga dell'omografo 2 è di *zzk-@seize; nel pacchetto nuovo *zzk-@head è l'omografo 2 e *zzk-@seize il 3
  insert into lessema (lingua, lemma, omografo, ricostruito, provenienza, stato_editoriale, id_esterno)
    values ('ine-pro', 'zzk-', 2, true, 'wiktionary', 'importato', 'prova:*zzk-@seize');
  insert into stg_lessema (chiave, lingua, lemma, omografo, ricostruito)
    values ('prova:*zzk-@head', 'ine-pro', 'zzk-', 2, true), ('prova:*zzk-@seize', 'ine-pro', 'zzk-', 3, true);
  perform importa_wiktionary();
  perform pg_temp.verifica(
    (select count(distinct id) from lessema where id_esterno in ('prova:*zzk-@head', 'prova:*zzk-@seize')) = 2
    and (select omografo from lessema where id_esterno = 'prova:*zzk-@seize') = 2,
    'due radici omografe restano due voci anche se il pacchetto le rinumera: la riga già presa per identificativo non si riprende per numero d''omografo, e l''indirizzo di quella che c''era non cambia');
  raise exception using errcode = 'P0098', message = 'annulla';
exception when sqlstate 'P0098' then null;
end $$;

\echo '— una parola ricostruita in due voci diventa una voce sola'
do $$
declare
  v_base bigint; v_ident bigint; v_a bigint; v_b bigint; v_h bigint; v_def bigint; v_area bigint; v_sola bigint; v_n int;
begin
  -- nel database *zzwores (dal sanscrito) e *zzwores@four (dal greco) sono due voci; nel pacchetto nuovo è una
  insert into lessema (lingua, lemma, omografo, ricostruito, provenienza, stato_editoriale, id_esterno)
    values ('ine-pro', 'zzwores', 1, true, 'wiktionary', 'importato', 'prova:*zzwores') returning id into v_base;
  insert into lessema (lingua, lemma, omografo, ricostruito, provenienza, stato_editoriale, id_esterno, glossa, glossa_lingua)
    values ('ine-pro', 'zzwores', 2, true, 'wiktionary', 'importato', 'prova:*zzwores@four', 'four', 'en') returning id into v_ident;
  -- la glossa e la definizione di Claude non trattengono la voce uscita (*h₂nḗr@man restava nel database, senza parole sotto)
  insert into glossa (lessema_id, lingua, testo, provenienza, stato_editoriale) values (v_ident, 'it', 'quattro', 'claude', 'importato');
  insert into definizione (lessema_id, lingua, testo, provenienza, modello, stato_editoriale)
    values (v_ident, 'it', 'Il numerale «quattro».', 'claude', 'prova', 'importato');
  insert into lessema (lingua, lemma, provenienza, stato_editoriale, id_esterno)
    values ('la', 'zzquattuor', 'wiktionary', 'importato', 'prova:zzquattuor') returning id into v_a;
  insert into lessema (lingua, lemma, provenienza, stato_editoriale, id_esterno)
    values ('la', 'zztettares', 'wiktionary', 'importato', 'prova:zztettares') returning id into v_b;
  insert into ipotesi (esito_id, etichetta, stato, confidenza, provenienza, stato_editoriale, id_esterno)
    values (v_a, 'Wiktionary', 'accolta', 3, 'wiktionary', 'importato', 'prova:zzquattuor#wikt') returning id into v_h;
  insert into relazione (ipotesi_id, esito_id, etimo_id, tipo, ordine, confidenza, provenienza, stato_editoriale, id_esterno)
    values (v_h, v_a, v_base, 'eredita', 1, 3, 'wiktionary', 'importato', 'prova:zzquattuor#wikt#0');
  insert into ipotesi (esito_id, etichetta, stato, confidenza, provenienza, stato_editoriale, id_esterno)
    values (v_b, 'Wiktionary', 'accolta', 3, 'wiktionary', 'importato', 'prova:zztettares#wikt') returning id into v_h;
  insert into relazione (ipotesi_id, esito_id, etimo_id, tipo, ordine, confidenza, provenienza, stato_editoriale, id_esterno)
    values (v_h, v_b, v_ident, 'eredita', 1, 3, 'wiktionary', 'importato', 'prova:zztettares#wikt#0');
  insert into stg_lessema (chiave, lingua, lemma, omografo, ricostruito, glossa)
    values ('prova:*zzwores', 'ine-pro', 'zzwores', 1, true, 'four'), ('prova:zzquattuor', 'la', 'zzquattuor', 1, false, null),
           ('prova:zztettares', 'la', 'zztettares', 1, false, null);
  insert into stg_ipotesi (chiave, esito, etichetta, stato, confidenza, origine)
    values ('prova:zzquattuor#wikt', 'prova:zzquattuor', 'Wiktionary', 'accolta', 3, 'etimo'),
           ('prova:zztettares#wikt', 'prova:zztettares', 'Wiktionary', 'accolta', 3, 'etimo');
  insert into stg_relazione (chiave, ipotesi, esito, etimo, tipo, ordine, confidenza)
    values ('prova:zzquattuor#wikt#0', 'prova:zzquattuor#wikt', 'prova:zzquattuor', 'prova:*zzwores', 'eredita', 1, 3),
           ('prova:zztettares#wikt#0', 'prova:zztettares#wikt', 'prova:zztettares', 'prova:*zzwores', 'eredita', 1, 3);
  perform importa_wiktionary();
  -- la pulizia vuole un pacchetto intero: righe che non entrano, solo per superare la soglia
  insert into stg_lessema (chiave, lingua, lemma, omografo, ricostruito)
    select 'riempi:' || n, 'la', 'zz' || n, 1, false from generate_series(1, 1000) n;
  perform pulisci_wiktionary();
  perform pg_temp.verifica(
    (select array_agg(id) from lessema where lingua = 'ine-pro' and lemma = 'zzwores') = array[v_base]
    and (select slug = 'ine-pro/zzwores' and glossa = 'four' from lessema where id = v_base)
    and (select array_agg(esito_id order by esito_id) from relazione where etimo_id = v_base) = array[v_a, v_b],
    'due voci di una parola ricostruita diventano una: resta quella senza identificativo, con il suo indirizzo, la glossa e i discendenti di tutte e due');
  -- una definizione o un'area della redazione trattengono una voce uscita dal pacchetto, quelle di Claude no
  insert into lessema (lingua, lemma, ricostruito, provenienza, stato_editoriale, id_esterno)
    values ('ine-pro', 'zzdef-', true, 'wiktionary', 'importato', 'prova:*zzdef-') returning id into v_def;
  insert into lessema (lingua, lemma, ricostruito, provenienza, stato_editoriale, id_esterno)
    values ('ine-pro', 'zzarea-', true, 'wiktionary', 'importato', 'prova:*zzarea-') returning id into v_area;
  insert into lessema (lingua, lemma, ricostruito, provenienza, stato_editoriale, id_esterno)
    values ('ine-pro', 'zzsola-', true, 'wiktionary', 'importato', 'prova:*zzsola-') returning id into v_sola;
  insert into definizione (lessema_id, lingua, testo, provenienza, modello, stato_editoriale)
    values (v_def, 'it', 'Scritta dalla redazione.', 'redazione', null, 'rivisto'), (v_sola, 'it', 'Scritta da un modello.', 'claude', 'prova', 'importato');
  insert into area_radice (lessema_id, area, provenienza) values (v_area, 'casa', 'redazione'), (v_sola, 'casa', 'claude');
  v_n := togli_voci_uscite();
  perform pg_temp.verifica(
    v_n = 1 and (select array_agg(id order by id) from lessema where id in (v_def, v_area, v_sola)) = array[v_def, v_area]
    and togli_voci_uscite() = 0,
    'una voce uscita dal pacchetto se ne va anche con la definizione e l''area di Claude, ma non con quelle della redazione');
  raise exception using errcode = 'P0098', message = 'annulla';
exception when sqlstate 'P0098' then null;
end $$;

\echo '— la ś del protoslavo: le voci scritte con la s cambiano lemma e restano la stessa riga'
begin;
insert into lessema (lingua, lemma, omografo, ricostruito, glossa, glossa_lingua, provenienza, stato_editoriale, id_esterno) values
  ('sla-pro', 'sědъ', 1, true, 'gray', 'en', 'wiktionary', 'importato', 'enwikt:sla-pro:*sědъ'),
  ('sla-pro', 'sěrъ', 1, true, 'gray', 'en', 'wiktionary', 'rivisto', 'enwikt:sla-pro:*sěrъ'),
  ('sla-pro', 'vьsь', 1, true, 'hamlet, village', 'en', 'wiktionary', 'importato', 'enwikt:sla-pro:*vьsь'),
  ('sla-pro', 'vьsь', 2, true, 'all', 'en', 'wiktionary', 'importato', 'enwikt:sla-pro:*vьsь@all');
create temp table prima_acuto on commit drop as select id, id_esterno, lemma, slug from lessema where id_esterno like 'enwikt:sla-pro:%';
\ir aggiornamenti/2026-12-24-acuto-protoslavo.sql
\ir aggiornamenti/2026-12-24-acuto-protoslavo.sql
select pg_temp.verifica(
  (select l.lemma = 'śědъ' and l.id_esterno = 'enwikt:sla-pro:*śědъ' and l.slug = p.slug
     from prima_acuto p join lessema l using (id) where p.id_esterno = 'enwikt:sla-pro:*sědъ')
  and (select l.lemma = 'vьśь' and l.id_esterno = 'enwikt:sla-pro:*vьśь' and l.slug = p.slug and l.omografo = 2
         from prima_acuto p join lessema l using (id) where p.id_esterno = 'enwikt:sla-pro:*vьsь@all')
  and (select l.lemma = 'vьsь' and l.id_esterno = p.id_esterno and l.slug = p.slug from prima_acuto p join lessema l using (id) where p.id_esterno = 'enwikt:sla-pro:*vьsь')
  and (select l.lemma = 'sěrъ' from prima_acuto p join lessema l using (id) where p.id_esterno = 'enwikt:sla-pro:*sěrъ'),
  '*sědъ diventa *śědъ e *vьsь@all diventa *vьśь «all», con il loro indirizzo; *vьsь resta il villaggio, e una voce rivista dalla redazione non cambia');
-- e l'import che segue le ritrova: nel pacchetto *vьsь e *vьśь sono tutte e due l'omografo 1, ma slug_di() toglie l'acuto
-- e l'indirizzo senza numero è uno solo. Resta al villaggio; le righe sono le stesse, nessuna voce nuova
insert into stg_lessema (chiave, lingua, lemma, omografo, ricostruito, glossa) values
  ('enwikt:sla-pro:*śědъ', 'sla-pro', 'śědъ', 1, true, 'gray'),
  ('enwikt:sla-pro:*vьsь', 'sla-pro', 'vьsь', 1, true, 'hamlet, village'),
  ('enwikt:sla-pro:*vьśь', 'sla-pro', 'vьśь', 1, true, 'all, the whole of');
select importa_wiktionary() is not null as importato \gset
insert into stg_lessema (chiave, lingua, lemma, omografo, ricostruito)   -- la pulizia vuole un pacchetto intero
  select 'riempi:' || n, 'la', 'zz' || n, 1, false from generate_series(1, 1000) n;
select pulisci_wiktionary() is not null as pulito \gset
select pg_temp.verifica(
  (select array_agg(l.id_esterno || ' ' || l.slug || ' ' || l.glossa order by l.id) from lessema l where l.lingua = 'sla-pro' and l.lemma in ('śědъ', 'sědъ', 'vьśь', 'vьsь'))
    = (select array_agg(case p.id_esterno when 'enwikt:sla-pro:*sědъ' then 'enwikt:sla-pro:*śědъ ' || p.slug || ' gray'
                                          when 'enwikt:sla-pro:*vьsь@all' then 'enwikt:sla-pro:*vьśь ' || p.slug || ' all, the whole of'
                                          else p.id_esterno || ' ' || p.slug || ' hamlet, village' end order by p.id)
         from prima_acuto p where p.id_esterno <> 'enwikt:sla-pro:*sěrъ')
  and (select slug from lessema where id_esterno = 'enwikt:sla-pro:*vьśь') = 'sla-pro/vьsь-2',
  'l''import ritrova le voci con la ś nella loro riga: *vьśь «all» resta a sla-pro/vьsь-2, *vьsь «village» a sla-pro/vьsь');
rollback;

\echo '— la quantità delle vocali protoslave: una voce sola con il suo indirizzo, e gli omografi restano due'
begin;
insert into lessema (lingua, lemma, omografo, ricostruito, glossa, glossa_lingua, provenienza, stato_editoriale, id_esterno) values
  ('sla-pro', 'pokāzati', 1, true, null, 'en', 'wiktionary', 'importato', 'enwikt:sla-pro:*pokāzati'),
  ('sla-pro', 'žārā', 1, true, null, 'en', 'wiktionary', 'rivisto', 'enwikt:sla-pro:*žārā'),
  ('sla-pro', 'mǭka', 1, true, 'flour', 'en', 'wiktionary', 'importato', 'enwikt:sla-pro:*mǭka'),
  ('sla-pro', 'mǫka', 2, true, 'torment, torture', 'en', 'wiktionary', 'importato', 'enwikt:sla-pro:*mǫka'),
  ('sla-pro', 'pāxati', 1, true, null, 'en', 'wiktionary', 'importato', 'enwikt:sla-pro:*pāxati'),
  ('sla-pro', 'pāxati', 2, true, 'plow', 'en', 'wiktionary', 'importato', 'enwikt:sla-pro:*pāxati@plow'),
  ('sla-pro', 'paxati', 3, true, 'to sweep', 'en', 'wiktionary', 'importato', 'enwikt:sla-pro:*paxati'),
  ('sla-pro', 'vīno', 1, true, 'wine', 'en', 'wiktionary', 'importato', 'enwikt:sla-pro:*vīno'),
  ('sla-pro', 'vino', 2, true, 'wine', 'en', 'wiktionary', 'importato', 'enwikt:sla-pro:*vino');
create temp table prima_quantita on commit drop as select id, id_esterno, slug from lessema where id_esterno like 'enwikt:sla-pro:%';
\ir aggiornamenti/2026-12-25-quantita-protoslavo.sql
\ir aggiornamenti/2026-12-25-quantita-protoslavo.sql
select pg_temp.verifica(
  (select array_agg(p.id_esterno || ' → ' || l.id_esterno || ' ' || l.lemma order by p.id) from prima_quantita p join lessema l using (id) where l.slug = p.slug)
    = array['enwikt:sla-pro:*pokāzati → enwikt:sla-pro:*pokazati pokazati', 'enwikt:sla-pro:*žārā → enwikt:sla-pro:*žārā žārā',
            'enwikt:sla-pro:*mǭka → enwikt:sla-pro:*mǫka:2 mǫka', 'enwikt:sla-pro:*mǫka → enwikt:sla-pro:*mǫka mǫka',
            'enwikt:sla-pro:*pāxati → enwikt:sla-pro:*pāxati pāxati', 'enwikt:sla-pro:*pāxati@plow → enwikt:sla-pro:*paxati:2 paxati',
            'enwikt:sla-pro:*paxati → enwikt:sla-pro:*paxati paxati', 'enwikt:sla-pro:*vīno → enwikt:sla-pro:*vīno vīno', 'enwikt:sla-pro:*vino → enwikt:sla-pro:*vino vino'],
  '*pokāzati diventa *pokazati, *mǭka «flour» *mǫka:2 e *pāxati@plow *paxati:2, nella stessa riga e con lo stesso indirizzo; una voce rivista dalla redazione non cambia');
-- nel pacchetto che segue *vīno non c'è più: la voce rimasta prende l'indirizzo senza numero, come *paxati «to sweep»
insert into stg_lessema (chiave, lingua, lemma, omografo, ricostruito, glossa) values
  ('enwikt:sla-pro:*pokazati', 'sla-pro', 'pokazati', 1, true, 'to show'),
  ('enwikt:sla-pro:*mǫka', 'sla-pro', 'mǫka', 1, true, 'torment, torture'), ('enwikt:sla-pro:*mǫka:2', 'sla-pro', 'mǫka', 2, true, 'flour'),
  ('enwikt:sla-pro:*paxati', 'sla-pro', 'paxati', 1, true, 'to sweep'), ('enwikt:sla-pro:*paxati:2', 'sla-pro', 'paxati', 2, true, 'to plow?'),
  ('enwikt:sla-pro:*vino', 'sla-pro', 'vino', 1, true, 'wine');
select importa_wiktionary() is not null as importato \gset
insert into stg_lessema (chiave, lingua, lemma, omografo, ricostruito)   -- la pulizia vuole un pacchetto intero
  select 'riempi:' || n, 'la', 'zz' || n, 1, false from generate_series(1, 1000) n;
select pulisci_wiktionary() is not null as pulito \gset
select pg_temp.verifica(
  (select array_agg(substr(l.id_esterno, 16) || ' ' || l.slug || ' ' || coalesce(l.glossa, '—') || case when p.id_esterno = l.id_esterno then '' else ' < ' || substr(p.id_esterno, 16) end order by l.id)
     from lessema l left join prima_quantita p using (id) where l.lingua = 'sla-pro' and l.lemma in ('pokazati', 'pokāzati', 'mǫka', 'mǭka', 'paxati', 'pāxati', 'vino', 'vīno'))
    = array['*pokazati sla-pro/pokazati to show < *pokāzati', '*mǫka:2 sla-pro/moka flour < *mǭka', '*mǫka sla-pro/moka-2 torment, torture',
            '*paxati:2 sla-pro/paxati-2 to plow? < *pāxati@plow', '*paxati sla-pro/paxati to sweep', '*vino sla-pro/vino wine'],
  'dopo l''import *vino ha l''indirizzo che teneva *vīno; la farina resta a sla-pro/moka e il tormento a sla-pro/moka-2, nessuna voce nuova');
-- *pāxati senza la voce a sé dell'identificativo (il pacchetto della ś): è lui che diventa *paxati:2
delete from lessema where id_esterno in ('enwikt:sla-pro:*paxati:2', 'enwikt:sla-pro:*pāxati');
insert into lessema (lingua, lemma, omografo, ricostruito, provenienza, stato_editoriale, id_esterno) values ('sla-pro', 'pāxati', 2, true, 'wiktionary', 'importato', 'enwikt:sla-pro:*pāxati');
\ir aggiornamenti/2026-12-25-quantita-protoslavo.sql
select pg_temp.verifica(
  (select array_agg(id_esterno || ' ' || slug order by slug) from lessema where lingua = 'sla-pro' and lemma in ('paxati', 'pāxati'))
    = array['enwikt:sla-pro:*paxati sla-pro/paxati', 'enwikt:sla-pro:*paxati:2 sla-pro/paxati-2'],
  '*pāxati diventa *paxati:2 anche dove *pāxati@plow non è una voce a sé');
rollback;

\echo '— l''ipotesi segue la voce che cambia chiave e la proposta che cambia numero'
begin;
insert into lessema (lingua, lemma, omografo, ricostruito, glossa, glossa_lingua, provenienza, stato_editoriale, id_esterno) values
  ('ine-pro', 'zzalzare-', 1, true, 'raise', 'en', 'wiktionary', 'importato', 'enwikt:ine-pro:*zzalzare-'),
  ('ine-pro', 'zzaltra-', 1, true, 'other', 'en', 'wiktionary', 'importato', 'enwikt:ine-pro:*zzaltra-'),
  ('sla-pro', 'pőlziti', 1, true, null, 'en', 'wiktionary', 'importato', 'enwikt:sla-pro:*pőlziti'),
  ('sla-pro', 'zzuno', 1, true, null, 'en', 'wiktionary', 'importato', 'enwikt:sla-pro:*zzuno'),
  ('sla-pro', 'zzdue', 1, true, null, 'en', 'wiktionary', 'importato', 'enwikt:sla-pro:*zzdue'),
  ('sla-pro', 'zztre', 1, true, null, 'en', 'wiktionary', 'importato', 'enwikt:sla-pro:*zztre'),
  ('la-med', 'zzgemella', 1, false, null, 'en', 'wiktionary', 'importato', 'enwikt:la-med:zzgemella');
insert into ipotesi (esito_id, etichetta, stato, confidenza, origine, provenienza, stato_editoriale, id_esterno)
  select l.id, h.etichetta, 'accolta', 3, 'etimo', 'wiktionary', h.stato::stato_editoriale, l.id_esterno || h.chiave
    from (values ('*pőlziti', 'Wiktionary', '#wikt', 'importato'), ('*zzuno', 'Wiktionary (radice dichiarata)', '#wikt-radice', 'importato'),
                 ('*zztre', 'Wiktionary (radice dichiarata)', '#wikt-radice', 'rivisto')) h(lemma, etichetta, chiave, stato)
    join lessema l on l.id_esterno = 'enwikt:sla-pro:' || h.lemma;
insert into relazione (ipotesi_id, esito_id, etimo_id, tipo, ordine, confidenza, provenienza, stato_editoriale, id_esterno)
  select h.id, h.esito_id, e.id, 'derivazione', 1, 3, 'wiktionary', 'importato', h.id_esterno || '#0'
    from ipotesi h join lessema e on e.id_esterno = 'enwikt:ine-pro:*zzalzare-' where h.id_esterno like 'enwikt:sla-pro:%';
create temp table prima_ipotesi on commit drop as select id, esito_id, id_esterno from ipotesi where id_esterno like 'enwikt:sla-pro:%';
\ir aggiornamenti/2026-12-25-quantita-protoslavo.sql
insert into stg_lessema (chiave, lingua, lemma, omografo, ricostruito, glossa) values
  ('enwikt:ine-pro:*zzalzare-', 'ine-pro', 'zzalzare-', 1, true, 'raise'), ('enwikt:ine-pro:*zzaltra-', 'ine-pro', 'zzaltra-', 1, true, 'other'),
  ('enwikt:sla-pro:*polziti', 'sla-pro', 'polziti', 1, true, null), ('enwikt:sla-pro:*zzuno', 'sla-pro', 'zzuno', 1, true, null),
  ('enwikt:sla-pro:*zzdue', 'sla-pro', 'zzdue', 1, true, null), ('enwikt:sla-pro:*zztre', 'sla-pro', 'zztre', 1, true, null),
  ('enwikt:la:zzgemella', 'la', 'zzgemella', 1, false, null), ('enwikt:la-med:zzgemella', 'la-med', 'zzgemella', 1, false, null);
insert into stg_ipotesi (chiave, esito, etichetta, stato, confidenza, origine) values   -- il latino e il latino medievale, una riga sola
  ('enwikt:la:zzgemella#wikt', 'enwikt:la:zzgemella', 'Wiktionary', 'accolta', 3, 'etimo'),
  ('enwikt:la-med:zzgemella#wikt', 'enwikt:la-med:zzgemella', 'Wiktionary', 'accolta', 3, 'etimo');
insert into stg_ipotesi (chiave, esito, etichetta, stato, confidenza, origine)
  select 'enwikt:sla-pro:' || lemma || chiave, 'enwikt:sla-pro:' || lemma, etichetta, stato::stato_ipotesi, confidenza, 'etimo'
    from (values ('*polziti', '#wikt', 'Wiktionary', 'accolta', 3),
                 ('*zzuno', '#wikt', 'Wiktionary', 'accolta', 3), ('*zzuno', '#wikt-radice-alt1', 'Wiktionary (radice dichiarata)', 'alternativa', 1),
                 ('*zzdue', '#wikt-aaa', 'Wiktionary (radice dichiarata)', 'alternativa', 1), ('*zzdue', '#wikt-radice', 'Wiktionary (radice dichiarata)', 'accolta', 2),
                 ('*zztre', '#wikt-radice-alt1', 'Wiktionary (radice dichiarata)', 'alternativa', 1)) v(lemma, chiave, etichetta, stato, confidenza);
insert into stg_relazione (chiave, ipotesi, esito, etimo, tipo, ordine, confidenza)
  select chiave || '#0', chiave, esito, 'enwikt:ine-pro:' || case when chiave ~ '(aaa|alt1|zzuno#wikt)$' then '*zzaltra-' else '*zzalzare-' end, 'derivazione', 1, 3
    from stg_ipotesi where chiave like 'enwikt:sla-pro:%';
select importa_wiktionary() is not null as importato \gset
insert into stg_lessema (chiave, lingua, lemma, omografo, ricostruito)   -- la pulizia vuole un pacchetto intero
  select 'riempi:' || n, 'la', 'zz' || n, 1, false from generate_series(1, 1000) n;
select pulisci_wiktionary() is not null as pulito \gset
create temp table dopo_ipotesi on commit drop as
  select substr(h.id_esterno, 16) as chiave, h.stato, h.id, p.id is not null as stessa_riga, (select string_agg(e.lemma, '+') from relazione r join lessema e on e.id = r.etimo_id where r.ipotesi_id = h.id) as etimo
    from ipotesi h join lessema l on l.id = h.esito_id left join prima_ipotesi p on p.id = h.id where l.id_esterno like 'enwikt:sla-pro:%' and h.id_esterno like 'enwikt:sla-pro:%';
select pg_temp.verifica(
  (select array_agg(concat_ws(' ', chiave, stato, etimo, case when stessa_riga then 'stessa riga' end)) from dopo_ipotesi where chiave like '*p%')
    = array['*polziti#wikt accolta zzalzare- stessa riga'],
  'una voce che cambia chiave (*pőlziti → *polziti) tiene la sua etimologia: prima la nuova non entrava e la pulizia toglieva la vecchia');
select pg_temp.verifica(
  (select array_agg(concat_ws(' ', chiave, stato, etimo, case when stessa_riga then 'stessa riga' end) order by chiave) from dopo_ipotesi where chiave like '*zzuno%')
    = array['*zzuno#wikt accolta zzaltra-', '*zzuno#wikt-radice-alt1 alternativa zzaltra- stessa riga'],
  'la radice dichiarata che passa da accolta ad alternativa (#wikt-radice → #wikt-radice-alt1) resta tra le ipotesi');
select pg_temp.verifica(
  (select array_agg(concat_ws(' ', chiave, stato, etimo) order by chiave) from dopo_ipotesi where chiave like '*zzdue%') = array['*zzdue#wikt-radice accolta zzalzare-'],
  'tra due ipotesi del pacchetto con la stessa etichetta entra l''accolta');
select pg_temp.verifica(
  (select array_agg(concat_ws(' ', chiave, stato, etimo, case when stessa_riga then 'stessa riga' end)) from dopo_ipotesi where chiave like '*zztre%')
    = array['*zztre#wikt-radice accolta zzalzare- stessa riga'],
  'un''ipotesi rivista dalla redazione resta com''è, con la sua chiave');
select pg_temp.verifica(
  (select array_agg(l.id_esterno || ' ' || h.id_esterno || ' ' || h.stato) from lessema l join ipotesi h on h.esito_id = l.id where l.lemma = 'zzgemella')
    = array['enwikt:la-med:zzgemella enwikt:la-med:zzgemella#wikt accolta'],
  'due voci del pacchetto nella stessa riga (una lingua e la sua varietà): vale l''ipotesi della voce stessa');
rollback;

\echo '— etimologie dei dizionari e analisi della forma'
select pg_temp.verifica(
  (select h.etichetta = 'Lewis & Short' and h.stato = 'accolta' and h.confidenza = 3 and h.provenienza = 'perseus'
          and (select string_agg(e.lemma || ':' || x.tipo, ',') from relazione x join lessema e on e.id = x.etimo_id
                where x.ipotesi_id = h.id) = 'carus:derivazione'
          and exists (select 1 from rimando m join opera o on o.id = m.opera_id
                       where m.ipotesi_id = h.id and o.sigla = 'Lewis–Short' and m.sv = 'Carus')
     from ipotesi h where h.esito_id = lx('la/carus-2')),
  'una voce senza etimologia riceve quella del dizionario, citato come fonte (Carus ← carus, Lewis & Short); l''analisi della forma cede al dizionario');
select pg_temp.verifica(
  (select h.etichetta = 'Analisi della forma' and h.confidenza = 2
          and (select x.affisso || x.confidenza from relazione x where x.ipotesi_id = h.id) = 're-2'
          and not exists (select 1 from rimando m where m.ipotesi_id = h.id)
     from ipotesi h where h.esito_id = lx('la/moveo') and h.provenienza = 'perseus'),
  'l''analisi della forma entra con certezza 2, senza fonte, con il prefisso come affisso');
select pg_temp.verifica(
  not exists (select 1 from ipotesi h where h.provenienza = 'perseus'
                 and h.esito_id in (lx('la/mobilis'), lx('la/abactus-2'), lx('grc/akris-2'))),
  'niente etimologia dei dizionari dove Wiktionary ne dà una (mobilis) o dove l''etimo non è tra le voci (abactus ← abigo, ἄκρις ← ἄκρος)');
select pg_temp.verifica(
  (select h.etichetta = 'Wikizionario' and h.provenienza = 'wikizionario' and h.confidenza = 3
          and exists (select 1 from rimando m join opera o on o.id = m.opera_id where m.ipotesi_id = h.id and o.sigla = 'Wikizionario')
     from ipotesi h where h.esito_id = lx('it/oscuro'))
  and (select h.confidenza from ipotesi h where h.esito_id = lx('it/torto') and h.provenienza = 'wikizionario') = 2,
  'una voce italiana senza etimologia riceve quella del Wikizionario, citato come fonte; un rimando «vedi» vale certezza 2');
select pg_temp.verifica(
  exists (select 1 from rimando m join opera o on o.id = m.opera_id join ipotesi h on h.id = m.ipotesi_id
           where h.esito_id = lx('it/carne') and h.stato = 'accolta' and h.provenienza = 'wiktionary'
             and o.sigla = 'Wikizionario' and m.posizione = 'accoglie' and m.nota = 'concorda con Wiktionary')
  and not exists (select 1 from ipotesi h where h.esito_id = lx('it/carne') and h.provenienza = 'wikizionario'),
  'dove i due Wiktionary concordano (carne < caro), l''etimologia di Wiktionary cita anche il Wikizionario');
select pg_temp.verifica(
  (select h.stato = 'alternativa' and h.confidenza = 2
          and (select x.etimo_id from relazione x where x.ipotesi_id = h.id) = lx('la/illi')
     from ipotesi h where h.esito_id = lx('it/loro') and h.provenienza = 'wikizionario')
  and (select h.provenienza from ipotesi h where h.esito_id = lx('it/loro') and h.stato = 'accolta') = 'wiktionary'
  and not exists (select 1 from ipotesi h where h.esito_id = lx('it/disastro') and h.provenienza = 'wikizionario'),
  'dove discordano, il Wikizionario entra come alternativa con certezza 2 (loro < illi); mai sulle voci della redazione (disastro)');
create temp table ed_prima as select id, xmin::text as v from ipotesi where provenienza in ('perseus', 'wikizionario');
create temp table rim_prima as select id, xmin::text as v from rimando where nota = 'concorda con Wiktionary';
select pg_temp.verifica(
  (select (r->>'etimologie_nuove')::int + (r->>'etimologie_tolte')::int from (select importa_etimi_dizionari() as r) x) = 0
  and not exists (select 1 from ipotesi h join ed_prima p on p.id = h.id where h.xmin::text <> p.v)
  and (select count(*) from rimando m join rim_prima p on p.id = m.id and p.v = m.xmin::text)
      = (select count(*) from rimando where nota = 'concorda con Wiktionary'),
  'un nuovo import delle etimologie dei dizionari non riscrive niente, nemmeno i rimandi dei due Wiktionary');
do $$
begin
  insert into ipotesi (esito_id, etichetta, stato, confidenza, origine, provenienza, stato_editoriale, id_esterno)
    values (lx('la/moveo'), 'Wiktionary', 'alternativa', 3, 'etimo', 'wiktionary', 'importato', 'prova:moveo#wikt');
  insert into stg_ipotesi (chiave, esito, etichetta, stato, confidenza, origine)
    values ('prova:moveo#wikt', 'prova:moveo', 'Wiktionary', 'accolta', 3, 'etimo');
  perform importa_etimi_dizionari();
  perform pg_temp.verifica(
    (select stato from ipotesi where id_esterno = 'prova:moveo#wikt') = 'accolta'
    and not exists (select 1 from ipotesi where esito_id = lx('la/moveo') and provenienza = 'perseus'),
    'quando Wiktionary dà un''etimologia, l''analisi della forma lascia il posto e quella di Wiktionary diventa accolta');
  raise exception using errcode = 'P0098', message = 'annulla';
exception when sqlstate 'P0098' then null;
end $$;
do $$
declare v_h bigint;
begin
  insert into lessema (lingua, lemma, provenienza, stato_editoriale, id_esterno) values
    ('fr', 'provasolo', 'wiktionary', 'importato', 'enwikt:fr:provasolo'),
    ('fr', 'provadiverso', 'wiktionary', 'importato', 'enwikt:fr:provadiverso'),
    ('fr', 'provauguale', 'wiktionary', 'importato', 'enwikt:fr:provauguale');
  -- due voci con un'etimologia di Wiktionary (< illi), una senza
  for v_h in select id from lessema where slug in ('fr/provadiverso', 'fr/provauguale') loop
    with h as (insert into ipotesi (esito_id, etichetta, provenienza, stato_editoriale)
               values (v_h, 'Wiktionary', 'wiktionary', 'importato') returning id)
    insert into relazione (ipotesi_id, esito_id, etimo_id, tipo, provenienza, stato_editoriale)
      select id, v_h, lx('la/illi'), 'generico', 'wiktionary', 'importato' from h;
  end loop;
  insert into stg_etimo_dizionario values
    ('wiktionnaire:fr:provasolo', 'fr', 'provasolo', 1, 'la', 'illi', 'generico', null, 'Wiktionnaire'),
    ('wiktionnaire:fr:provadiverso', 'fr', 'provadiverso', 1, 'la', 'moveo', 'generico', null, 'Wiktionnaire-discorda'),
    ('wiktionnaire:fr:provauguale', 'fr', 'provauguale', 1, 'la', 'illi', 'generico', null, 'Wiktionnaire-concorda');
  perform importa_etimi_dizionari();
  perform pg_temp.verifica(
    (select h.etichetta = 'Wiktionnaire' and h.stato = 'accolta' and h.confidenza = 3
            and exists (select 1 from rimando m join opera o on o.id = m.opera_id where m.ipotesi_id = h.id and o.sigla = 'Wiktionnaire')
       from ipotesi h where h.esito_id = (select id from lessema where slug = 'fr/provasolo') and h.provenienza = 'wiktionnaire')
    and (select h.stato = 'alternativa' and h.confidenza = 2
           from ipotesi h where h.esito_id = (select id from lessema where slug = 'fr/provadiverso') and h.provenienza = 'wiktionnaire')
    and exists (select 1 from rimando m join opera o on o.id = m.opera_id join ipotesi h on h.id = m.ipotesi_id
                 where h.esito_id = (select id from lessema where slug = 'fr/provauguale') and h.provenienza = 'wiktionary'
                   and o.sigla = 'Wiktionnaire' and m.nota = 'concorda con Wiktionary')
    and not exists (select 1 from ipotesi h where h.esito_id = (select id from lessema where slug = 'fr/provauguale') and h.provenienza = 'wiktionnaire'),
    'il Wiktionnaire fa per il francese quello che il Wikizionario fa per l''italiano: etimologia dove manca, alternativa dove discorda, rimando dove concorda');
  raise exception using errcode = 'P0098', message = 'annulla';
exception when sqlstate 'P0098' then null;
end $$;

\echo '— lingue: famiglia, ramo, antenato e nome da Wiktionary'
do $$
begin
  insert into lingua (codice, nome, sigla) values ('eu', 'Basque', 'eu'), ('ca', 'Catalan', 'ca'), ('xx-prova', 'calque of Prova', 'xx')
  on conflict do nothing;
  truncate stg_lingua_wikt, stg_famiglia_wikt;
  insert into stg_famiglia_wikt values ('euq', 'Vasconic', ''), ('ine', 'Indo-European', ''), ('itc', 'Italic', 'ine'),
    ('roa', 'Romance', 'itc');
  insert into stg_lingua_wikt values ('eu', 'Basque', 'euq', '', '', '', 'Q8752', 'basco'),
    ('ca', 'Catalan', 'roa', 'roa-oca', '', '', 'Q7026', 'catalano'), ('roa-oca', 'Old Catalan', '', '', 'la', 'etimologica', '', ''),
    ('xx-prova', 'Prova', 'euq', '', '', '', '', '');
  perform importa_lingue_wiktionary();
  perform pg_temp.verifica(
    (select famiglia = 'vasconica' and nome = 'basco' from lingua where codice = 'eu')
    and (select famiglia = 'indoeuropea' and ramo = 'italica' and antenato = 'la' from lingua where codice = 'ca')
    and (select nome = 'Prova' from lingua where codice = 'xx-prova')
    and (select famiglia from lingua where codice = 'la') = 'indoeuropea',
    'le lingue senza famiglia la prendono da Wiktionary (basco: vasconica; catalano: italica, dal latino attraverso il catalano antico), i nomi letti male si correggono, quelle già classificate non cambiano');
  raise exception using errcode = 'P0098', message = 'annulla';
exception when sqlstate 'P0098' then null;
end $$;
truncate stg_lingua_wikt, stg_famiglia_wikt;

\echo '— lingue: i nomi che Wikidata dà a un''altra lingua'
do $$
begin
  insert into lingua (codice, nome, sigla) values ('zle-mru', 'Middle Russian', 'zle-mru'), ('zlw-ocs', 'Old Czech', 'zlw-ocs'),
    ('rsk', 'borrowed from Pannonian Rusyn', 'rsk'), ('rue', 'rusino', 'rue')
  on conflict (codice) do update set nome = excluded.nome;
  truncate stg_lingua_wikt, stg_famiglia_wikt;
  insert into stg_lingua_wikt values ('zle-mru', 'Middle Russian', '', '', '', '', 'Q35228', 'antica lingua slava orientale'),
    ('zlw-ocs', 'Old Czech', 'zlw', '', '', '', 'Q593096', 'storia della lingua ceca'),
    ('rsk', 'Pannonian Rusyn', 'zlw', '', '', '', 'Q35660', ''), ('rue', 'Carpathian Rusyn', 'zle', '', '', '', 'Q26245', 'ruteno');
  perform importa_lingue_wiktionary();
  perform pg_temp.verifica(
    (select nome = 'russo medio' from lingua where codice = 'zle-mru')
    and (select nome = 'ceco antico' from lingua where codice = 'zlw-ocs')
    and (select nome = 'ruteno pannonico' from lingua where codice = 'rsk')
    and (select nome = 'rusino' from lingua where codice = 'rue'),
    'il russo medio non si chiama come l''antico slavo orientale, né il ceco antico «storia della lingua ceca»; un nome scritto a mano non cambia');
  raise exception using errcode = 'P0098', message = 'annulla';
exception when sqlstate 'P0098' then null;
end $$;
truncate stg_lingua_wikt, stg_famiglia_wikt;

\echo '— aree di significato delle radici'
do $$
declare v_l bigint := (select id from lessema where ricostruito and id_esterno is not null order by id limit 1);
        v_k text := (select id_esterno from lessema where id = v_l);
        v_primo boolean;
        v_secondo boolean;
begin
  truncate stg_area_radice;
  insert into stg_area_radice values (v_k, 'x', 'movimento', '', 'claude-prova'), ('chiave:che:non:esiste', 'x', 'corpo', '', 'claude-prova');
  perform importa_aree();
  perform pg_temp.verifica((select area = 'movimento' and provenienza = 'claude' from area_radice where lessema_id = v_l),
    'le aree di Claude entrano per la radice giusta');
  update area_radice set area = 'corpo', provenienza = 'redazione' where lessema_id = v_l;
  update stg_area_radice set area = 'parola';
  perform importa_aree();
  perform pg_temp.verifica((select area = 'corpo' and provenienza = 'redazione' from area_radice where lessema_id = v_l),
    'l''area scelta dalla redazione non cambia con un nuovo import');
  update area_radice set area = 'movimento', provenienza = 'claude' where lessema_id = v_l;
  v_primo := imposta_area_radice(v_l, 'movimento');
  v_secondo := imposta_area_radice(v_l, 'movimento');
  perform pg_temp.verifica(v_primo and not v_secondo
    and (select provenienza = 'redazione' and modello is null from area_radice where lessema_id = v_l)
    and exists (select 1 from storico where tabella = 'area_radice' and record_id = v_l and operazione = 'U'
                   and prima->>'provenienza' = 'claude' and dopo->>'area' = 'movimento'),
    'la redazione conferma l''area di Claude: diventa sua, con la riga prima e dopo nello storico, e confermarla di nuovo non scrive niente');
  raise exception using errcode = 'P0098', message = 'annulla';
exception when sqlstate 'P0098' then null;
end $$;
truncate stg_area_radice;

\echo '— collaudo dell’import completato'
