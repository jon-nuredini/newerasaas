# S02 local PostgreSQL

This configuration provides an isolated synthetic development database on Docker Desktop's WSL2 Linux engine. It does not use the host PostgreSQL service on port 5432.

## Start and stop

Start Docker Desktop, then run these commands from the repository root.

```powershell
& .\infra\s02\s02.ps1 Start
& .\infra\s02\s02.ps1 Status
& .\infra\s02\s02.ps1 Stop
```

Start creates the local password file on first use under `%LOCALAPPDATA%\NewEraSaaS\S02`. The helper restricts a newly created directory to the current user and SYSTEM. The password is supplied through a Compose file secret and is never printed. Keep the file outside the repository. The initialized database retains its password in the persistent volume, so changing the file alone does not rotate the database password.

The helper requires the local `desktop-linux` named-pipe context. The container is `newerasaas-s02-postgres`, the volume is `newerasaas_s02_pgdata`, and the host binding is `127.0.0.1:5433`. The database is `s02_dev` and the bootstrap user is `s02_admin`. These credentials are for isolated environment administration. Application roles and schemas remain outside this configuration.

## Image provenance

The official `library/postgres:17.12-trixie` tag was checked against the Docker Hub registry manifest. Compose pins the matching index digest `sha256:1b1eb5b6a5814539681da4115da7c68dba070af277f94e0a771b05d3b2ff4b3a`. Review PostgreSQL release notes and verify the new digest before changing the pin.

## Recovery

Stop and start preserve the named volume. Check `Status` and the container health after startup. If port 5433 is occupied, identify the owner before changing the binding. If the password file is missing or mismatched, recover the matching credential through the authorized owner before attempting a controlled rotation. Do not remove the volume to resolve an authentication problem. Volume deletion and database restoration require separate authorization.

## Provisioning evidence

Environment validation on 2026-12-19 covered Windows 11 Pro build 26300.10253, Docker Desktop 4.103.0, Docker Engine 29.10.2, Compose 5.8.1 and WSL 2.6.3.0. The Docker Linux engine reported a WSL2 kernel. The per-user installer had a valid Docker Inc. Authenticode signature. No Windows restart or security feature changes were required.

The pinned PostgreSQL 17.12 image started with a healthy status. An authenticated TCP query through `127.0.0.1:5433` returned server version 17.12. An incorrect password was rejected. Docker inspection and the Windows listener confirmed the loopback-only host binding. A database metadata marker survived a container restart and the helper's stop/start cycle. The original PostgreSQL 17.9 Windows service remained running on port 5432 and was not modified.

The generated password file had access limited to the current user and SYSTEM. Its value was absent from repository files, Docker inspection output and container logs during the checks. Container-local trust entries exist in the image's default authentication configuration. The published host TCP connection was verified to require a password.

The founder confirmed Docker Desktop free-tier eligibility and accepted the license. No paid subscription or infrastructure was provisioned. Account-level GitHub Actions usage and spending limits were unavailable to the authenticated CLI. Inspect the repository owner's Billing and licensing usage and budgets before relying on included allowances.

Local infrastructure validation passed. A fresh compatible host was not separately tested. S02 application security tests, migrations and runtime acceptance remain `NOT_RUN`.

## Implementation handoff

The founder approved the security design at `f484020d368a2369634b40bdf996ee2f0bb2ceb2`. The technical design recommendation was APPROVE. Qualified independent security approval and separate founder authorization for S02 implementation remain required. See the [security design](../../harness/S02_SECURITY_DESIGN.md) and [review package](../../harness/S02_INDEPENDENT_REVIEW_PACKAGE.md). This infrastructure baseline grants no implementation or phase acceptance.
