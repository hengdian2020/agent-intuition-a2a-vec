# General Engineering Reference Notes

1. Character Encoding: Prefer UTF-8 without BOM for all plain-text artifacts and source files. Normalize line endings to LF (\n) when writing cross-platform outputs.
2. Timestamps: Represent wall-clock timestamps in ISO-8601 UTC format (YYYY-MM-DDTHH:MM:SSZ) to avoid local timezone ambiguity during distributed log correlation.
3. Deterministic Serialization: Sort object keys alphabetically and avoid trailing whitespace so repeated runs produce stable byte-level diffs across environments.
4. Resource Hygiene: Close file handles promptly using context managers, avoid leaving temporary s