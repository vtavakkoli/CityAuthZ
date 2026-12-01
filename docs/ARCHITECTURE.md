# Architecture and authorization design

[Back to CityAuthZ](../README.md)

## Design goals

- Separate identity governance, authentication, authorization and enforcement.
- Use real services and evaluate permissions at request time.
- Avoid embedding individual resource entitlements in Keycloak tokens.
- Demonstrate least privilege and revocation with unchanged tokens.

## Runtime request sequence

```mermaid
sequenceDiagram
    actor User
    participant Portal
    participant Keycloak
    participant Kong
    participant Adapter
    participant OpenFGA
    participant Cases
    User->>Portal: Start login
    Portal-->>User: OIDC redirect with S256 challenge
    User->>Keycloak: Authenticate
    Keycloak-->>User: Redirect with authorization code
    User->>Portal: Callback with code and state
    Portal->>Keycloak: Code exchange + verifier
    Keycloak-->>Portal: Tokens
    Portal->>Keycloak: Introspect access token
    Portal-->>User: Opaque portal session cookie
    User->>Portal: Request case 372
    Portal->>Kong: GET /api/cases/372 + bearer token
    Kong->>Adapter: Request decision
    Adapter->>Keycloak: Token introspection
    Keycloak-->>Adapter: Active token + claims
    Adapter->>OpenFGA: Check user:sub, can_read, case:372
    OpenFGA-->>Adapter: allowed true/false
    Adapter-->>Kong: Decision and status
    alt Authorized
        Kong->>Cases: Forward request
        Cases-->>Kong: Case resource
        Kong-->>Portal: 200
    else Denied
        Kong-->>Portal: 403
    else Dependency unavailable
        Kong-->>Portal: 503
    end
    Portal-->>User: HTTP result
```

The portal retains tokens server-side and displays only a token fingerprint. The authorization adapter validates the introspection response (issuer, client, audience, type, subject and role) before evaluating OpenFGA. Kong strips the bearer header before forwarding an allowed case request.

## Model ownership

| Data | Authority |
|---|---|
| Identity and broad application role | Keycloak |
| Direct case ownership and sharing | Business application, recorded in OpenFGA |
| Governed project membership | External SailPoint via provisioning connector |
| Derived read and write permissions | OpenFGA authorization model |
| Access enforcement | Kong custom plugin |

The current demo restricts resources to cases 371–373 and allows the owner of case 372 to add or remove Anna's viewer relation. The connector maps a single fictional account and entitlement to Cloud project membership. This intentionally narrow interface is not a general-purpose entitlement administration API.

## Trust boundaries

- `identity`: Keycloak, OpenFGA, authorization adapter and portal.
- `decision`: Kong, authorization adapter, portal and connector.
- `protected`: Kong and the case API.
- `database`: OpenFGA, migration job and PostgreSQL.
- `gateway`: portal and Kong.

These are local Docker network boundaries, not complete production network policies. Services are not mutually authenticated or encrypted on internal networks in the lab. Only Kong is intended to forward external business requests to the protected API.

## Failure semantics

| Condition | Expected result |
|---|---|
| Missing or inactive token | 401 |
| Missing case_worker role | 403 |
| No matching OpenFGA permission | 403 |
| Unknown resource | 404 |
| Unsupported method | 405 |
| Identity or authorization dependency fails | 503; fail closed |

The integration suite validates the documented normal and deny paths. Stop OpenFGA manually to exercise dependency failure; this is not yet a check in the recorded successful CI run.

## Persistence and lifecycle

OpenFGA uses PostgreSQL. The adapter creates a store based on the model hash and initializes the baseline relationships. Changing the model creates a new demo store rather than migrating existing relationships. Keycloak uses its local development database with a volume; portal sessions and business case contents are in memory. An enterprise deployment must manage authorization model migrations, identity correlation, lifecycle reconciliation, revocation SLAs and audit evidence explicitly.

See [SailPoint integration](../SAILPOINT.md) and [security policy](../SECURITY.md).
