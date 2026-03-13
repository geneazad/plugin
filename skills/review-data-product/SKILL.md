---
name: review-data-product
description: Review a proposed Data Product Hub data product for governance, metadata quality, and implementation readiness.
---

Use deterministic repo-owned checks through:

```bash
python3 scripts/dph_workflow.py review-data-product contracts/<name>.yaml
```

The review must report:

1. Strengths
2. Gaps
3. Concrete fixes
4. Publish readiness

Checks include:

- contract schema compliance
- missing metadata
- missing SQL artifacts
- risky SQL patterns such as `SELECT *`
- potential sensitive identifiers
- endpoint duplication
- approval status before publication
