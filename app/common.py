import requests
ISSUER = "http://localhost:8080/realms/cityauthz"
KC = "http://keycloak:8080/realms/cityauthz/protocol/openid-connect"
CLIENT = ("cityauthz-portal", "local-demo-client-secret")
ORIGIN = "http://localhost:8090"
AUTHZ = "http://authz:8000"
GATEWAY = "http://kong:8000"
FGA = "http://openfga:8080"
USERS = {name: f"00000000-0000-4000-8000-00000000000{i}" for i, name in enumerate(("anna","thomas","maria","guest"),1)}
def request_json(method, url, **kwargs):
    r = requests.request(method, url, timeout=4, **kwargs)
    r.raise_for_status()
    return r.json() if r.content else {}
def introspect(token):
    return request_json("POST", KC+"/token/introspect", auth=CLIENT, data={"token":token,"token_type_hint":"access_token"})
