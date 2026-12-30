# Document knowledge bases

The current knowledge source is an uploaded document collection inside a knowledge base. Knowledge bases and documents carry organization ownership and use the existing PostgreSQL RLS and workspace scope derived from the caller's API key.

## Upload and processing

`POST /v1/knowledge-bases/{id}/documents` accepts multipart field `file`. The API checks the extension, size, PDF signature or Office ZIP package, calculates a SHA-256 duplicate key, and stores the file under an opaque tenant-prefixed local object path. Re-uploading identical bytes into the same knowledge base returns the existing document. Processing extracts PDF, DOCX, TXT, Markdown, CSV, or XLSX content, normalizes whitespace, splits it into overlapping chunks, and updates the document status.

Statuses are `queued`, `processing`, `completed`, and `failed`. Use `GET /v1/documents/{id}` or list documents under the knowledge base. `POST /v1/documents/{id}/reindex` reruns extraction; `DELETE /v1/documents/{id}` removes the document, chunks, and local object.

The implementation uses FastAPI background tasks and the local filesystem adapter today. The task is not durable across process restarts and does not yet support automatic retry. Production scale requires the planned retryable worker and a protected S3-compatible object store adapter. Scanned PDFs without extractable text and authenticated sources are not supported yet. Embeddings and semantic search are also not implemented.

## Search

`POST /v1/retrieval/search` requires `search:read`. It uses PostgreSQL `simple` full-text search over completed chunks and returns the matched text and document provenance. Organization, workspace, and RLS restrictions are applied by the database. `knowledge_base_ids` optionally narrows the search; `limit` is 1–20.

This first retrieval path is keyword-based. It does not generate a natural-language answer or citations in an assistant response. Those require the later model gateway and assistant milestones.
