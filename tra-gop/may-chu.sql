-- Bo goi tra gop dung chung cua cum, luu trong bang gia_cauhinh da co (k = 'tra_gop').
-- Moi tai khoan tool gia xem duoc; chi chu quan, quan ly cua cum minh sua duoc.
create or replace function public.gia_tragop_xem() returns jsonb
language plpgsql security definer set search_path to '' as $$
declare u public.gia_users; c public.gia_cauhinh;
begin
  u := public._gia_user();
  select * into c from public.gia_cauhinh where k = 'tra_gop';
  return jsonb_build_object('goi', coalesce(c.v::jsonb, '[]'::jsonb), 'at', c.updated_at,
    'sua', u.role in ('owner','manager') and coalesce(u.sieuthi,'') = '');
end $$;

create or replace function public.gia_tragop_ghi(p jsonb) returns void
language plpgsql security definer set search_path to '' as $$
declare u public.gia_users;
begin
  u := public._gia_user();
  if u.role not in ('owner','manager') or coalesce(u.sieuthi,'') <> '' then raise exception 'Chỉ quản lý được sửa gói trả góp.'; end if;
  if jsonb_typeof(p) is distinct from 'array' or jsonb_array_length(p) > 500 or length(p::text) > 300000 then raise exception 'Bộ gói chưa đúng.'; end if;
  insert into public.gia_cauhinh(k, v, updated_at) values ('tra_gop', p::text, now())
  on conflict (k) do update set v = excluded.v, updated_at = now();
end $$;

revoke all on function public.gia_tragop_xem(), public.gia_tragop_ghi(jsonb) from public, anon;
grant execute on function public.gia_tragop_xem(), public.gia_tragop_ghi(jsonb) to authenticated;
