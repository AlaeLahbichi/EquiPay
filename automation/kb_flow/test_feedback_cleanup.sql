-- Supprime les avis fictifs de test_feedback.sql et les lots KB-Flow qui ne contiennent qu'eux.
-- À lancer à la main dans l'éditeur SQL de Supabase. Les pull requests GitHub créées pendant
-- le test restent à fermer à la main.

with test_ids as (
  select id from public.chat_feedback where comment like '[test KB-Flow]%'
)
delete from public.kb_flow_batches b
where b.feedback_ids <@ array(select id from test_ids);

delete from public.chat_feedback where comment like '[test KB-Flow]%';
