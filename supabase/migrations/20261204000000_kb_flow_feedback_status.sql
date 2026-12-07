-- État de traitement des avis par KB-Flow. La clé de service n8n contourne la RLS ;
-- les utilisateurs de l'application gardent uniquement leurs politiques existantes.
alter table public.chat_feedback
  add column kb_flow_status text not null default 'pending'
    check (kb_flow_status in ('pending', 'deferred', 'out_of_scope', 'candidate', 'needs_review', 'approved', 'rejected', 'integrated', 'error')),
  add column kb_flow_batch_id uuid,
  add column kb_flow_processed_at timestamptz,
  add column kb_flow_note text;

create index chat_feedback_kb_flow_pending
  on public.chat_feedback (created_at)
  where rating = -1 and kb_flow_status = 'pending';

create table public.kb_flow_batches (
  id uuid primary key default gen_random_uuid(),
  feedback_ids uuid[] not null,
  status text not null default 'pending_review'
    check (status in ('pending_review', 'awaiting_edit', 'approved', 'rejected', 'pr_open', 'integrated', 'error')),
  draft jsonb not null,
  review_note text,
  telegram_message_id bigint,
  telegram_edit_prompt_id bigint,
  reviewer_telegram_id text,
  github_pr_url text,
  score_before double precision,
  score_after double precision,
  created_at timestamptz not null default now(),
  reviewed_at timestamptz,
  updated_at timestamptz not null default now()
);

alter table public.kb_flow_batches enable row level security;
