local http = require "resty.http"
local json = require "cjson.safe"
local Plugin = { PRIORITY = 1000, VERSION = "1.1.0" }
function Plugin:access(conf)
  local path = kong.request.get_path()
  if kong.request.get_raw_path() ~= path then
    return kong.response.exit(400, {message="Non-canonical path rejected"})
  end
  local authorization = kong.request.get_header("authorization")
  if not authorization then
    return kong.response.exit(401, {message="Bearer token required"}, {["WWW-Authenticate"]="Bearer"})
  end
  local client = http.new()
  client:set_timeout(12000)
  local res, err = client:request_uri(conf.decision_url, {
    method = "POST",
    headers = { ["Content-Type"] = "application/json", ["Authorization"] = authorization },
    body = json.encode({method=kong.request.get_method(),path=path}),
  })
  if not res then
    kong.log.err("Authorization adapter unavailable: ", err)
    return kong.response.exit(503, {message="Authorization unavailable; fail closed"})
  end
  local decision = json.decode(res.body)
  if type(decision) ~= "table" then
    return kong.response.exit(503, {message="Invalid authorization response"})
  end
  if res.status == 200 and decision.allowed == true then
    kong.service.request.clear_header("Authorization")
    kong.ctx.shared.authz_reason = decision.reason
    kong.log.info("OpenFGA allow: ", decision.relation, " ", decision.object)
    return
  end
  local status = res.status
  if status ~= 401 and status ~= 403 and status ~= 404 and status ~= 405 then status = 503 end
  local headers = {["X-Authz-Reason"]=decision.reason or "unavailable"}
  if status == 401 then headers["WWW-Authenticate"]="Bearer" end
  return kong.response.exit(status,{message=decision.reason or "Authorization unavailable",allowed=false},headers)
end
function Plugin:header_filter(conf)
  if kong.ctx.shared.authz_reason then
    kong.response.set_header("X-Authz-Reason",kong.ctx.shared.authz_reason)
  end
end
return Plugin
