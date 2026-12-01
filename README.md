# CityAuthZ

**Centralized Identity Governance and Fine-Grained Authorization**

A real Docker Compose laboratory for municipal case management: Keycloak authenticates, OpenFGA authorizes, Kong enforces, and an external SailPoint installation governs project entitlements. No mock policy engine or simulated approvals.

## Architecture

```mermaid
flowchart LR
  Browser -->|OIDC authorization code + PKCE| Keycloak
  Browser --> Portal
  Portal -->|Bearer token| Kong
  Kong -->|Decision| Adapter
  Adapter -->|Introspection| Keycloak
  Adapter -->|Check and Write| OpenFGA
  OpenFGA --> PostgreSQL
  Kong -->|Allowed only| Cases
  SailPoint -->|Authenticated provisioning| Connector
  Connector --> Adapter
  Portal -->|Owner sharing| Adapter
```

| Service | Pinned release baseline (2026-12-01) |
|---|---|
| Kong OSS (default, no license) | 3.9.5 |
| Kong Enterprise (optional overlay, licensed) | 3.16.0.4-20261130-debian |
| Keycloak | 26.8.2 |
| OpenFGA | v1.23.0 |
| PostgreSQL | 19.0-trixie |
| Python | 3.14.10-slim-trixie (chosen maintained series) |
| FastAPI / Uvicorn / Requests | 0.165.0 / 0.55.0 / 2.34.2 |

Release sources: [Kong OSS tags](https://hub.docker.com/_/kong/tags), [Kong Enterprise changelog](https://developer.konghq.com/gateway/changelog/), [Keycloak](https://www.keycloak.org/downloads), [OpenFGA](https://github.com/openfga/openfga/releases/latest), [PostgreSQL](https://www.postgresql.org/about/news/postgresql-19-released-3449/).

## Quick start (Docker Desktop or Docker Engine + Compose v2)

```sh
git clone https://github.com/vtavakkoli/CityAuthZ.git
cd CityAuthZ
docker compose up -d --build
docker compose ps
```

Open [the portal](http://localhost:8090). Keycloak admin: [localhost:8080/admin](http://localhost:8080/admin), admin / demo-admin-only. Demo users: anna, thomas, maria, guest; password Demo123! for each. All are fictional. Use separate browser profiles for concurrent identities.

The default stack uses the latest verified OSS Kong tag. Kong Enterprise 3.10+ removed free mode; do not treat an unlicensed Enterprise installation as OSS. For licensed Kong, provide the real license in your local environment (do not commit it):

```sh
docker compose -f compose.yaml -f compose.enterprise.yaml up -d --build
```

The licensed overlay is not exercised by public CI.

## Demonstration

| User | Keycloak role | FGA relationship |
|---|---|---|
| Anna | case_worker | owner of 371 |
| Thomas | case_worker | owner of 372 |
| Maria | case_worker | owner of 373 |
| Guest | none | none |

Cases 372 and 373 belong to project cloud. Sign in as Anna using the real Keycloak login. Read case 371 (200), then 372 (403). As Thomas in a different browser profile, grant Anna viewer access to 372. Anna retries in the original session: GET 200, PATCH 403. Revoke and repeat: GET 403. The portal displays the token fingerprint, so the unchanged token is visible without exposing the token.

The Keycloak client uses Authorization Code + S256 PKCE; password grant is disabled. The portal stores tokens in local server-side memory, and Kong checks a trusted authorization adapter. The adapter introspects the token with Keycloak, checks issuer, audience, client and application role, and calls OpenFGA with the stable subject ID and HIGHER_CONSISTENCY. A failed dependency produces a 503 rather than allowing access. Only Kong shares the case-service network.

OpenFGA model: [DSL](model/city.fga) and [JSON](model/city.json). Keycloak owns identities and broad roles. OpenFGA owns resource relationships. The case application owns direct sharing; SailPoint can govern project membership through the external connector.

## SailPoint

A real licensed SailPoint environment and secure connectivity are required for an actual approval. See [SAILPOINT.md](SAILPOINT.md). The connector is disabled until a random secret of at least 32 characters is configured. No approval is simulated. The integration test exercises the connector's real OpenFGA writes, not an actual tenant.

## Run integration tests

Set SAILPOINT_CONNECTOR_TOKEN in your shell and in the Compose environment (e.g. .env, ignored by Git) to the same random value. Start the stack and run:

```sh
python -m pip install -r tests/requirements.txt
python -m playwright install chromium
python tests/smoke.py
```

The smoke test signs in through real Chromium browser contexts using Playwright, so Keycloak's Secure cookies on localhost are handled correctly. No password grant or cookie security downgrade is used. Linux CI installs Chromium system dependencies automatically.

CI starts real containers and tests OIDC, role checks, resource isolation, owner delegation, revocation, project inheritance, connector authentication, CSRF rejection and unchanged token fingerprints. For a live failure demonstration, stop OpenFGA while signed in and request a case: expected 503. Restore with docker compose start openfga. A fresh lab can be created with docker compose down -v (deletes local volumes).

## Deployment boundaries

Development-only: loopback HTTP, known fictional passwords, one portal process with in-memory sessions, in-memory sample case contents, a single FGA store per model hash (model changes create a fresh demo store), local connector secret and no full production audit pipeline. Do not expose ports or use production identities. Production requires TLS, managed secrets, hardened identity deployment, authenticated/encrypted internal traffic, durable sessions and case storage, audited provisioning and lifecycle reconciliation, HA, network policy and load testing. The external SailPoint and licensed Kong configuration must be tested in the organization's environment.
