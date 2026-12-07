---
applyTo: "src/pipeline/**"
---

# ETL Instructions

- Keep extraction, transformation, and loading responsibilities separate.
- Make transformation logic pure and deterministic.
- Validate API payloads and normalized records against explicit schemas; surface schema drift rather than silently discarding fields or records.
- Use HTTP timeouts and bounded retries with backoff for transient failures.
- Persist each source response as an immutable snapshot under `data/raw/YYYY-MM-DD/`; never overwrite an existing snapshot.
- Make database writes idempotent using `MERGE` or `INSERT OR REPLACE`, with keys and SCD Type 2 boundaries defined explicitly.
- Do not silently convert missing or malformed pricing values to zero.
