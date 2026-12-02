-- =====================================================================
-- 15 · updatedAt no futuro não trava mais o registro (teste de invasão de 02/12/2026)
-- O script 14 impedia gravar uma versão mais antiga por cima de uma mais nova, mas não
-- limitava o quanto um updatedAt podia estar no futuro. Um Inspetor (o perfil de menos
-- acesso) conseguia gravar um updatedAt enorme (até 15 dígitos) num lote e, a partir
-- daí, nenhuma gravação legítima passava mais — nem a do Gestor ou do Administrador —
-- porque o updatedAt real deles (baseado no relógio de agora) sempre ficava menor que
-- o valor envenenado. A tela não mostrava erro nenhum: a gravação só era silenciosamente
-- ignorada pelo gatilho. Confirmado com um teste que grava, envenena e tenta corrigir.
-- Agora um updatedAt maior que "agora + 2 minutos" (tolerância para o relógio do
-- aparelho estar um pouco adiantado) é cortado para esse limite antes de ser guardado.
-- O dano que sobra é pequeno e se resolve sozinho: no máximo 2 minutos de gravações
-- recusadas num lote, e quem já baixou a versão nova segue de onde ela parou.
-- Rodar depois do script 14.
-- =====================================================================

create or replace function private.protege_versao()
 returns trigger language plpgsql security invoker set search_path to ''
as $$
declare vn bigint := 0; vo bigint := 0; teto bigint;
begin
  if current_user <> 'authenticated' then return new; end if;
  if jsonb_typeof(new.dados) is distinct from 'object' then
    raise exception 'O conteúdo do registro precisa ser um objeto';
  end if;
  teto := (extract(epoch from clock_timestamp())*1000)::bigint + 120000; -- agora + 2 min
  if new.dados ->> 'updatedAt' ~ '^[0-9]{1,15}$' then
    vn := (new.dados ->> 'updatedAt')::bigint;
    if vn > teto then vn := teto; new.dados := new.dados || jsonb_build_object('updatedAt', vn); end if;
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
  if old.dados ->> 'updatedAt' ~ '^[0-9]{1,15}$' then vo := (old.dados ->> 'updatedAt')::bigint; end if;
  if not old.excluido and vn < vo then return null; end if;
  return new;
end $$;
