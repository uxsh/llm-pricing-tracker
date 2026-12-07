---
applyTo: "src/dashboard/**"
---

# BI Instructions

- Query analytical SQL views in DuckDB; never read raw source files or fetch from APIs.
- Cache expensive analytical queries, and invalidate or scope the cache using the underlying snapshot/data version.
- Present clean KPI cards and legible, labeled charts with clear units and definitions.
- Keep workload assumptions visible and make comparisons exclude free-tier and meta-router entries unless specifically selected.
- Handle empty query results and missing values clearly.
