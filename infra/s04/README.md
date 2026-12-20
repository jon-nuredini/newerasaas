# S04 isolated workspace demonstration

This local synthetic composition uses PostgreSQL 17.12 in a separate container and volume. PostgreSQL roles are cluster-wide, and the S02 regression fixture intentionally rejects a cluster where `s02_app` or `s02_migrator` already exists. The separate cluster lets the functional desktop demonstration use the same approved S02 roles without altering the existing S02 test cluster on port 5433.

The container reuses the verified `library/postgres:17.12-trixie` image digest. It binds only to `127.0.0.1:5434`, uses database `s02_dev`, bootstrap user `s04_admin`, container `newerasaas-s04-postgres`, and volume `newerasaas_s04_demo_pgdata`.

## Setup and lifecycle

```powershell
& .\infra\s04\s04.ps1 Prepare
& .\services\backend\.venv\Scripts\python.exe .\services\backend\tools\provision_s04_demo.py
cd .\apps\desktop
npm run dev:s04
```

`Prepare` creates distinct 32-byte administrator, migration and application passwords under `%LOCALAPPDATA%\NewEraSaaS\S04`, with access limited to the current user and SYSTEM. If a volume exists but its matching credential file is missing, the script fails rather than rotating a password or altering data. Provisioning applies the existing S02 migration and seeds only two fixed synthetic organizations, one fixed synthetic actor, and two synthetic records. It uses migration and application credentials separately.

Stop the container without deleting its synthetic data or volume:

```powershell
& .\infra\s04\s04.ps1 Stop
```

The `dev:s04` supervisor starts the local HTTPS test composition and Tauri development app. It creates fresh transport and signing secrets for that run, passes them to the backend over inherited standard input, and gives only the public certificate and bootstrap secret to the native app process. The React bundle does not receive either value. The TLS private key is loaded from restricted temporary files and those files are removed before the server accepts requests. Close the native app or stop the supervisor with Ctrl+C to stop the backend. The PostgreSQL container and its synthetic volume remain available for the next run.

The demo database contains no real customer data. Do not use `docker compose down -v` or remove the named volume as a troubleshooting step. Credential recovery, role rotation, and synthetic database deletion require a deliberate maintenance procedure.

This composition is development-only. It does not provide production authentication, durable audit retention, or protection from a compromised operating system, privileged administrator, or same-user process able to inspect trusted process memory.
