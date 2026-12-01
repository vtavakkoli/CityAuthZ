# Troubleshooting

[Back to CityAuthZ](../README.md)

## Services fail to start

```bash
docker compose ps -a
docker compose logs --tail=100 keycloak authz kong openfga
docker compose config --quiet
```

Check available local ports, Docker memory, image access and the OpenFGA migration job. Do not share logs containing real credentials or access tokens.

## Keycloak HTTP 400 / cookie_not_found

Use the real portal login at **http://localhost:8090**, consistently using localhost rather than mixing it with 127.0.0.1. The smoke test uses Playwright Chromium, because ordinary HTTP cookie jars may not reproduce secure browser cookie behavior on localhost.

Install the test browser before running the suite:

```bash
python -m pip install -r tests/requirements.txt
python -m playwright install chromium
```

Do not disable secure cookies or enable password grants to work around a test failure.

## 401 or 403

401 indicates failed authentication; 403 means the authenticated identity lacks an application role or resource relationship. Check the portal's displayed authorization reason and verify that the expected case assignment exists. Use separate browser profiles for concurrent users.

## 503

Check the health of Keycloak, OpenFGA and the authorization adapter. The gateway must fail closed when it cannot obtain a valid authorization decision.

## Connector is disabled

Set SAILPOINT_CONNECTOR_TOKEN to a random secret of at least 32 characters in the Compose environment and recreate the affected services. The same value must be available in the test shell. See [SAILPOINT.md](../SAILPOINT.md).

## Reset the demo

```bash
docker compose down
docker compose up -d --build
```

The commands above retain named volumes. For a completely fresh lab, use `docker compose down -v` instead; **this permanently deletes the local named volumes** and their identity/authorization state.
