---
description: Read-only live TouchDesigner audit — verifies a task's graph, parameters, errors and output in the running session
agent: td-reviewer
---

Live TouchDesigner review: $ARGUMENTS

1. Load skills `touchdesigner-mcp`, `fundamentals` and `td-conventions`; the project's `AGENTS.md` overrides the baseline.
2. Check the handoff contract (task, target COMP, expected nodes/edges/connector indices/parameters, acceptance criterion). If it is missing, report `HANDOFF_INCOMPLETE` before any TD call.
3. Preflight: `touchdesigner_get_td_info` (`detailLevel: "minimal"`); confirm the open project and API `1.8.0`.
4. Audit the named COMP: `get_td_network` on that one COMP (`maxNodes`, `includeExternal` only when expected), `get_td_node_parameters` on the changed nodes with `includeParameterModes: true` and read `parameterModes`, `get_td_node_errors` on the COMP, and `get_top_image` when the result is visual. A rule whose check needs display/render flags or cooking state is an evidence gap, never a guess.
5. Return `VERDICT: APPROVED | APPROVED_WITH_NITS | CHANGES_REQUIRED` with findings ranked `blocker` / `should-fix` / `nit`, each citing its rule id (or `observation`), with the node path and a concrete fix.
