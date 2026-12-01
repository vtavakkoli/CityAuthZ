local typedefs = require "kong.db.schema.typedefs"
return {
  name = "openfga-authz",
  fields = {
    { consumer = typedefs.no_consumer },
    { protocols = typedefs.protocols_http },
    { config = { type = "record", fields = {
      { decision_url = { type = "string", required = true } },
    } } },
  },
}
