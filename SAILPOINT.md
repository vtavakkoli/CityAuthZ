# SailPoint integration (real external tenant)

CityAuthZ does not redistribute or emulate SailPoint. Configure a licensed Identity Security Cloud or IdentityIQ Web Services integration using an appropriate connector and secure network path. The default connector is loopback-only; for an external connector use an approved TLS reverse proxy/private connectivity, not a public HTTP port.

Set a randomly generated SAILPOINT_CONNECTOR_TOKEN (at least 32 characters) locally. Configure the connector to send Authorization: Bearer <secret> and Content-Type: application/json. Restrict its network access. The demo exposes a fixed fictional account and entitlement; extend mappings and identity reconciliation before using real data.

| Operation | Method and path | Mapping |
|---|---|---|
| Test connection | GET /connector/health | status |
| Account aggregation | GET /connector/accounts | accounts array, id native identity |
| Single account | GET /connector/accounts/{id} | id, username, email, entitlements |
| Entitlement aggregation | GET /connector/entitlements | entitlements array, id |
| Grant | POST /connector/add | JSON account_id and entitlement_id |
| Revoke | POST /connector/remove | same JSON fields |

Example payload:
```json
{"account_id":"00000000-0000-4000-8000-000000000001","entitlement_id":"cloud-project-read"}
```

Associate the discovered entitlement with an access profile or governed role in SailPoint, assign an owner and approval workflow, then request access as the correlated identity. After approval, provisioning creates user:<UUID> member project:cloud in OpenFGA. Remove access using the real workflow; the connector deletes that relation. The write endpoint checks state and verifies the result before returning success.

The connector is an implementation of the target REST surface, not a certified native connector. Exact SailPoint configuration depends on the tenant and product edition. Real tenant setup, approval, certification, retry/reconciliation and deprovisioning must be validated in that environment. Test-client calls in CI are not evidence of an actual SailPoint approval.
