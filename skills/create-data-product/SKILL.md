---
name: create-data-product
description: Create or draft an IBM Data Product Hub data product from a business request. Use when the user wants a new governed metric, API-backed data product, or draft contract.
---

Use the repo CLI instead of free-form file creation:

```bash
python3 scripts/dph_workflow.py create-data-product --request "<business request>"
```

Workflow requirements:

1. Search existing `contracts/*.yaml` for near-duplicates before creating new artifacts.
2. Infer the minimum viable metadata:
   - `name`
   - `description`
   - `owner`
   - `domain`
   - `sharing_policy`
   - `delivery_method`
   - `metric_type`
3. Write:
   - `contracts/<name>.yaml`
   - `metrics/<name>.sql`
4. Default lifecycle status to `draft`.
5. If duplicate detection triggers, stop unless the caller explicitly forces creation.
