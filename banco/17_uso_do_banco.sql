-- =====================================================================
-- 17 · Tamanho do banco para o Administrador (aviso de 70% e 90% do plano)
-- O plano gratuito do Supabase tem 500 MB. A função devolve o tamanho atual do banco
-- em bytes, só para o Administrador (para os demais devolve nulo). O sistema mostra o
-- número em "Dados e configuração" e avisa no Painel quando passa de 70% e de 90%.
-- O limite de 500 MB fica no index.html (constante BANCO_LIMITE_MB): ao trocar de plano,
-- mude lá.
-- Rodar depois do script 16.
-- =====================================================================

create or replace function public.uso_do_banco()
 returns bigint language sql stable security invoker set search_path = ''
as $$
  select case when (select private.e_admin()) then pg_catalog.pg_database_size(pg_catalog.current_database()) end;
$$;
revoke all on function public.uso_do_banco() from public, anon;
grant execute on function public.uso_do_banco() to authenticated;
