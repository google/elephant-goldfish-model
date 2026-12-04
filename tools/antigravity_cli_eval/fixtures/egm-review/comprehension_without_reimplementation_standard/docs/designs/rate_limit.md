# Per-tenant export rate limits

The export service will accept up to 20 create requests per tenant every minute.
It will return HTTP 429 and a `Retry-After` header for excess requests.
Existing exports will remain readable. The limit applies to export creation only.
