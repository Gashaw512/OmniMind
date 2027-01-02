# Upload a document and search it

See [How OmniMind connects](../architecture/connects.md) for the current architecture, identity boundary, and ingestion/retrieval walkthroughs.

This walkthrough uses Bash, `curl`, `jq`, and the Compose API/worker. On Windows, use WSL or Git Bash with those tools. It ends with retrieved text and source metadata; the current API does not generate an assistant answer.

## Start the services

Copy `.env.example` to `.env`, replace the placeholder passwords and set random values for `OMNIMIND_BOOTSTRAP_API_KEY` and `OMNIMIND_API_KEY_PEPPER` (at least 32 bytes each). In Bash, load the values into the current shell so the later `curl` commands can use them:

```bash
cp .env.example .env
# Edit .env before starting services.
set -a
. ./.env
set +a
docker compose up --build --wait -d
curl -fsS http://localhost:8000/v1/ready
```

Expected readiness response:

```json
{"status":"ready"}
```

The Compose migration job runs Alembic before the API and worker start. The API and worker share the persistent `omnimind_files` volume. OpenAPI is at `http://localhost:8000/v1/docs`.

## Create an organization and a scoped key

The bootstrap key is server-side onboarding configuration. The returned initial API key is shown once; use it to create a narrower integration key and then keep the initial key offline.

```bash
ORG_RESPONSE=$(curl -fsS http://localhost:8000/v1/organizations \
  -H "X-OmniMind-Bootstrap-Key: $OMNIMIND_BOOTSTRAP_API_KEY" \
  -H 'Content-Type: application/json' \
  -d '{"name":"Northwind Services","slug":"northwind-demo","owner_email":"owner@northwind.example","owner_name":"Avery Chen"}')
OWNER_KEY=$(jq -r '.api_key' <<<"$ORG_RESPONSE")

KEY_RESPONSE=$(curl -fsS http://localhost:8000/v1/api-keys \
  -H "Authorization: Bearer $OWNER_KEY" \
  -H 'Content-Type: application/json' \
  -d '{"name":"Demo knowledge search","scopes":["knowledge:read","knowledge:write","search:read"]}')
OMNIMIND_API_KEY=$(jq -r '.secret' <<<"$KEY_RESPONSE")
```

The key-create response includes metadata and the one-time secret. A representative response shape is:

```json
{
  "api_key": {
    "id": "<key-uuid>",
    "key_prefix": "omni_v1_...",
    "name": "Demo knowledge search",
    "scopes": ["knowledge:read", "knowledge:write", "search:read"],
    "workspace_id": null,
    "expires_at": "<timestamp>",
    "revoked_at": null,
    "last_used_at": null,
    "created_at": "<timestamp>"
  },
  "secret": "omni_v1_<one-time-secret>"
}
```

Do not put this organization integration key in browser JavaScript. It authenticates an organization or optional workspace integration. An optional server-configured end-user token can establish identity, but does not provide document-level permissions. See [verified user identity](../security/user-identity.md).

## Create a knowledge base, upload, and wait for processing

The sample file is [`examples/refund-policy.md`](https://github.com/Gashaw512/OmniMind/blob/master/examples/refund-policy.md). Run the upload command from the repository root.

```bash
KB_RESPONSE=$(curl -fsS http://localhost:8000/v1/knowledge-bases \
  -H "Authorization: Bearer $OMNIMIND_API_KEY" \
  -H 'Content-Type: application/json' \
  -d '{"name":"Northwind customer policies","description":"Approved customer-facing policy text"}')
KB_ID=$(jq -r '.id' <<<"$KB_RESPONSE")

DOC_RESPONSE=$(curl -fsS -X POST \
  "http://localhost:8000/v1/knowledge-bases/$KB_ID/documents" \
  -H "Authorization: Bearer $OMNIMIND_API_KEY" \
  -F 'file=@examples/refund-policy.md')
DOC_ID=$(jq -r '.id' <<<"$DOC_RESPONSE")
```

The upload returns `202 Accepted` with a document status of `queued`. The database stores the version and ingestion job in one transaction. Poll until the worker completes it:

```bash
while :; do
  DOC_STATUS=$(curl -fsS "http://localhost:8000/v1/documents/$DOC_ID" \
    -H "Authorization: Bearer $OMNIMIND_API_KEY")
  STATUS=$(jq -r '.status' <<<"$DOC_STATUS")
  case "$STATUS" in
    completed) printf '%s\n' "$DOC_STATUS"; break ;;
    failed) printf '%s\n' "$DOC_STATUS" >&2; exit 1 ;;
    *) sleep 1 ;;
  esac
done
```

The response contains the document ID, filename, media type, status, processing error (if any), and timestamps. Replacements create another immutable uploaded version; search keeps the prior completed version visible until the replacement finishes successfully.

## Search the indexed text

```bash
curl -fsS http://localhost:8000/v1/retrieval/search \
  -H "Authorization: Bearer $OMNIMIND_API_KEY" \
  -H 'Content-Type: application/json' \
  -d "{\"query\":\"refund request 30 calendar days\",\"knowledge_base_ids\":[\"$KB_ID\"],\"limit\":5}"
```

For the included sample document, a representative result is:

```json
{
  "results": [
    {
      "document_id": "<document-uuid>",
      "knowledge_base_id": "<knowledge-base-uuid>",
      "filename": "refund-policy.md",
      "chunk_id": "<chunk-uuid>",
      "chunk_index": 0,
      "content": "Customers may request a refund within 30 calendar days of purchase...",
      "score": 0.6
    }
  ]
}
```

IDs and score are illustrative; the response returns actual database IDs and PostgreSQL rank values. Search is PostgreSQL full-text keyword retrieval. It does not call an LLM or produce a generated answer. Results are restricted by API-key scope and PostgreSQL organization/workspace RLS. Fine-grained user, group, and document ACL filtering is not implemented yet.

## Clean up

Revoke the temporary integration key with `DELETE /v1/api-keys/{id}`. Stop the stack with `docker compose down`; this preserves named data volumes. `docker compose down -v` also removes local database and uploaded files.
