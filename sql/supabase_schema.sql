-- INOVA-RAG: esquema no Supabase (PostgreSQL).
-- O Supabase é um ESPELHO do banco local (db/inova.sqlite): quem escreve é só o programa
-- src/s10_publicar_supabase.py, com a senha do banco (papel "postgres", que ignora as regras RLS).
-- O grupo só LÊ (políticas de SELECT mais abaixo).
-- Idempotente: pode rodar de novo sem apagar dados.

-- ---------------------------------------------------------------- extensões
create extension if not exists vector   with schema extensions;   -- vetores (embeddings) e busca por semelhança
create extension if not exists unaccent with schema extensions;   -- ignorar acentos na busca por palavras

-- "unaccent" não é imutável, e por isso não pode ser usada em coluna gerada nem em índice.
-- Este envoltório (padrão conhecido do PostgreSQL) resolve.
create or replace function public.sem_acento(t text) returns text
language sql immutable parallel safe
set search_path = ''
as $$ select extensions.unaccent('extensions.unaccent'::regdictionary, t) $$;

-- ---------------------------------------------------------------- tabelas
create table if not exists public.patentes (
    pedido           text primary key,              -- número do pedido normalizado (BR1020200130811)
    titulo           text,
    data_deposito    date,
    data_concessao   date,                          -- virá da RPI (etapa 8), nunca de LLM
    titulares        text,
    ipc              text,
    link             text,
    em_lista_semente boolean not null default true,
    sha256           text
);

create table if not exists public.secoes (
    id        bigint primary key,
    pedido    text not null references public.patentes(pedido) on delete cascade,
    tipo      text not null check (tipo in ('resumo', 'descritivo', 'reivindicacoes')),
    texto     text not null,
    conversor text,
    unique (pedido, tipo)
);

create table if not exists public.reivindicacoes (
    id           bigint primary key,
    pedido       text not null references public.patentes(pedido) on delete cascade,
    numero       integer not null,
    texto        text not null,
    independente boolean not null,
    conversor    text,
    unique (pedido, numero)
);

create table if not exists public.chunks (
    id                   bigint primary key,
    pedido               text not null references public.patentes(pedido) on delete cascade,
    secao                text not null check (secao in ('resumo', 'descritivo', 'reivindicacoes')),
    reivindicacao_numero integer,
    ordem                integer not null,
    texto                text not null,
    cabecalho            text not null,
    n_palavras           integer not null,
    parametros           text,                      -- ex.: p300_s50 (palavras por trecho, sobreposição)
    -- Busca por palavras em português: radicaliza ("sensores" acha "sensor") e ignora acentos.
    -- O cabeçalho (título, seção) pesa mais que o texto, como no SQLite (peso 2).
    fts tsvector generated always as (
        setweight(to_tsvector('portuguese', public.sem_acento(cabecalho)), 'A') ||
        setweight(to_tsvector('portuguese', public.sem_acento(texto)),     'B')
    ) stored,
    unique (pedido, ordem)
);
create index if not exists chunks_fts_idx    on public.chunks using gin (fts);
create index if not exists chunks_pedido_idx on public.chunks (pedido);

-- Um vetor de 1024 números por trecho e por modelo. A coluna é fixa em 1024 (BGE-M3);
-- um modelo com outro tamanho (ex.: Gemini) precisará de outra tabela ou coluna.
create table if not exists public.embeddings (
    chunk_id   bigint not null references public.chunks(id) on delete cascade,
    modelo     text not null,
    dim        integer not null,
    vetor      extensions.vector(1024) not null,
    texto_hash text not null,
    primary key (chunk_id, modelo)
);
create index if not exists embeddings_hnsw_idx
    on public.embeddings using hnsw (vetor extensions.vector_cosine_ops);

create table if not exists public.falhas (          -- fila de revisão manual
    id     bigint primary key,
    pedido text not null,
    etapa  text not null,
    erro   text not null,
    data   timestamptz
);

-- ---------------------------------------------------------------- privilégios
-- Por padrão o Supabase dá ao papel "anon" (chave pública) e ao "authenticated" TODOS os privilégios,
-- inclusive TRUNCATE, que as regras de linha (RLS) não alcançam. Tiramos tudo que escreve: sobra só SELECT.
revoke insert, update, delete, truncate, references, trigger
    on public.patentes, public.secoes, public.reivindicacoes, public.chunks, public.embeddings, public.falhas
    from anon, authenticated;

-- ---------------------------------------------------------------- segurança (RLS)
-- Sem RLS, o Supabase deixaria qualquer pessoa com a chave pública ESCREVER nas tabelas.
-- Com RLS ligado e só política de SELECT: o grupo lê, ninguém escreve pela API.
-- Os dados são documentos públicos de patente; se preferirem exigir login, troque
-- "anon, authenticated" por "authenticated" (e convide os colegas em Authentication).
do $$
declare t text;
begin
    foreach t in array array['patentes', 'secoes', 'reivindicacoes', 'chunks', 'embeddings', 'falhas'] loop
        execute format('alter table public.%I enable row level security', t);
        execute format('drop policy if exists "leitura para o grupo" on public.%I', t);
        execute format('create policy "leitura para o grupo" on public.%I for select to anon, authenticated using (true)', t);
    end loop;
end $$;
