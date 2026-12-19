# General Engineering Reference Notes

1. Character Encoding: Prefer UTF-8 without BOM for all plain-text artifacts and source files. Normalize line endings to LF (\n) when writing cross-platform outputs.
2. Timestamps: Represent wall-clock timestamps in ISO-8601 UTC format (YYYY-MM-DDTHH:MM:SSZ) to avoid local timezone ambiguity during distributed log correlation.
3. Deterministic Serialization: Sort object keys alphabetically and avoid trailing whitespace so repeated runs produce stable byte-level diffs across environments.
4. Resource Hygiene: Close file handles promptly using context managers, avoid leaving temporary scratch files in working directories, and prefer standard library modules when external packages are unnecessary.
5. Numeric Precision: Be mindful of binary floating-point rounding when comparing decimal values; format currency or ratio outputs consistently with fixed precision.
6. Modularity: Keep helper functions small, cohesive, and free of hidden global state so unit checks remain fast and reproducible.
7. Documentation: Record interface assumptions, boundary conditions, and return conventions concisely next to the implementation.

# General Engineering Reference Notes

1. Character Encoding: Prefer UTF-8 without BOM for all plain-text artifacts and source files. Normalize line endings to LF (\n) when writing cross-platform ou  