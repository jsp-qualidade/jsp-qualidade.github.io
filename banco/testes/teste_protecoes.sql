-- Teste das proteções do script 13_protecoes_extras.sql.
-- Cria três usuários de mentira (inspetor, gestor, administrador) e um lote, tenta as ações
-- proibidas e as permitidas, e termina lançando uma exceção de propósito com o resultado:
-- assim tudo é desfeito e nada fica gravado.
-- Resultado esperado: todos os itens com "ok" e nenhum com "ERRO". Cobre os scripts 13, 14, 15 e 16 (rode os quatro antes).
do $$
declare
  ui uuid := gen_random_uuid(); ug uuid := gen_random_uuid(); ua uuid := gen_random_uuid();
  r text := ''; v jsonb;
begin
  insert into auth.users(id, instance_id, aud, role, email, email_confirmed_at, created_at, updated_at)
  values (ui,'00000000-0000-0000-0000-000000000000','authenticated','authenticated','ti@teste.invalid',now(),now(),now()),
         (ug,'00000000-0000-0000-0000-000000000000','authenticated','authenticated','tg@teste.invalid',now(),now(),now()),
         (ua,'00000000-0000-0000-0000-000000000000','authenticated','authenticated','ta@teste.invalid',now(),now(),now());
  insert into public.colaboradores(email, papel, ativo) values
    ('ti@teste.invalid','inspetor',true), ('tg@teste.invalid','gestor',true), ('ta@teste.invalid','admin',true);

  -- inspetor: não consegue criar lote já com aprovação
  perform set_config('request.jwt.claims', json_build_object('sub',ui,'email','ti@teste.invalid','role','authenticated','aal','aal1')::text, true);
  set local role authenticated;
  insert into public.inspecoes(id, dados) values ('teste_lote', '{"id":"teste_lote","obs":"a","comutacao":{"tipo":"atenuada"}}');
  select dados into v from public.inspecoes where id='teste_lote';
  r := r || case when v ? 'comutacao' then 'inspetor_cria_com_aprovacao=ERRO' else 'inspetor_cria_sem_aprovacao=ok' end;
  reset role;

  -- gestor: grava a aprovação
  perform set_config('request.jwt.claims', json_build_object('sub',ug,'email','tg@teste.invalid','role','authenticated','aal','aal1')::text, true);
  set local role authenticated;
  update public.inspecoes set dados = dados || '{"comutacao":{"tipo":"atenuada"},"comutacaoHist":[{"tipo":"atenuada"}]}' where id='teste_lote';
  select dados into v from public.inspecoes where id='teste_lote';
  r := r || case when v ? 'comutacao' and v ? 'comutacaoHist' then ' | gestor_aprova=ok' else ' | gestor_aprova=ERRO' end;
  reset role;

  -- inspetor com cópia antiga (sem aprovação): a aprovação continua
  perform set_config('request.jwt.claims', json_build_object('sub',ui,'email','ti@teste.invalid','role','authenticated','aal','aal1')::text, true);
  set local role authenticated;
  update public.inspecoes set dados = '{"id":"teste_lote","obs":"editado pelo inspetor"}' where id='teste_lote';
  select dados into v from public.inspecoes where id='teste_lote';
  r := r || case when v ? 'comutacao' and v ? 'comutacaoHist' and v->>'obs'='editado pelo inspetor' then ' | inspetor_nao_apaga_aprovacao=ok' else ' | inspetor_nao_apaga_aprovacao=ERRO' end;
  begin delete from public.inspecoes where id='teste_lote'; r := r || ' | inspetor_apaga_linha=ERRO';
  exception when insufficient_privilege then r := r || ' | inspetor_apaga_linha=bloqueado(ok)'; end;
  reset role;

  -- gestor: consegue voltar ao normal (remover a aprovação)
  perform set_config('request.jwt.claims', json_build_object('sub',ug,'email','tg@teste.invalid','role','authenticated','aal','aal1')::text, true);
  set local role authenticated;
  update public.inspecoes set dados = dados - 'comutacao' where id='teste_lote';
  select dados into v from public.inspecoes where id='teste_lote';
  r := r || case when v ? 'comutacao' then ' | gestor_remove=ERRO' else ' | gestor_remove=ok' end;
  reset role;

  -- script 14: versão mais antiga é ignorada, excluído só volta por gestor, lote aprovado só é excluído por gestor
  insert into public.inspecoes(id, dados) values ('teste_v','{"id":"teste_v","updatedAt":200,"obs":"nova"}'), ('teste_a','{"id":"teste_a","updatedAt":200,"comutacao":{"tipo":"atenuada"}}');
  perform set_config('request.jwt.claims', json_build_object('sub',ui,'email','ti@teste.invalid','role','authenticated','aal','aal1')::text, true);
  set local role authenticated;
  update public.inspecoes set dados = '{"id":"teste_v","updatedAt":100,"obs":"velha"}' where id='teste_v';
  select dados into v from public.inspecoes where id='teste_v';
  r := r || case when v->>'obs'='nova' then ' | versao_antiga_ignorada=ok' else ' | versao_antiga_ignorada=ERRO' end;
  update public.inspecoes set dados = '{"id":"teste_v","updatedAt":300,"obs":"mais nova"}' where id='teste_v';
  select dados into v from public.inspecoes where id='teste_v';
  r := r || case when v->>'obs'='mais nova' then ' | versao_nova_grava=ok' else ' | versao_nova_grava=ERRO' end;
  update public.inspecoes set excluido = true where id='teste_a';
  r := r || case when (select excluido from public.inspecoes where id='teste_a') then ' | inspetor_exclui_lote_aprovado=ERRO' else ' | inspetor_exclui_lote_aprovado=bloqueado(ok)' end;
  update public.inspecoes set excluido = true where id='teste_v';
  update public.inspecoes set excluido = false where id='teste_v';
  r := r || case when (select excluido from public.inspecoes where id='teste_v') then ' | inspetor_restaura=bloqueado(ok)' else ' | inspetor_restaura=ERRO' end;
  begin update public.inspecoes set dados = '[]' where id='teste_a'; r := r || ' | dados_nao_objeto=ERRO';
  exception when others then r := r || ' | dados_nao_objeto=bloqueado(ok)'; end;

  -- script 15: updatedAt no futuro é cortado, não trava o registro para quem grava depois (achado do teste de invasão de 02/12/2026)
  insert into public.inspecoes(id, dados) values ('teste_f','{"id":"teste_f","updatedAt":200,"obs":"original"}');
  update public.inspecoes set dados = '{"id":"teste_f","updatedAt":999999999999999,"obs":"envenenado"}' where id='teste_f';
  reset role;
  perform set_config('request.jwt.claims', json_build_object('sub',ug,'email','tg@teste.invalid','role','authenticated','aal','aal1')::text, true);
  set local role authenticated;
  select dados into v from public.inspecoes where id='teste_f';
  r := r || ' | updatedAt_futuro_limitado=' || case when (v->>'updatedAt')::bigint <= (extract(epoch from clock_timestamp())*1000)::bigint + 120000 then 'ok' else 'ERRO('||(v->>'updatedAt')||')' end;
  update public.inspecoes set dados = jsonb_build_object('id','teste_f','updatedAt',(v->>'updatedAt')::bigint + 1,'obs','corrigido pelo gestor') where id='teste_f';
  select dados into v from public.inspecoes where id='teste_f';
  r := r || ' | gestor_grava_apos_envenenar=' || case when v->>'obs'='corrigido pelo gestor' then 'ok' else 'ERRO' end;
  -- script 16: limite de 256 KB por registro (recusa nova gravação e alteração; 100 KB passa)
  begin insert into public.inspecoes(id, dados) values ('teste_g', jsonb_build_object('id','teste_g','updatedAt',1,'obs',repeat('x',300000))); r := r || ' | 300kb_insert=ERRO';
  exception when sqlstate '54000' then r := r || ' | 300kb_insert=bloqueado(ok)'; end;
  begin update public.inspecoes set dados = jsonb_build_object('id','teste_f','updatedAt',(select (dados->>'updatedAt')::bigint + 5 from public.inspecoes where id='teste_f'),'obs',repeat('x',300000)) where id='teste_f'; r := r || ' | 300kb_update=ERRO';
  exception when sqlstate '54000' then r := r || ' | 300kb_update=bloqueado(ok)'; end;
  insert into public.inspecoes(id, dados) values ('teste_h', jsonb_build_object('id','teste_h','updatedAt',1,'obs',repeat('x',100000)));
  r := r || case when exists (select 1 from public.inspecoes where id='teste_h') then ' | 100kb_insert=ok' else ' | 100kb_insert=ERRO' end;
  update public.inspecoes set excluido = false where id='teste_v';
  r := r || case when (select excluido from public.inspecoes where id='teste_v') then ' | gestor_restaura=ERRO' else ' | gestor_restaura=ok' end;
  update public.inspecoes set excluido = true where id='teste_a';
  r := r || case when (select excluido from public.inspecoes where id='teste_a') then ' | gestor_exclui_lote_aprovado=ok' else ' | gestor_exclui_lote_aprovado=ERRO' end;
  reset role;

  -- administrador: não apaga a própria linha, mas apaga a de outro usuário
  perform set_config('request.jwt.claims', json_build_object('sub',ua,'email','ta@teste.invalid','role','authenticated','aal','aal1')::text, true);
  set local role authenticated;
  begin delete from public.colaboradores where email='ta@teste.invalid'; r := r || ' | admin_apaga_propria=ERRO';
  exception when others then r := r || ' | admin_apaga_propria=bloqueado(ok)'; end;
  delete from public.colaboradores where email='ti@teste.invalid';
  r := r || case when exists (select 1 from public.colaboradores where email='ti@teste.invalid') then ' | admin_apaga_outro=ERRO' else ' | admin_apaga_outro=ok' end;
  begin truncate public.inspecoes; r := r || ' | truncate=ERRO';
  exception when insufficient_privilege then r := r || ' | truncate=bloqueado(ok)'; end;
  reset role;

  raise exception 'RESULTADO: %', r;
end $$;
