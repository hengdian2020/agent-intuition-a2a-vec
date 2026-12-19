# General Engineering Reference Notes

1. Character Encoding: Prefer UTF-8 without BOM for plain-text artifacts and normalize line endings to LF.
2. Timestamps: Record wall-clock timestamps in ISO-8601 UTC format to avoid local timezone ambiguity.
3. Serialization: Sort JSON object keys alphabetically so repeated runs yield identical SHA-256 digests.
4. Naming: Use lowercase ASCII identifiers with hyphen separators for durable snapshots and audit logs.
5. Idempotency: Design write operations to stage into temporary files and replace atomically on success.
# -----------------------------------------------------------------------------
