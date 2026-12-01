# Security policy

## Scope

CityAuthZ is an educational proof of concept. It has not undergone production security certification, penetration testing or an availability assessment. Do not deploy it publicly or use it for real employee, citizen or confidential business data in its current configuration.

## Local development safeguards

The default stack binds its published ports to localhost, keeps the protected case API on an internal Docker network, uses Authorization Code + S256 PKCE, validates tokens and checks resource relationships through OpenFGA. It rejects requests when a valid authorization decision cannot be obtained. These safeguards do not constitute a complete production security architecture.

Demo passwords and client credentials are intentionally known. Never reuse them elsewhere. Keep real connector tokens and Kong licenses in local ignored environment files or an approved secret manager.

## Reporting security concerns

Do not publish exploitable details, secrets, or real identity data in a public GitHub issue. If private vulnerability reporting is enabled, use the repository's [Security tab](https://github.com/vtavakkoli/CityAuthZ/security). Otherwise contact the repository maintainer privately through an established channel and coordinate disclosure.

Include affected versions, a minimal reproduction using fictional data, impact and suggested mitigation. No formal response-time or support SLA is promised.

## Production prerequisites

Before any enterprise rollout, review TLS, managed credentials, internal service authentication, network controls, hardened Keycloak, OpenFGA access controls, model lifecycle, durable state, auditing, reconciliation, monitoring, HA and independent security testing. Validate the licensed Kong overlay and the actual SailPoint installation separately.
