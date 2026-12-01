<div align="center">

# CityAuthZ

### Centralized Identity Governance & Fine-Grained Authorization

**Govern centrally. Authenticate securely. Authorize precisely. Enforce consistently.**

[![Live Docker integration](https://github.com/vtavakkoli/CityAuthZ/actions/workflows/integration.yml/badge.svg?branch=main)](https://github.com/vtavakkoli/CityAuthZ/actions/workflows/integration.yml)
[![Docker Compose](https://img.shields.io/badge/Docker-Compose-2496ED?logo=docker&logoColor=white)](https://docs.docker.com/compose/)
[![Python](https://img.shields.io/badge/Python-3.14-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![Keycloak](https://img.shields.io/badge/Keycloak-OIDC-4D4D4D?logo=keycloak&logoColor=white)](https://www.keycloak.org/)
[![Kong Gateway](https://img.shields.io/badge/Kong-API_Gateway-003459?logo=kong&logoColor=white)](https://konghq.com/)
[![OpenFGA](https://img.shields.io/badge/OpenFGA-ReBAC-2563EB)](https://openfga.dev/)
[![SailPoint](https://img.shields.io/badge/SailPoint-External_IGA-0076B9)](SAILPOINT.md)
[![Project status](https://img.shields.io/badge/Status-Proof_of_Concept-blue)](#deployment-boundaries)

[Quick start](#quick-start) · [Live demonstration](#live-demonstration) · [Architecture](docs/ARCHITECTURE.md) · [SailPoint integration](SAILPOINT.md) · [Tests](#verification)

</div>

---

## Overview

CityAuthZ is a **real, containerized authorization laboratory** for enterprise and public administration environments. It demonstrates why application roles alone are insufficient when access must be evaluated against individual cases, documents and project relationships.

Three employees can have the same Keycloak role yet receive different access decisions from OpenFGA. Kong enforces those decisions at the API boundary. Changes to resource relationships take effect on subsequent authorization checks without requiring a new access token.

The municipal cases and identities are fictional; the authentication, gateway, policy evaluation and provisioning API calls are real.

| Capability | Implementation |
|---|---|
| Authentication | Keycloak OIDC Authorization Code + S256 PKCE |
| Application-level access | Keycloak realm role |
| Resource-level access | OpenFGA relationship-based authorization (ReBAC) |
| Enforcement | Kong Gateway with a custom Lua authorization plugin |
| Identity governance | Authenticated connector for an external SailPoint installation |
| Persistence | PostgreSQL for OpenFGA relationships |
| Demonstration | Browser portal with actual HTTP outcomes, latency and token fingerprint |

## Architecture

```mermaid
flowchart TB
    U["Employee / Browser"]
    S["SailPoint<br/>External licensed IGA"]
    subgraph Lab["CityAuthZ · Docker Compose"]
        KC["Keycloak<br/>Identity & roles"]
        P["Web portal<br/>Backend for frontend"]
        K["Kong Gateway<br/>Policy enforcement"]
        A["Authorization adapter<br/>FastAPI"]
        F["OpenFGA<br/>Relationship evaluation"]
        DB[("PostgreSQL")]
        C["Protected case API"]
        SP["Provisioning connector"]
        P -->|"Access token + request"| K
        K -->|"Authorization request"| A
        A -->|"Token introspection"| KC
        A -->|"Check / Write"| F
        F --> DB
        K -->|"Only if allowed"| C
        P -->|"Owner-managed sharing"| A
        SP --> A
    end
    U -->|"Portal session"| P
    U <-->|"OIDC login"| KC
    S -->|"Approved entitlement provisioning"| SP
    classDef identity fill:#eee8ff,stroke:#7950c9,color:#242034
    classDef enforcement fill:#e0f3ed,stroke:#00865f,color:#14362a
    classDef authz fill:#e5efff,stroke:#2563eb,color:#142947
    class KC identity
    class K enforcement
    class F,A authz
```

**Separation of responsibilities**

| System | Owns | Does not replace |
|---|---|---|
| SailPoint | Governed access requests, approvals, entitlement lifecycle | Runtime policy enforcement |
| Keycloak | Identity, login, tokens and coarse application roles | Individual case relationships |
| OpenFGA | Authorization model, resource relationships and derived permissions | Identity provider |
| Kong | Request routing and enforcement of authorization results | Business resource ownership |
| Case application | Business data and owner-authorized sharing | Enterprise identity governance |

See [architecture and request flow](docs/ARCHITECTURE.md) for the trust boundaries and permission model.

## Quick start

**Prerequisites:** Docker Desktop or Docker Engine with Docker Compose v2; Git; available local ports 8000, 8080, 8090 and 8091.

```bash
git clone https://github.com/vtavakkoli/CityAuthZ.git
cd CityAuthZ
docker compose up -d --build
docker compose ps
```

Open **[http://localhost:8090](http://localhost:8090)** and select **Sign in / switch with Keycloak**.

| Service | Local endpoint |
|---|---|
| CityAuthZ portal | [localhost:8090](http://localhost:8090) |
| Keycloak administration | [localhost:8080/admin](http://localhost:8080/admin) |
| Kong Gateway | [localhost:8000](http://localhost:8000) |
| SailPoint connector | `localhost:8091` (disabled until configured) |

All published ports bind to loopback. OpenFGA and its database are internal.

### Demo identities

| Username | Keycloak role | Initial OpenFGA relationship |
|---|---|---|
| `anna` | `case_worker` | Owner of case 371 |
| `thomas` | `case_worker` | Owner of case 372 |
| `maria` | `case_worker` | Owner of case 373 |
| `guest` | None | None |

Demo password: `Demo123!`. Keycloak admin: `admin` / `demo-admin-only`. These credentials are for the isolated fictional lab only. Use separate browser profiles for concurrent identities.

## Live demonstration

The following sequence starts with the default relationships and no extra grants.

| Step | Action | Expected outcome |
|---:|---|---|
| 1 | Anna reads her case 371 | 200 · Owner |
| 2 | Anna reads Thomas's case 372 | 403 · No relationship |
| 3 | Thomas grants Anna viewer access to case 372 | Viewer tuple written |
| 4 | Anna repeats the original request | 200 · Viewer |
| 5 | Anna attempts to edit case 372 | 403 · Read-only |
| 6 | Thomas revokes the viewer relationship | Tuple removed |
| 7 | Anna repeats the request | 403 · Revoked |

Keep Anna's original browser session open throughout. Compare the token fingerprint displayed by the portal before and after the changes.

### Keycloak roles versus OpenFGA relationships

The Keycloak role `case_worker` grants eligibility to use the case API. OpenFGA determines which case the authenticated subject can read or edit.

```fga
model
  schema 1.1

type user

type project
  relations
    define member: [user]

type case
  relations
    define owner: [user]
    define viewer: [user]
    define editor: [user]
    define parent: [project]
    define can_read: owner or viewer or editor or member from parent
    define can_write: owner or editor
```

Cases 372 and 373 belong to the Cloud project. Granting project membership enables inherited read access to both cases, without individual grants. Stable Keycloak subject IDs are used in actual relationship tuples.

[Authorization model (DSL)](model/city.fga) · [API model (JSON)](model/city.json)

## Technology stack

Pinned implementation baseline (2026-12-01). The configuration files are the source of truth for image and dependency versions.

| Component | Baseline | Role |
|---|---|---|
| [Kong OSS](https://hub.docker.com/_/kong/tags) | 3.9.5 | Default license-free gateway |
| [Kong Enterprise](https://developer.konghq.com/gateway/changelog/) | 3.16.0.4 | Optional licensed gateway |
| [Keycloak](https://www.keycloak.org/downloads) | 26.8.2 | Identity provider |
| [OpenFGA](https://github.com/openfga/openfga/releases) | 1.23.0 | Authorization engine |
| [PostgreSQL](https://www.postgresql.org/) | 19.0 | Relationship persistence |
| [Python](https://www.python.org/) | 3.14.10 | Adapter and portal |
| [FastAPI](https://fastapi.tiangolo.com/) | 0.165.0 | REST services |
| Uvicorn / Requests | 0.55.0 / 2.34.2 | Runtime and HTTP client |

### Optional licensed Kong Enterprise

Kong Enterprise 3.10+ removed free mode. The default stack therefore uses OSS Kong. To use the Enterprise overlay, set a valid `KONG_LICENSE_DATA` in your local environment (never commit a license), then run:

```bash
docker compose -f compose.yaml -f compose.enterprise.yaml up -d --build
```

The licensed overlay is not exercised by public CI.

## SailPoint integration

CityAuthZ exposes an authenticated provisioning interface for a **real external SailPoint installation**, not a simulated approval workflow.

Set a randomly generated `SAILPOINT_CONNECTOR_TOKEN` of at least 32 characters in your local environment or ignored `.env` file. Configure secure connectivity and the actual SailPoint Web Services connector according to [the integration guide](SAILPOINT.md).

| Method | Endpoint | Purpose |
|---|---|---|
| GET | `/connector/health` | Connection test |
| GET | `/connector/accounts` | Account aggregation |
| GET | `/connector/accounts/{id}` | Single account |
| GET | `/connector/entitlements` | Entitlement aggregation |
| POST | `/connector/add` | Grant project membership |
| POST | `/connector/remove` | Revoke project membership |

A licensed tenant, governance workflow and secure connector path are required to demonstrate actual SailPoint approval. CI verifies the connector's real OpenFGA writes, not a real SailPoint tenant.

## Verification

[![Integration workflow](https://github.com/vtavakkoli/CityAuthZ/actions/workflows/integration.yml/badge.svg?branch=main)](https://github.com/vtavakkoli/CityAuthZ/actions/workflows/integration.yml)

The [successful integration run on December 1, 2026](https://github.com/vtavakkoli/CityAuthZ/actions/runs/46617800492) verified **29 logged checks (4 browser logins and 25 HTTP checks), plus an unchanged-token assertion**, against real Docker services.

| Verified capability | Coverage |
|---|---|
| Chromium / Keycloak login | Four isolated browser contexts |
| Token enforcement | Missing and invalid token rejection |
| Application roles | Guest rejected |
| Resource ownership | Owner read and edit; sibling isolation |
| Direct delegation | Grant, read-only restriction and revocation |
| Project inheritance | Connector grants and revokes access to both project cases |
| Connector authentication | Missing secret rejected |
| CSRF protection | Missing origin rejected |
| Session stability | Original token fingerprint unchanged |

The integration workflow installs Chromium through Playwright; it does not bypass login or enable password grants.

### Run locally

Set the same `SAILPOINT_CONNECTOR_TOKEN` in the Compose environment and your test shell, start the services, then execute:

```bash
python -m pip install -r tests/requirements.txt
python -m playwright install chromium
python tests/smoke.py
```

On Linux, use `python -m playwright install --with-deps chromium` if system dependencies are missing.

For a manual fail-closed demonstration, stop OpenFGA, request a case (expected 503), then restore the service:

```bash
docker compose stop openfga
# Repeat a protected API request in the portal.
docker compose start openfga
```

This failure demonstration is not part of the cited 29-check run.

## Repository layout

```text
CityAuthZ/
├── app/                     # Portal, authorization adapter, case API, connector
├── keycloak/                # Imported realm and demo identities
├── kong/
│   ├── kong.yml             # Declarative gateway configuration
│   └── plugin/              # Lua authorization enforcement
├── model/                   # OpenFGA DSL and JSON model
├── tests/                   # Browser-backed integration tests
├── docs/                    # Architecture and troubleshooting
├── .github/                 # CI, Dependabot, issue and PR templates
├── compose.yaml             # Default OSS deployment
├── compose.enterprise.yaml  # Licensed Kong overlay
├── Dockerfile
├── SAILPOINT.md
├── CONTRIBUTING.md
└── SECURITY.md
```

## Deployment boundaries

> [!IMPORTANT]
> CityAuthZ is a development proof of concept, not a production-ready IAM platform.

The lab uses loopback HTTP, known fictional passwords, in-memory portal sessions and case contents, a single FGA store per model hash, and a local connector secret. The licensed Kong overlay and actual SailPoint tenant remain unverified. Production deployment requires TLS, managed secrets, hardened identity and network configuration, durable application state, authenticated internal traffic, lifecycle reconciliation, audit controls, availability and load testing.

See [security policy](SECURITY.md) and [troubleshooting](docs/TROUBLESHOOTING.md).

## Contributing

Issues and focused pull requests are welcome. Read [CONTRIBUTING.md](CONTRIBUTING.md) before proposing a change. Dependency updates are managed with Dependabot and validated by the live integration workflow.

---

<div align="center">

**CityAuthZ** · A practical laboratory for relationship-based authorization and identity governance.

</div>
