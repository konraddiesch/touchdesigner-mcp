---
description: TouchDesigner MCP task — preflight + safe golden-loop workflow in the td agent
agent: td
---

TouchDesigner MCP task: $ARGUMENTS

Steps:
1. Load the `touchdesigner-mcp` skill.
2. Preflight: `touchdesigner_get_td_info` (detailLevel minimal), then confirm the right project is open.
3. Execute the task following the skill's golden loop: locate → read → edit → verify → persist. Read the target COMP's wiring with `get_td_network` before and after graph changes. Ask before any delete, overwrite, or save.
4. For graph/COMP/persistence changes, after verifying your own work, spawn `td-reviewer` directly with the manifest (task, target COMP, expected nodes/edges/connector indices/pars, acceptance check, and your verification evidence). Triage its verdict: `CHANGES_REQUIRED` → fix and re-review (at most 2 `td-reviewer` audits in total); `APPROVED_WITH_NITS` → list the nits; `APPROVED` → done. Never ignore a finding. A `BLOCKED` audit or failed spawn is an open block, not done — resolve it or report it with the reason. `/td-review` is only a manual audit command.
5. Report what changed (node paths, parameters, verification result, reviewer verdict) and whether anything still needs to be persisted.
