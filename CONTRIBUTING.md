# Contributing to CityAuthZ

Thank you for helping improve this authorization laboratory.

## Development workflow

1. Open a focused issue for a proposed change, or discuss the design in a pull request.
2. Create a feature branch from main.
3. Keep changes scoped, document assumptions, and update the authorization model in both DSL and JSON when applicable.
4. Run Docker Compose validation and the real browser-backed integration tests described in the [README](README.md).
5. Open a pull request with a concise explanation, verification evidence and any known limitations.

## Authorization changes

- Preserve deny-by-default behavior and resource isolation.
- Do not bypass Keycloak authentication, relax token validation or introduce mock allow decisions.
- Add negative tests when expanding permission grants or resource types.
- Use fictional identities and keep real tokens, licenses, secrets and personal information out of source code and test artifacts.
- Clearly distinguish a real SailPoint tenant test from a connector API test.

## Review checklist

- Does the change preserve the separation of identity, policy and enforcement?
- Are new permissions narrowly scoped, revocable and tested?
- Is the default license-free stack still usable?
- Are documentation and version assumptions accurate?

Dependency updates should pass the live Docker integration workflow before merging. See [SECURITY.md](SECURITY.md) for handling security concerns.
