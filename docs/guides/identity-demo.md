# Verified identity demo

The demo starts an isolated PostgreSQL, Redis, OmniMind API, ingestion worker, and Keycloak stack. It creates a fake organization and workspace, uploads two fictional bank policies, and runs identity checks with a teller and a loan officer.

## Run it

Requirements: Python 3.12+, Docker Engine, and Docker Compose v2.24.4 or later. Compose 2.24.4 is required for the demo's API port override.

From the repository root:

```bash
python examples/identity-demo/run.py up
```

The command builds and starts the stack, imports the Keycloak realm, creates the organization and workspace, seeds the fake users, links them with the existing trusted user-identity command, uploads and indexes the policy documents, then runs all scenarios. It exits nonzero if any HTTP result or audit record differs from the expected result. It does not print credentials or access tokens.

The demo uses the fixed issuer `http://keycloak:8080/realms/omnimind-demo` both in the token's `iss` claim and in OmniMind server configuration. Keycloak is published to the host at `http://127.0.0.1:8081`; the configured hostname makes its discovery document and issued token issuer remain the same internal canonical URL. The API is available on `http://127.0.0.1:8000`. PostgreSQL and Redis use the loopback-only development overlay.

The demo sets `OMNIMIND_USER_IDENTITY_ALLOW_HTTP_IN_DEVELOPMENT=true` only in its separate Compose overlay. It does not modify the production default. Keycloak uses fake users, a short token lifetime, and the direct access grant solely to keep the local scenario unattended. This is test scaffolding, not an application integration recommendation; use the appropriate OIDC flow in a real application. Do not reuse the demo credentials or configuration outside this demo.

The output shows each expected and actual result:

1. Teller token accepted and audited as `verified`.
2. Loan-officer token accepted and audited as `verified`.
3. Tampered token rejected and audited as `signature_invalid`.
4. Expired token rejected and audited as `token_expired`.
5. A disabled user's next request rejected and audited as `user_inactive`.
6. No user token keeps the current API-key-only behavior.

It also states that both users can see the same documents. User identity is verified but document permissions are not implemented, so this demo does not provide per-user access control.

Remove the demo stack and its project-scoped volumes with:

```bash
python examples/identity-demo/run.py down
```

The command uses the dedicated `omnimind-identity-demo` Compose project and removes only that project's containers, network, and volumes. See the [identity guide](../security/user-identity.md) for the token contract and configuration model.
