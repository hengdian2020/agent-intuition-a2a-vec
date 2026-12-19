# General Engineering Reference Notes

1. Character Encoding: Prefer UTF-8 without BOM for plain-text artifacts and normalize line endings to LF.
2. Timestamps: Record wall-clock timestamps in ISO-8601 UTC format to avoid local timezone ambiguity.
3. Serialization: Sort JSON object keys alphabetically so repeated runs yield identical SHA-256 digests.
4. Naming: Use lowercase ASCII identifiers with hyphen separators for durable snapshots and audit logs.
5. Idempotency: Design write operations to stage into temporary files and replace atomically on success.
6. Portability: Rely on standard library primitives when building verification utilities and CLI tools.
7. Readability: Keep structured logs compact, single-line JSON records with explicit schema versions.
8. Determinism: Pin random seeds explicitly whenever sampling or shuffling is performed in pipelines.
9. Integrity: Verify cryptographic digests before promoting any staged artifact to a shared directory.
10. Isolation: Run untrusted or experimental commands inside dedicated temporary working directories.
11. Observability: Emit structured start and completion events with elapsed wall-clock milliseconds.
12. Hygiene: Clean up ephemeral scratch directories in finally blocks even when a subprocess fails.
# --------------------------------------------------------------------------------------------
