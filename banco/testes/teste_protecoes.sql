-- Teste das proteções do script 13_protecoes_extras.sql.
-- Cria três usuários de mentira (inspetor, gestor, administrador) e um lote, tenta as ações
-- proibidas e as permitidas, e termina lançando uma exceção de propósito com o resultado:
-- assim tudo é desfeito e nada fica gravado.
-- Resultado esperado: todos os itens com "ok" e nenhum com "ERRO".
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
