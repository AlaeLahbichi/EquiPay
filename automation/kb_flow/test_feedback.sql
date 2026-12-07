-- Avis 👎 fictifs pour tester KB-Flow de bout en bout.
-- À lancer à la main dans l'éditeur SQL de Supabase (rôle postgres), puis déclencher n8n.
-- Chaque avis est marqué « [test KB-Flow] » dans `comment` : voir test_feedback_cleanup.sql.
--
-- Résultat attendu (vérifié avec le classifieur et la recherche réels, sans le modèle de langue) :
--   A. Récap des dettes par e-mail (4) → 1 groupe ; fonction absente de la doc : le brouillon doit le dire
--                                        ou sortir en needs_review, jamais inventer la fonction.
--   B. Pourboire (4)                   → 3 regroupés + 1 reporté (« partager le pourboire » trop éloigné).
--   C. Archiver une activité (3)       → 1 groupe ; sujet déjà connu : needs_review possible
--                                        (« identifiant proche d'un sujet existant »).
--   D. Questions isolées (2)           → deferred (moins de 3 avis similaires).
--   E. Hors sujet (3)                  → out_of_scope, aucune proposition.
--   F. Export Excel (3)                → classées hors sujet par le routeur (limite connue) : out_of_scope.

do $$
declare
  -- Remplace par l'e-mail d'un compte existant (l'avis doit appartenir à un profil).
  test_email constant text := 'alaegtav2004@gmail.com';
  uid uuid;
begin
  select u.id into uid
  from auth.users u join public.profiles p on p.id = u.id
  where u.email = test_email;
  if uid is null then
    raise exception 'Aucun profil pour %, modifie test_email en haut du script', test_email;
  end if;

  insert into public.chat_feedback (user_id, question, answer, rating, comment, created_at)
  select uid, q, a, -1, '[test KB-Flow] ' || c, now() - (row_number() over () * interval '7 minutes')
  from (values
    -- A. Récap des dettes par e-mail
    ('Comment envoyer le récapitulatif des dettes par e-mail ?',
     'Je ne suis pas sûr. Contacte le support.', 'groupe A'),
    ('Comment envoyer le récap des dettes par mail aux participants ?',
     'Ouvre l''onglet Soldes.', 'groupe A'),
    ('Je veux envoyer le récapitulatif des dettes par e-mail',
     'Je ne suis pas sûr. Contacte le support.', 'groupe A'),
    ('Peut-on envoyer par e-mail le récapitulatif des dettes ?',
     'Partage le code de l''activité.', 'groupe A'),

    -- B. Pourboire au restaurant
    ('Comment ajouter le pourboire du restaurant à une dépense ?',
     'Ajoute une dépense avec le montant total.', 'groupe B'),
    ('Comment partager le pourboire entre les participants ?',
     'Je ne suis pas sûr. Contacte le support.', 'groupe B'),
    ('Où mettre le pourboire quand on paie l''addition du restaurant ?',
     'Je ne suis pas sûr. Contacte le support.', 'groupe B'),
    ('Comment inclure un pourboire dans la dépense du restaurant ?',
     'Ajoute une nouvelle dépense.', 'groupe B'),

    -- C. Archiver une activité (sujet déjà dans la base)
    ('Comment archiver une activité ?',
     'Je ne suis pas sûr. Contacte le support.', 'groupe C'),
    ('Comment archiver cette activité ?',
     'Tu peux supprimer l''activité.', 'groupe C'),
    ('Où archiver une activité ?',
     'Je ne suis pas sûr. Contacte le support.', 'groupe C'),

    -- D. Questions isolées
    ('Est-ce que l''app marche sur Apple Watch ?',
     'Je ne suis pas sûr. Contacte le support.', 'isolée'),
    ('Comment changer l''ordre des participants dans la liste ?',
     'Ouvre les paramètres.', 'isolée'),

    -- E. Hors sujet
    ('Quel temps fera-t-il à Marrakech demain ?',
     'Je ne peux répondre qu''aux questions sur EquiPay.', 'hors sujet'),
    ('Donne-moi une recette de tajine au poulet',
     'Je ne peux répondre qu''aux questions sur EquiPay.', 'hors sujet'),
    ('Écris-moi un poème sur la mer',
     'Je ne peux répondre qu''aux questions sur EquiPay.', 'hors sujet'),

    -- F. Export Excel (limite connue du routeur)
    ('Comment exporter mes dépenses en Excel ?',
     'Je ne peux répondre qu''aux questions sur EquiPay.', 'groupe F'),
    ('Je veux exporter mes dépenses en Excel',
     'Je ne peux répondre qu''aux questions sur EquiPay.', 'groupe F'),
    ('Est-ce que je peux exporter mes dépenses en Excel ?',
     'Je ne peux répondre qu''aux questions sur EquiPay.', 'groupe F')
  ) as t(q, a, c);

  raise notice '19 avis de test ajoutés pour %', test_email;
end $$;
