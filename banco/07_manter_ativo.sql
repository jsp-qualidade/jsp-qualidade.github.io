-- 07 · Manter o projeto ativo
-- O plano gratuito do Supabase pausa o projeto quando ele passa uma semana com pouca
-- atividade no banco. A rotina .github/workflows/manter-supabase-ativo.yml chama esta
-- função a cada 4 horas, com a chave publicável (a mesma do index.html).
-- A cada chamada a função grava a hora e soma 1 na tabela public.batimento. É uma escrita
-- de verdade no banco, mas numa tabela de uma linha só, sem nenhum dado da JSP.
-- Quem chama sem login só consegue mexer nessa linha: não cria linhas novas, não apaga,
-- não muda o id e não enxerga nenhuma outra tabela.

create table if not exists public.batimento (
  id    smallint primary key default 1 check (id = 1),
  em    timestamptz not null default now(),
  total bigint not null default 0
);
comment on table public.batimento is 'Uma linha só: hora e contagem das chamadas da rotina que mantém o projeto ativo. Não guarda dados da JSP.';
insert into public.batimento (id) values (1) on conflict (id) do nothing;

alter table public.batimento enable row level security;
alter table public.batimento force row level security;

revoke all on public.batimento from public, anon, authenticated;
grant select (id, em, total), update (em, total) on public.batimento to anon, authenticated;

drop policy if exists "le o batimento" on public.batimento;
create policy "le o batimento" on public.batimento
  for select to anon, authenticated using (id = 1);
drop policy if exists "atualiza o batimento" on public.batimento;
create policy "atualiza o batimento" on public.batimento
  for update to anon, authenticated using (id = 1) with check (id = 1);

create or replace function public.manter_ativo()
returns jsonb
language sql
volatile
security invoker
set search_path = ''
as $$
  update public.batimento set em = now(), total = total + 1 where id = 1
  returning jsonb_build_object('ok', true, 'hora', em, 'total', total);
$$;
revoke all on function public.manter_ativo() from public;
grant execute on function public.manter_ativo() to anon, authenticated;
