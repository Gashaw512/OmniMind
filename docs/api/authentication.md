# Authentication

Set `OMNIMIND_BOOTSTRAP_API_KEY` on the server. Send it as `X-OmniMind-Bootstrap-Key` to create the first organization. The response contains an `omni_` API key exactly once. Store it securely and send it as `Authorization: Bearer <key>` on tenant API calls.

Keys currently grant access to their organization and have no granular scopes. Treat the bootstrap key as a deployment secret and do not expose either credential in browser code.

