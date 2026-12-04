-- Teste do script 17_uso_do_banco.sql: só o Administrador recebe o tamanho do banco.
-- Termina lançando uma exceção de propósito com o resultado, e assim nada fica gravado.
-- Resultado esperado: admin=ok(...) | gestor=nulo(ok) | inspetor=nulo(ok) | anon=bloqueado(ok)
do $$
declare ui uuid := gen_random_uuid(); ug uuid := gen_random_uuid(); ua uuid := gen_random_uuid(); r text := ''; x bigint;
begin
  insert into auth.users(id, instance_id, aud, role, email, email_confirmed_at, created_at, updated_at)
  values (ui,'00000000-0000-0000-0000-000000000000','authenticated','authenticated','ti@teste.invalid',now(),now(),now()),
         (ug,'00000000-0000-0000-0000-000000000000','authenticated','authenticated','tg@teste.invalid',now(),now(),now()),
         (ua,'00000000-0000-0000-0000-000000000000','authenticated','authenticated','ta@teste.invalid',now(),now(),now());
  insert into public.colaboradores(email, papel, ativo) values ('ti@teste.invalid','inspetor',true),('tg@teste.invalid','gestor',true),('ta@teste.invalid','admin',true);
  perform set_config('request.jwt.claims', json_build_object('sub',ua,'email','ta@teste.invalid','role','authenticated','aal','aal1')::text, true);
  set local role authenticated; select public.uso_do_banco() into x;
  r := r || 'admin=' || case when x > 1000000 then 'ok('||(x/1048576)||'MB)' else 'ERRO('||coalesce(x::text,'nulo')||')' end;
  reset role;
  perform set_config('request.jwt.claims', json_build_object('sub',ug,'email','tg@teste.invalid','role','authenticated','aal','aal1')::text, true);
  set local role authenticated; select public.uso_do_banco() into x;
  r := r || ' | gestor=' || case when x is null then 'nulo(ok)' else 'ERRO' end;
  reset role;
  perform set_config('request.jwt.claims', json_build_object('sub',ui,'email','ti@teste.invalid','role','authenticated','aal','aal1')::text, true);
  set local role authenticated; select public.uso_do_banco() into x;
  r := r || ' | inspetor=' || case when x is null then 'nulo(ok)' else 'ERRO' end;
  reset role;
  set local role anon;
  begin select public.uso_do_banco() into x; r := r || ' | anon=ERRO'; exception when insufficient_privilege then r := r || ' | anon=bloqueado(ok)'; end;
  reset role;
  raise exception 'RESULTADO: %', r;
end $$;
