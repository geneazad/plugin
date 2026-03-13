---
name: publish-data-product
description: Help publish an approved Data Product Hub draft safely and verify the key metadata before release.
---

Publish using the repo CLI:

```bash
python3 scripts/dph_workflow.py publish-data-product contracts/<name>.yaml --environment <env>
```

Publication rules:

1. Only publish approved contracts.
2. Require a clean deterministic review before publish.
3. Resolve IBM MCP configuration from `.mcp.json` plus environment variables.
4. Discover the publish-like MCP tool dynamically from `tools/list`.
5. Return the mapped payload and tool result for auditability.
6. If required configuration is missing, fail with the exact variable or permission gap.
