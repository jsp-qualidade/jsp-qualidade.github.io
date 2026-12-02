-- =====================================================================
-- 13 · Proteções extras (auditoria de 01/12/2026)
-- 1. O administrador não consegue apagar a própria linha de colaboradores
--    (antes só a alteração era barrada; com a tabela vazia, qualquer conta
--    confirmada viraria administradora pelo primeiro acesso).
-- 2. Só Gestor e Administrador alteram a aprovação da inspeção atenuada
--    (campos comutacao e comutacaoHist do lote). Para o Inspetor, o banco
--    mantém o valor que já estava gravado, mesmo que o aparelho dele envie
--    uma cópia antiga do lote.
-- 3. O perfil authenticated perde privilégios que o sistema não usa
--    (apagar linhas das tabelas de dados, TRUNCATE, REFERENCES, TRIGGER).
--    A exclusão no sistema é sempre lógica (coluna excluido).
-- Rodar no SQL Editor do Supabase, depois dos scripts 01 a 12.
-- =====================================================================

-- 1 ---------------------------------------------------------------
create or replace function private.protege_proprio_admin()
 returns trigger language plpgsql security definer set search_path to ''
as $$
begin
  if tg_op = 'DELETE' then
    if old.email = lower((select auth.jwt()) ->> 'email') and old.papel = 'admin' then
      raise exception 'Você não pode remover o seu próprio acesso de administrador';
    end if;
    return old;
  end if;
  if old.email = lower((select auth.jwt()) ->> 'email') and old.papel = 'admin'
     and (new.papel <> 'admin' or not new.ativo or new.email <> old.email) then
    raise exception 'Você não pode tirar o seu próprio acesso de administrador';
  end if;
  return new;
end $$;
drop trigger if exists protege_proprio_admin on public.colaboradores;
create trigger protege_proprio_admin before update or delete on public.colaboradores
  for each row execute function private.protege_proprio_admin();

-- 2 ---------------------------------------------------------------
create or replace function private.protege_decisao_lote()
 returns trigger language plpgsql security invoker set search_path to ''
as $$
begin
  -- só vale para quem acessa pela API (perfil authenticated); o SQL Editor e a restauração de backup não são afetados
  if current_user = 'authenticated' and not (select private.e_gestor()) then
    new.dados := new.dados - 'comutacao' - 'comutacaoHist';
    if tg_op = 'UPDATE' then
      if old.dados ? 'comutacao' then new.dados := new.dados || jsonb_build_object('comutacao', old.dados -> 'comutacao'); end if;
      if old.dados ? 'comutacaoHist' then new.dados := new.dados || jsonb_build_object('comutacaoHist', old.dados -> 'comutacaoHist'); end if;
    end if;
  end if;
  return new;
end $$;
drop trigger if exists inspecoes_protege on public.inspecoes;
create trigger inspecoes_protege before insert or update on public.inspecoes
  for each row execute function private.protege_decisao_lote();

-- 3 ---------------------------------------------------------------
revoke delete, truncate, references, trigger on
  public.produtos, public.maquinas, public.inspecoes, public.investigacoes,
  public.causas, public.falhas, public.pesagens
  from authenticated;
-- colaboradores: o administrador ainda remove usuários (política "admin remove"), mas sem TRUNCATE nem os demais
revoke truncate, references, trigger on public.colaboradores from authenticated;
