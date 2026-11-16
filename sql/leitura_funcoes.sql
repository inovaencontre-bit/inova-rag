-- INOVA-RAG: funções de LEITURA para os notebooks do Colab (chave pública "anon").
-- Só consultam; não escrevem nada. Rodar depois do supabase_schema.sql (idempotente).
-- Onde rodar: Supabase -> SQL Editor -> colar este arquivo -> Run.
--
-- Por que existem: a API REST sozinha lê tabelas, mas não ordena por relevância (palavras) nem calcula
-- semelhança entre vetores. Estas funções fazem isso no servidor, usando os índices (GIN e HNSW).

-- ---------------------------------------------------------------- busca por palavras
-- Recebe os termos JÁ separados e sem palavras comuns (o notebook faz isso), junta com OR e ordena por relevância.
-- Radicaliza e ignora acentos, igual ao índice chunks.fts. Cabeçalho (peso A) vale mais que o texto (peso B).
create or replace function public.buscar_palavras(termos text[], k integer default 60)
returns table (chunk_id bigint, nota real)
language sql stable
set search_path = public, extensions
as $$
    with q as (
        select to_tsquery('portuguese', string_agg(public.sem_acento(t), ' | ')) as tsq
        from unnest(termos) as t
        where t ~ '^\w+$'                                   -- só palavras simples: nada de operadores da consulta
    )
    select c.id, ts_rank(c.fts, q.tsq)::real
    from public.chunks c, q
    where c.fts @@ q.tsq
    order by 2 desc
    limit least(greatest(k, 1), 200)
$$;

-- ---------------------------------------------------------------- busca por significado
-- Recebe o vetor da pergunta (1024 números, calculado no notebook com o mesmo modelo dos trechos).
-- nota = semelhança de cosseno (1 = idêntico). O modelo é escolhido pelo nome guardado em embeddings.modelo.
create or replace function public.buscar_vetor(consulta extensions.vector(1024), k integer default 60,
                                                p_modelo text default 'bge-m3')
returns table (chunk_id bigint, nota real)
language sql stable
set search_path = public, extensions
as $$
    select e.chunk_id, (1 - (e.vetor <=> consulta))::real
    from public.embeddings e
    where e.modelo = p_modelo
    order by e.vetor <=> consulta
    limit least(greatest(k, 1), 200)
$$;

-- Só quem pode ler as tabelas executa (as funções NÃO ignoram o RLS: são "security invoker", o padrão).
revoke all on function public.buscar_palavras(text[], integer) from public;
revoke all on function public.buscar_vetor(extensions.vector, integer, text) from public;
grant execute on function public.buscar_palavras(text[], integer) to anon, authenticated;
grant execute on function public.buscar_vetor(extensions.vector, integer, text) to anon, authenticated;
