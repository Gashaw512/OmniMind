# Verified user identity

OmniMind accepts an optional end-user access token alongside the existing application API key. The API key remains in `Authorization`; the token goes in `X-OmniMind-User-Token`. The API verifies identity and binds it to the authenticated organization and stable application ID. Requests without a user token retain the existing behavior. An invalid token is rejected and never falls back to key-only access.

This phase establishes identity only. It does not change which documents an application key can read. Groups, document grants, knowledge-base access modes, and per-user document enforcement are not implemented.

Run the [local Keycloak identity demo](../guides/identity-demo.md) to exercise valid, forged, expired, disabled, and absent user-token behavior against the current API. It uses fake bank data and explicitly demonstrates that both users still see the same documents.

## Provider configuration

Provider settings come only from server configuration. There is no API for changing them. `OMNIMIND_USER_IDENTITY_PROVIDERS` is a JSON array; each entry binds one organization and issuer to an audience, JWKS URL, and client-to-application mapping:

```json
[
  {
    "organization_id": "00000000-0000-0000-0000-000000000001",
    "issuer": "https://identity.example.test/realms/company",
    "audience": "omnimind-api",
    "jwks_url": "https://identity.example.test/realms/company/protocol/openid-connect/certs",
    "clients": {
      "company-server": "00000000-0000-0000-0000-000000000002"
    }
  }
]
```

Each `clients` value is the stable `application_id` of an API-key lineage. API-key rotation preserves that ID; newly created API keys receive a new ID. The provider entry is selected using the key's organization and the token's issuer. The token's `azp` must map to that key's application ID.

Issuer and JWKS URLs require HTTPS. For local-only development, `OMNIMIND_USER_IDENTITY_ALLOW_HTTP_IN_DEVELOPMENT=true` allows HTTP only when `OMNIMIND_ENVIRONMENT=development`. Do not enable this in a deployed environment. Keep provider configuration in server-side environment or deployment secret configuration, not in client applications.

The verifier requires `iss`, `sub`, `aud`, `exp`, `nbf`, and `azp`. It accepts only RS256, PS256, and ES256 signatures. JWKS responses are fetched with a timeout, cached for five minutes, and capped in size. Unknown key IDs can trigger at most one forced refresh per provider per ten seconds. An unavailable JWKS endpoint, absent key, invalid token, unknown identity, inactive user, or missing organization membership is denied.

## Linking and disabling users

There is no auto-provisioning and no public user-linking endpoint. An operator must link an existing organization user to an issuer subject with the trusted admin command. It uses `OMNIMIND_MIGRATION_DATABASE_URL`; never provide that credential to the API process.

```bash
python scripts/manage_user_identity.py link \
  --organization-id 00000000-0000-0000-0000-000000000001 \
  --user-id 00000000-0000-0000-0000-000000000003 \
  --issuer https://identity.example.test/realms/company \
  --subject employee-subject-from-idp
```

Disable a user or remove an identity mapping with `disable --organization-id ... --user-id ...` and `unlink --organization-id ... --issuer ... --subject ...`. The link command requires the issuer to be configured for the organization and the user to have an active membership. These operations create audit events. Do not put tokens, passwords, or client secrets in command arguments.

## Audit and limits

When a user token is supplied, accepted and rejected identity checks create audit events with a stable reason code. Events contain no access token, subject, query, or document content. Existing IP-based request limiting runs first; a second limiter keyed by a server-HMAC of the complete API credential bounds identity audit writes per application credential without placing the credential digest in Redis keys. The API's HTTP access logs do not include request headers.

The verified user is carried in request context for future authorization work, but current document reads and search continue to use API-key scopes plus organization/workspace RLS. Do not treat user-token validation as document authorization.
