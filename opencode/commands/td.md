---
description: TouchDesigner MCP task — preflight + safe golden-loop workflow in the td agent
agent: td
---

TouchDesigner MCP task: $ARGUMENTS

Steps:
1. Load the `touchdesigner-mcp` skill.
2. Preflight: `touchdesigner_get_td_info` (detailLevel minimal), then confirm the right project is open.
3. Execute the task following the skill's golden loop: locate → read → edit → verify → persist. Read the target COMP's wiring with `get_td_network` before and after graph changes. Ask before any delete, overwrite, or save.
4. Report what changed (node paths, parameters, verification result) and whether anything still needs to be persisted.
5. For graph/COMP/persistence changes, hand the live audit to `td-reviewer` with the task, target COMP, expected nodes/edges/connector indices/pars and your verification evidence — or tell the user to run `/td-review` — before reporting done.
