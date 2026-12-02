-- =====================================================================
-- 14 · Versão e exclusão decididas pelo banco (revisão de 02/12/2026)
-- O sistema compara versões no aparelho (select e depois upsert), e entre os dois
-- passos outro aparelho pode gravar. Este script faz a regra valer no banco:
-- 1. Quem acessa pela API (perfil authenticated) não consegue gravar uma versão
--    mais antiga (dados.updatedAt menor) por cima de uma mais nova. A gravação é
--    ignorada sem erro; o aparelho baixa a versão do banco na próxima sincronização.
-- 2. Registro excluído só volta pela mão de Gestor ou Administrador (restaurar).
-- 3. Só Gestor e Administrador excluem um lote que já tem a aprovação da atenuada.
-- 4. A proteção da aprovação da atenuada rejeita "dados" que não seja objeto.
-- 5. A proteção do administrador compara e-mails sem diferenciar maiúsculas.
-- 6. Tabelas criadas no futuro não nascem com TRUNCATE, REFERENCES e TRIGGER para authenticated.
-- Vale só para a API: o SQL Editor, a restauração de backup e o service role não são afetados.
-- Rodar depois do script 13.
-- =====================================================================

create or replace function private.protege_versao()
 returns trigger language plpgsql security invoker set search_path to ''
as $$
declare vn bigint := 0; vo bigint := 0;
begin
  if current_user <> 'authenticated' then return new; end if;
  if jsonb_typeof(new.dados) is distinct from 'object' then
    raise exception 'O conteúdo do registro precisa ser um objeto';
  end if;
  -- excluir é sempre permitido, menos o lote com a aprovação da atenuada (só Gestor e Administrador)
  if new.excluido then
    if tg_table_name = 'inspecoes' and not old.excluido and old.dados ? 'comutacao' and not (select private.e_gestor()) then
      return null;
    end if;
    return new;
  end if;
  -- registro excluído só volta por Gestor ou Administrador
  if old.excluido and not (select private.e_gestor()) then return null; end if;
  if new.dados ->> 'updatedAt' ~ '^[0-9]{1,15}$' then vn := (new.dados ->> 'updatedAt')::bigint; end if;
  if old.dados ->> 'updatedAt' ~ '^[0-9]{1,15}$' then vo := (old.dados ->> 'updatedAt')::bigint; end if;
  if not old.excluido and vn < vo then return null; end if;
  return new;
end $$;

do $$
declare t text;
begin
  foreach t in array array['produtos','maquinas','inspecoes','investigacoes','causas','falhas','pesagens'] loop
    execute format('drop trigger if exists %1$s_versao on public.%1$I', t);
    execute format('create trigger %1$s_versao before update on public.%1$I for each row execute function private.protege_versao()', t);
  end loop;
end $$;

-- 4 ---------------------------------------------------------------
create or replace function private.protege_decisao_lote()
 returns trigger language plpgsql security invoker set search_path to ''
as $$
begin
  if current_user = 'authenticated' and not (select private.e_gestor()) then
    if jsonb_typeof(new.dados) is distinct from 'object' then
      raise exception 'O conteúdo do registro precisa ser um objeto';
    end if;
    new.dados := new.dados - 'comutacao' - 'comutacaoHist';
    if tg_op = 'UPDATE' then
      if old.dados ? 'comutacao' then new.dados := new.dados || jsonb_build_object('comutacao', old.dados -> 'comutacao'); end if;
      if old.dados ? 'comutacaoHist' then new.dados := new.dados || jsonb_build_object('comutacaoHist', old.dados -> 'comutacaoHist'); end if;
    end if;
  end if;
  return new;
end $$;

-- 5 ---------------------------------------------------------------
create or replace function private.protege_proprio_admin()
 returns trigger language plpgsql security definer set search_path to ''
as $$
declare eu text := lower(coalesce((select auth.jwt()) ->> 'email', ''));
begin
  if tg_op = 'DELETE' then
    if lower(old.email) = eu and old.papel = 'admin' then
      raise exception 'Você não pode remover o seu próprio acesso de administrador';
    end if;
    return old;
  end if;
  if lower(old.email) = eu and old.papel = 'admin'
     and (new.papel is distinct from 'admin' or new.ativo is not true or lower(new.email) is distinct from lower(old.email)) then
    raise exception 'Você não pode tirar o seu próprio acesso de administrador';
  end if;
  return new;
end $$;

-- 6 ---------------------------------------------------------------
alter default privileges for role postgres in schema public revoke truncate, references, trigger on tables from authenticated;
