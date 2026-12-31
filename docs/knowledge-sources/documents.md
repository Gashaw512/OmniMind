# Document knowledge bases

The current knowledge source is an uploaded document collection inside a knowledge base. Knowledge bases and documents carry organization ownership and use the existing PostgreSQL RLS and workspace scope derived from the caller's API key.

## Upload and processing

`POST /v1/knowledge-bases/{id}/documents` accepts multipart field `file`. The API checks the extension, size, PDF signature or Office ZIP package, calculates a SHA-256 duplicate key, and stores the file under an opaque tenant-prefixed local object path. Re-uploading identical bytes into the same knowledge base returns the existing document. Processing extracts PDF, DOCX, TXT, Markdown, CSV, or XLSX content, normalizes whitespace, splits it into overlapping chunks, and updates the document status.

Statuses are `queued`, `processing`, `completed`, and `failed`. Use `GET /v1/documents/{id}` or list documents under the knowledge base. `POST /v1/documents/{id}/reindex` creates a new processing generation for the newest version. `GET /v1/documents/{id}/versions` lists uploaded revisions. To replace a document, upload to the same knowledge-base endpoint with the `document_id` multipart field. A newly uploaded version is not published to search until processing succeeds; a failed replacement leaves the last completed version searchable. `DELETE /v1/documents/{id}` removes its versions, chunks, and stored files.

The API stores an ingestion job in PostgreSQL in the same transaction as the document version, then a separate worker claims jobs with `FOR UPDATE SKIP LOCKED` leases. Failed processing retries with bounded exponential backoff; an expired lease makes interrupted work eligible again. The local filesystem adapter is shared by API and worker through a persistent Docker volume. Scanned PDFs without extractable text and authenticated sources are not supported yet. Embeddings and semantic search are also not implemented.

## Search

`POST /v1/retrieval/search` requires `search:read`. It uses PostgreSQL `simple` full-text search over completed chunks and returns the matched text and document provenance. Organization, workspace, and RLS restrictions are applied by the database. `knowledge_base_ids` optionally narrows the search; `limit` is 1–20.

This first retrieval path is keyword-based. It does not generate a natural-language answer or citations in an assistant response. Those require the later model gateway and assistant milestones.
