-- INOVA-RAG: bucket PRIVADO de PDFs no Supabase Storage. Idempotente.
-- Pastas dentro do bucket (mesma ideia das pastas locais data/pdf_*):
--   nao_lido/        caixa de entrada: solte aqui o PDF novo
--   lido/            PDFs já registrados no banco (tabela patentes)
--   erro/<tipo>/     PDFs com problema (sem_titulo, pdf_sem_texto, ja_registrado, ...)
--
-- Privado de propósito: não há NENHUMA política em storage.objects, então só a chave de escrita
-- (Secret key / service_role) lê e grava. A chave pública (anon) não enxerga os arquivos.
-- Só aceita PDF e até 50 MB por arquivo. Plano gratuito do Supabase: 1 GB no total.
insert into storage.buckets (id, name, public, file_size_limit, allowed_mime_types)
values ('pdfs', 'pdfs', false, 52428800, array['application/pdf'])
on conflict (id) do nothing;
