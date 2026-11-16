-- INOVA-RAG: tabela dos resumos em linguagem simples (etapa 6). Idempotente; não mexe nos dados existentes.
-- Rodar depois de supabase_schema.sql e migracao_pipeline.sql.
-- Onde rodar: Supabase -> SQL Editor -> colar -> Run.

create table if not exists public.resumos (
    pedido        text primary key references public.patentes(pedido) on delete cascade,
    texto         text not null,
    modelo        text not null,                  -- qual LLM escreveu (ex.: claude-haiku-5-5); "falso" = texto de teste
    versao_prompt text not null,                  -- muda quando o prompt muda: permite regerar só os antigos
    entrada_hash  text not null,                  -- hash do que o LLM leu (resumo + 1a reivindicação)
    revisado      boolean not null default false, -- true = a InovaUFRJ conferiu este resumo
    data          timestamptz not null default now()
);

-- Mesma segurança das outras tabelas: o grupo lê, ninguém escreve pela chave pública.
revoke insert, update, delete, truncate, references, trigger on public.resumos from anon, authenticated;
alter table public.resumos enable row level security;
drop policy if exists "leitura para o grupo" on public.resumos;
create policy "leitura para o grupo" on public.resumos for select to anon, authenticated using (true);
