# Operator runbook: target check, backup, restore test, local indexing, hosted demo

Owner: Member 1. Windows PowerShell. Run from the repository root unless a step says otherwise.
Nothing here changes the shared Supabase database except the password reset in step 1.

**What has been tested.** The read-only check, `pg_dump`, filtered `pg_restore`, comparison and
rehearsal were run on 1 January 2027 on a disposable PostgreSQL 16.2 with synthetic rows.
The Docker and PostgreSQL 17 commands below have **not** been run. Supabase has not been contacted.

Stop at the first unexpected result. Never fix a mismatch by editing `alembic_version` or by
running `alembic stamp`. Never paste a password, key or connection string into chat or an issue.

## 0. Prepare

Needs about 2 GB free and Docker Desktop (the image download is several hundred MB).
PostgreSQL 17 tools are required: `pg_dump` 16 refuses to dump a version 17 server.

```powershell
Get-PSDrive C, D | Select-Object Name, @{n='FreeGB';e={[math]::Round($_.Free/1GB,1)}}
```
```powershell
uv venv --seed --python 3.12 backend\.venv
```
```powershell
backend\.venv\Scripts\python.exe -m pip install -r backend\requirements-dev.txt
```

Make a backup folder outside the repository that only your Windows account can open:

```powershell
New-Item -ItemType Directory D:\Viyora-Backups
```
```powershell
icacls D:\Viyora-Backups /inheritance:r /grant:r "${env:USERNAME}:(OI)(CI)F"
```

Download the CA certificate from Supabase (Project Settings > Database > SSL) and save it as
`D:\Viyora-Backups\supabase-ca.crt`.

## 1. Reset the database password

1. Supabase Dashboard: check the project name **and** the reference in the address bar.
2. Project Settings > Database > Reset database password. Save it in your password manager.
3. Update `DATABASE_URL` in your own `.env` in the repository root (ignored by Git) and in the host's
   secret store. Percent-encode special characters in the password.
4. Keep `sslmode=verify-full` and set `sslrootcert=D:/Viyora-Backups/supabase-ca.crt`.
5. Tell teammates that the old password has stopped working.

## 2. Check that the backend and the SQL Editor use the same database

```powershell
Push-Location backend; .\.venv\Scripts\python.exe -m scripts.readonly_target_check | Tee-Object D:\Viyora-Backups\source.txt; Pop-Location
```

Then paste [`backend/scripts/readonly_target_check.sql`](../backend/scripts/readonly_target_check.sql)
into the SQL Editor of the same project and compare. It is one `SELECT`.

| Line | Must be | If not |
|---|---|---|
| Project in both URLs | MATCH | Stop. The backend and the login use different projects |
| 01 server started | Identical, to the microsecond | Stop. These are two different servers |
| 03 database | Identical | Stop. Same server, different database |
| 06 revision | One line, `public`, `0002_shared_sources` | Two lines explain two answers: different schemas each have a version table |
| 08 vector type | `yes` | 0003 would fail. Agree the `search_path` with the team first |
| 10 RLS | `on` for every table | The hosted preflight will refuse to start |

Lines 04 and 05 may differ, because the SQL Editor can use another role.
**Continue only when 01, 03 and 06 match.**

## 3. Back up the application schema (read-only on Supabase)

This is a **public-schema export, not a full Supabase backup**. It has the Viyora tables, rows,
indexes and RLS policies. It does **not** have login accounts (`auth`), storage files, roles and grants,
extensions or project settings. Check separately whether your Supabase plan has its own backups.

Use the same host, port and user as your working `DATABASE_URL`. Use the session pooler or the direct
connection on port 5432, not the transaction pooler on 6543.

```powershell
$env:PGPASSWORD = (New-Object System.Net.NetworkCredential('', (Read-Host 'Database password' -AsSecureString))).Password
```
```powershell
$Source = 'host=<HOST> port=5432 user=<USER> dbname=postgres sslmode=verify-full sslrootcert=/backup/supabase-ca.crt'
```
```powershell
docker run --rm -e PGPASSWORD -v D:\Viyora-Backups:/backup pgvector/pgvector:pg17 pg_dump $Source --format=custom --schema=public --no-owner --no-privileges --file=/backup/viyora_public.dump
```
```powershell
Remove-Item Env:PGPASSWORD
```

Check the archive. The list must show `TABLE DATA` for `profiles`, `assessment_runs`, `sources`, `chunks`
and `alembic_version`.

```powershell
docker run --rm -v D:\Viyora-Backups:/backup pgvector/pgvector:pg17 pg_restore --list /backup/viyora_public.dump
```
```powershell
Get-FileHash D:\Viyora-Backups\viyora_public.dump -Algorithm SHA256 | Tee-Object D:\Viyora-Backups\viyora_public.sha256.txt
```

The file contains real user data. Do not upload it, commit it or send it to anyone.

## 4. Restore into a separate empty test database

The server listens only on this PC. Port 5433 avoids the Compose database on 5432.

```powershell
docker run -d --name viyora-restore -e POSTGRES_PASSWORD=local_test_only -p 127.0.0.1:5433:5432 -v D:\Viyora-Backups:/backup:ro pgvector/pgvector:pg17
```
```powershell
docker exec viyora-restore pg_isready -U postgres
```
```powershell
docker exec viyora-restore createdb -U postgres viyora_restore_test
```

Create what a public-schema export leaves out. Add any other role shown in line 11 of `source.txt`.
If line 07 shows a schema other than `extensions`, use that schema here.

```powershell
docker exec viyora-restore psql -U postgres -d viyora_restore_test -v ON_ERROR_STOP=1 -c 'CREATE ROLE anon NOLOGIN' -c 'CREATE ROLE authenticated NOLOGIN' -c 'CREATE ROLE service_role NOLOGIN' -c 'CREATE SCHEMA extensions' -c 'CREATE EXTENSION vector SCHEMA extensions' -c 'ALTER DATABASE viyora_restore_test SET search_path = public, extensions'
```

An empty database already has a `public` schema, so a plain restore stops with
`schema "public" already exists`. Leave that single entry out:

```powershell
docker exec viyora-restore sh -c "pg_restore --list /backup/viyora_public.dump | grep -v 'SCHEMA - public' > /tmp/restore.list"
```
```powershell
docker exec viyora-restore pg_restore -U postgres -d viyora_restore_test --exit-on-error --no-owner --no-privileges --use-list=/tmp/restore.list /backup/viyora_public.dump
```

If it stops on another missing object (for example `auth.uid()` in a policy), the test database needs a
stand-in for it. Drop and recreate only `viyora_restore_test`, add the stand-in, and restore again.

## 5. Compare the copy with the source

```powershell
docker cp backend\scripts\readonly_target_check.sql viyora-restore:/tmp/check.sql
```
```powershell
docker exec viyora-restore psql -U postgres -d viyora_restore_test -At -F ': ' -f /tmp/check.sql | Tee-Object D:\Viyora-Backups\restored.txt
```
```powershell
Compare-Object (Get-Content D:\Viyora-Backups\source.txt | Where-Object { $_ -match '^(06|09|1[0-3]) ' }) (Get-Content D:\Viyora-Backups\restored.txt | Where-Object { $_ -match '^(06|09|1[0-3]) ' })
```

No output means that revision, row counts, RLS, policies, chunk columns and indexes are the same.
A higher row count in only one file can mean that someone used the app between steps 2 and 3.

## 6. Rehearse 0003 on the copy only

The script accepts only `127.0.0.1` and the name `viyora_restore_test`.
Its rollback deletes the embedding columns, so never adapt it for a shared database.

```powershell
$env:REHEARSAL_DATABASE_URL = 'postgresql+psycopg://postgres:local_test_only@127.0.0.1:5433/viyora_restore_test'
```
```powershell
Push-Location backend; .\.venv\Scripts\python.exe -m scripts.rehearse_migration | Tee-Object D:\Viyora-Backups\rehearsal.txt; Pop-Location
```
```powershell
Remove-Item Env:REHEARSAL_DATABASE_URL
```

Expect 21 `[OK]` lines and `PASS`. It runs once per restored copy: a second run stops with
"starts at 0002_shared_sources", because the first one finished at 0003.

**This does not approve the shared migration.** Before anyone plans that, the team needs: step 2
matching, steps 3 to 6 passing on PostgreSQL 17, a fresh backup, a named operator, an agreed time, and a
decision about rollback. `alembic downgrade` on the shared database would delete every stored embedding.

## 7. Check the reviewed documents (offline)

Without documents, this checks the manifest only:

```powershell
Push-Location backend; .\.venv\Scripts\python.exe -m scripts.rag_corpus; Pop-Location
```

Expected: 15 verified documents and 13 opportunities (8 loans, 5 tenders).

Member 3 supplies the exact reviewed files, named by source ID, in one folder outside the repository:

- `ln_001.pdf` to `ln_005.pdf`, `ln_006.html`, `ln_007.pdf`, `ln_008.pdf`
- `tn_002.pdf`, `tn_003.pdf`, `tn_004.pdf`, `tn_006.pdf`, `tn_007.pdf`, `tn_008.pdf`, `tn_010.pdf`

```powershell
Push-Location backend; .\.venv\Scripts\python.exe -m scripts.rag_corpus --documents D:\Viyora-Originals; Pop-Location
```

A hash mismatch means that it is not the reviewed file. Ask for the original. Do not change the hash.
A newer version needs a new review. `tn_001`, `tn_005` and `tn_009` are not verified and are not used.

## 8. Local indexing and live probe (only after approval)

**These two commands send document text to Google Gemini and use your quota or billing.**
Do them only when step 7 passes for all 15 files and the team has approved the provider.

```powershell
docker exec viyora-restore createdb -U postgres viyora_rag_test
```
```powershell
$env:DATABASE_URL = 'postgresql+psycopg://postgres:local_test_only@127.0.0.1:5433/viyora_rag_test'
```
```powershell
Push-Location backend; .\.venv\Scripts\python.exe -m alembic upgrade head; Pop-Location
```
```powershell
$env:GEMINI_API_KEY = (New-Object System.Net.NetworkCredential('', (Read-Host 'Gemini key' -AsSecureString))).Password; $env:LLM_API_KEY = $env:GEMINI_API_KEY
```
```powershell
$env:EMBEDDING_MODEL = 'gemini-embedding-001'; $env:LLM_BASE_URL = 'https://generativelanguage.googleapis.com/v1beta/openai'; $env:LLM_TIMEOUT_SECONDS = '60'; $env:LLM_MODEL = '<model approved by Member 3>'
```
```powershell
Push-Location backend; .\.venv\Scripts\python.exe -m scripts.rag_corpus --documents D:\Viyora-Originals --index-local; Pop-Location
```
```powershell
Push-Location backend; .\.venv\Scripts\python.exe -m scripts.rag_corpus --probe; Pop-Location
```
```powershell
Remove-Item Env:DATABASE_URL, Env:GEMINI_API_KEY, Env:LLM_API_KEY, Env:LLM_BASE_URL, Env:LLM_MODEL, Env:LLM_TIMEOUT_SECONDS, Env:EMBEDDING_MODEL
```

Indexing is all-or-nothing and refuses a database that already has chunks. A passing probe shows only
that cited results come back. A person must still compare each quote, amount and deadline with the original.

## 9. Start the hosted demo

Keep `DATA_MODE=demo`. The start command never migrates and stops when a check fails.

**It cannot start on the shared database yet:** the code expects revision 0003 and that database is at 0002.
Use the offline demo in [DEMO_CHECKLIST.md](DEMO_CHECKLIST.md) until the migration is approved and applied.
A brand-new project also fails, because no migration enables RLS.

Build from the repository root, because the image needs `data/`:

```powershell
docker build -f backend/Dockerfile -t viyora-api .
```

| Backend setting | Value |
|---|---|
| `APP_ENV`, `AUTH_MODE`, `DATA_MODE` | `deployment`, `supabase`, `demo` |
| `DATABASE_URL` | `postgresql+psycopg://...?sslmode=verify-full&sslrootcert=<path inside the container>` |
| `SUPABASE_URL`, `SUPABASE_PUBLISHABLE_KEY` | Same project as the database. Publishable key only |
| `CORS_ORIGINS` | The exact `https://` address of the frontend, without `/` at the end |
| `PORT` | Set by most hosts |

Frontend build settings: `VITE_API_BASE_URL`, `VITE_AUTH_MODE=supabase`, `VITE_SUPABASE_URL`,
`VITE_SUPABASE_PUBLISHABLE_KEY`. They are public, so never put a secret key there.

The image sets `APP_ENV=deployment` itself, so starting Uvicorn directly is checked too and refuses
`DATA_MODE=live`. **This is a default, not a lock.** Anyone who can change the service can still bypass it:

- `APP_ENV=local` set on the host switches off the preflight, the demo-only rule and the login requirement.
- Building with `--target local`, or changing the code or start command, avoids it as well.

So set `APP_ENV=deployment` on the host as well, limit who can edit the service, and after each change check that
`/api/v1/health` says `"data_mode": "demo"` and that `/docs` returns 404 (it is open in local mode).

The image contains only the files named in the root `.dockerignore`. A new package or data file must be added
there. Never put a secret in a `.py` file: Python files in the listed folders are copied.

Use one instance and one worker: rate limits and background runs live in that process's memory.
Run the preflight alone with `python -m scripts.check_deployment`. If it prints `FAIL`, fix the cause.

CI tests the real image with a disposable PostgreSQL 17 and synthetic settings. To run the same tests on a PC
with Docker and OpenSSL:

```powershell
Push-Location backend; $env:RUN_CONTAINER_TESTS='1'; .\.venv\Scripts\python.exe -m pytest -rs tests/test_hosted_image.py; Remove-Item Env:RUN_CONTAINER_TESTS; Pop-Location
```

The tests switch on RLS in their own test tables only. That does not show that Production has the right policies.

For local Docker work that migrates its own database, build with `--target local`.

## 10. Clean up

Removes only the test server made in step 4. Keep the dump until the team no longer needs it.

```powershell
docker rm -f -v viyora-restore
```
