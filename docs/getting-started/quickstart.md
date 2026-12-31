# Connect a document and search it

This quickstart uses the Compose services. Start with [installation](installation.md), then create an organization using the bootstrap credential:

```bash
curl -X POST http://localhost:8000/v1/organizations \
  -H "X-OmniMind-Bootstrap-Key: $OMNIMIND_BOOTSTRAP_API_KEY" \
  -H 'Content-Type: application/json' \
  -d '{"name":"Acme","slug":"acme","owner_email":"owner@example.com","owner_name":"Owner"}'
```

Save the returned `api_key` securely. It is shown once. Create a key with the knowledge and search scopes:

```bash
curl -X POST http://localhost:8000/v1/api-keys \
  -H "Authorization: Bearer $OMNIMIND_API_KEY" \
  -H 'Content-Type: application/json' \
  -d '{"name":"Knowledge integration","scopes":["knowledge:read","knowledge:write","search:read"]}'
```

Create a knowledge base and upload a file:

```bash
curl -X POST http://localhost:8000/v1/knowledge-bases \
  -H "Authorization: Bearer $OMNIMIND_API_KEY" \
  -H 'Content-Type: application/json' \
  -d '{"name":"Company policies"}'

curl -X POST http://localhost:8000/v1/knowledge-bases/KB_ID/documents \
  -H "Authorization: Bearer $OMNIMIND_API_KEY" \
  -F 'file=@refund-policy.pdf'
```

The upload returns HTTP 202 and a document ID. The Compose worker processes the persisted job; poll `GET /v1/documents/{document_id}` until status is `completed` or `failed`. Search indexed content:

```bash
curl -X POST http://localhost:8000/v1/retrieval/search \
  -H "Authorization: Bearer $OMNIMIND_API_KEY" \
  -H 'Content-Type: application/json' \
  -d '{"query":"refund eligibility and time limits","knowledge_base_ids":["KB_ID"],"limit":5}'
```

Each result includes the document ID, filename, chunk ID, chunk index, extracted text, and rank score. This is evidence retrieval, not generated chat. Supported types are PDF, DOCX, TXT, Markdown, CSV, and XLSX. The default upload limit is 25 MiB (`OMNIMIND_MAX_UPLOAD_BYTES`).
