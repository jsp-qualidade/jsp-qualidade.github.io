-- =====================================================================
-- 16 · Limite de 256 KB por registro (medição de 04/12/2026)
-- A coluna "dados" de cada tabela é um JSON livre. Sem limite, qualquer usuário com
-- conta (até o Inspetor) podia gravar um registro de vários megabytes e encher o
-- plano gratuito (500 MB) com poucas gravações, travando o sistema para todos.
-- Medido em uso real e no pior caso construído: uma inspeção enorme (todos os
-- defeitos, textos longos, 50 comutações) tem 37,8 KB; a maior árvore de falha, 12 KB;
-- um lote extremo inteiro (26 linhas) soma cerca de 223 KB. Nenhum registro único
-- chega perto de 256 KB, então o limite não atrapalha o uso normal.
-- Passando do limite, o banco recusa a gravação com o código 54000
-- (program_limit_exceeded); a tela avisa e não tenta enviar de novo.
-- Só vale para o papel "authenticated" (quem usa o sistema): restauração de backup
-- e manutenção pelo painel não são afetadas.
-- Rodar depois do script 15.
-- =====================================================================

create or replace function private.limita_tamanho()
 returns trigger language plpgsql security invoker set search_path to ''
as $$
begin
  if current_user = 'authenticated' and octet_length(new.dados::text) > 262144 then
    raise exception 'Registro grande demais (limite de 256 KB)' using errcode = '54000';
  end if;
  return new;
end $$;

do $$
declare t text;
begin
  foreach t in array array['produtos','maquinas','inspecoes','investigacoes','causas','falhas','pesagens'] loop
    execute format('drop trigger if exists %1$s_tamanho on public.%1$I', t);
    execute format('create trigger %1$s_tamanho before insert or update on public.%1$I for each row execute function private.limita_tamanho()', t);
  end loop;
end $$;
