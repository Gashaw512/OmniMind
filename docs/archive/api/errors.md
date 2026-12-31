# Errors

Errors use a stable envelope and carry the same correlation identifier in `X-Request-ID`:

```json
{
  "error": {"code": "http_401", "message": "Invalid or inactive API key"},
  "request_id": "3a4d..."
}
```

Authentication failures return 401, missing scopes return 403, cross-tenant or inaccessible resources return 404, invalid input returns 422, rate-limit exhaustion returns 429, and an unavailable production rate-limit backend returns 503. Internal failures return a generic 500 message. Database exception details and request validation values are not sent to clients.

