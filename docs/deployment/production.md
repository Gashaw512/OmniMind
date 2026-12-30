# Production deployment direction

Production deployment remains planned. Keep API and worker processes stateless, use PostgreSQL as the source of truth, and move originals to tenant-aware S3-compatible object storage when ingestion lands. Add health probes, connection limits, migrations as a controlled release step, OpenTelemetry, backups, and tested restore procedures before a production claim.

