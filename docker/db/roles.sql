-- Define a senha dos papéis internos do Supabase (mesmo padrão do compose oficial),
-- tolerando papéis que variam entre versões da imagem (ex.: supabase_functions_admin).
\set pgpass `echo "$POSTGRES_PASSWORD"`

select format('alter user %I with password %L', rolname, :'pgpass')
from pg_roles
where rolname in ('authenticator', 'pgbouncer', 'supabase_auth_admin',
                  'supabase_functions_admin', 'supabase_storage_admin')
\gexec
