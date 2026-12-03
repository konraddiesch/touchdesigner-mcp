---
description: Use when driving a running TouchDesigner instance through the
  touchdesigner MCP server — inspecting nodes, reading and setting parameters,
  wiring chains, checking errors, capturing TOP output, or persisting .tox/.toe
  files. Covers the live-session tools (touchdesigner_*) and the operator
  documentation tools (touchdesigner-wiki_*).
name: touchdesigner-mcp
---

## Client integration

Use the connected TouchDesigner server's tools by logical name; discover the actual client namespace instead of constructing a Claude tool prefix. Slash-command examples also work as natural-language requests for the named skill. After any network mutation, read back affected parameters, check `get_td_node_errors`, and inspect `get_top_image` for TOP output when relevant. Do not rely on a post-tool hook to remind you.

# TouchDesigner MCP playbook

A general playbook for controlling a **running** TouchDesigner instance through the `touchdesigner` MCP server (WebServer DAT on port 9981 by default). The TD GUI and the agent share one live state. Nothing is persisted unless explicitly saved via script.

## Operating rules (hard)

These govern *how* the tools are used, independent of what is being built. They follow from TD's cost model, which is asymmetric: tree traversal is cheap (C++), **per-parameter work is expensive**, and every `execute_python_script` runs on — and blocks — the UI thread.

1. **One node, one level, one query.** Inspect a single node with `get_td_node_parameters`, one directory with `get_td_nodes`, or one level of wiring with `get_td_network`. Read the answer, then choose the next call. A vague request is answered by narrowing the query and asking one question — never by widening the query to "get the whole picture".
2. **No project-wide scans.** Never iterate all nodes × all pars, never `o.pars()` / `.expr` loops across the project, never `get_td_node_errors` on the project root. If a real inventory is needed, scope it to one COMP and say what you are doing, or ask the user to run the project's own scan script in the Textport.
3. **`execute_python_script` is a write channel, not an exploration tool.** Reading through it is still a scan (rule 2). Prefer `get_td_nodes`, `get_td_node_parameters`, `get_td_network`, `get_top_image`. Read wiring with `get_td_network`; write wiring with the connector arrays.
4. **One change per step, verified.** One create / edit / delete → one read-back (`get_td_node_parameters` or `get_td_node_errors` on the parent) → then the next step. Do not bundle changes to save a round trip.
5. **Bulk edits need a guard and a batch size.** More than ~10 pars: one COMP at a time, `allowCooking = False` on the enclosing COMP while writing, re-enable, verify. Assigning `.file` on a `moviefileinTOP` opens that clip immediately — never write media pars blind.
6. **Ask before delete, overwrite or save** — including nodes you created yourself earlier in the same session.
7. **A permission error ends the attempt.** `Permission.DeclinedError` / `deny` means this agent must not write to TD: stop and hand the change to the user or to the writing agent. Never reroute it through `bash`, a different tool name, or a subagent.
8. **Project rules win.** If the project carries an `AGENTS.md`, it overrides this skill's defaults. Read it before the first edit and treat it as a boundary for the *next call*, not as background reading — quoting a rule and then breaking it counts as a violation.

### UI thread (hard rule)

- **Never block the TD UI thread unasked.** `execute_python_script` runs on the UI thread;
  only call it when the user explicitly asks for that specific call. One call per step,
  **never parallel**, no loops over nodes/pars/channels.
- **Never run `td_path_scan.py` or any project-wide / whole-network scan through MCP.**
  The scan is **Textport-only and user-run**; if it is needed, ask the user to run it in the
  Textport, otherwise report "not run".
- **Scans are ultima ratio, not a tool.** Exhaust every other path first — `get_td_info`,
  `get_td_node_parameters`, `get_td_node_errors` on one node, `get_top_image`, repo-side
  `check_paths`, or the user's Textport. If a scan is still unavoidable, **stop and ask the
  user before**; name what you tried and why nothing else works. Never run it yourself.
- No exceptions and no rationale overrides. If unsure: stop and ask.

## Tool namespaces — never mix them

| Need | Prefix | Example |
|---|---|---|
| Live TD session (nodes, params, errors, screenshots) | `touchdesigner_*` | `touchdesigner_get_td_nodes` |
| Operator documentation | `touchdesigner-wiki_*` | `touchdesigner-wiki_get_operator` |

Some projects register additional TD-related MCP servers (e.g. `chan-tools_*` for `.chan` recordings). Check the available tool list and never mix namespaces.

If tool parameters are unclear, call `touchdesigner_describe_td_tools` — it returns a self-describing manifest of all TD tools.

## Cheatsheet

| Task | Tool | Key inputs |
|---|---|---|
| Connection check | `get_td_info` | `detailLevel: "minimal"` |
| List / find nodes | `get_td_nodes` | `parentPath`, `pattern` (name glob), `limit`, `includeProperties: false` |
| Read wiring | `get_td_network` | `parentPath`, `pattern`, `includeExternal: false`, `maxNodes` |
| Read parameters | `get_td_node_parameters` | `nodePath`, `detailLevel: "summary"` |
| Set parameters | `update_td_node_parameters` | `nodePath`, `properties` (exact par names!) |
| Create node | `create_td_node` | `parentPath`, `nodeType` (e.g. `noiseTOP`), `nodeName` |
| Delete node | `delete_td_node` | `nodePath` — confirm with user first |
| Call Python method on a node | `exec_node_method` | `nodePath`, `method` (e.g. `save`), `args` |
| Run Python in TD | `execute_python_script` | `script` — keep short, needs user approval |
| Errors + warnings (recursive) | `get_td_node_errors` | `nodePath` (use the parent COMP) |
| Visual check | `get_top_image` | `nodePath`, `maxSize: 512` |
| Python class help | `get_td_classes`, `get_td_class_details`, `get_td_module_help` | `className` |

Node types always carry the family suffix: `noiseTOP`, `constantCHOP`, `textDAT`, `containerCOMP`, `blurTOP`. Before building with an unfamiliar operator, check `touchdesigner-wiki_get_operator`. Read-only tools are cheap — prefer one more read over one guess.

## Golden loop (every change)

1. **Locate** — `get_td_nodes` on the parent path, and `get_td_network` to see how its children are already wired. NEVER guess node paths or names.
2. **Read** — `get_td_node_parameters` before updating; reuse the exact parameter names returned.
3. **Edit** — one logical change at a time (`create_td_node` / `update_td_node_parameters` / `execute_python_script`).
4. **Verify** — `get_td_node_errors` on the parent COMP; `get_top_image` (`maxSize: 512`) only when the visual result matters.
5. **Persist** — only if the change should survive a TD restart (see Persistence). Ask the user first.

## Workflows

### 1. Preflight & connection troubleshooting

1. Call `get_td_info` with `detailLevel: "minimal"` (reports TD version, API version).
2. Verify the RIGHT PROJECT is open: `get_td_nodes parentPath="/project1" limit=25` (adjust the root name if different). Confirm the expected top-level COMPs are present. If it looks like a scratch/default project or the wrong file, STOP and ask the user to open the intended project BEFORE any edit.
3. On `ECONNREFUSED` → report (in the user's language) that TouchDesigner must be running with `mcp_webserver_base.tox` imported and port 9981 reachable — the component ships with each `touchdesigner-mcp` release, and a checkout of this repository keeps it at `td/mcp_webserver_base.tox`. Then stop and wait. Do NOT retry in a loop (failed checks are cached ~60s).
4. `ETIMEDOUT` → TD is busy or its UI thread is blocked (possibly a long script). Ask the user before retrying.
5. If a response appends "Update Recommended" or an API-version error: the webserver component and MCP server have different API generations. Minor mismatch → inform the user, continue. Major mismatch → stop; the user must re-download `touchdesigner-mcp-td.zip` from the touchdesigner-mcp releases and re-import `mcp_webserver_base.tox`.

### 2. Explore a network safely

1. `get_td_nodes parentPath="/project1" limit=30` — note the names, then drill down only as far as needed.
2. Filter by name: `pattern="*audio*"` (matches node names only).
3. Find by operator type with **one** type-filtered `findChildren(type='…')` on the COMP you are working in — result names only, no par iteration, never on the project root (rules 1–3).
4. Set `includeProperties: true` only for the single node being edited.

### 3. Parameter edit loop

1. `get_td_node_parameters nodePath="/project1/..." detailLevel="summary"` — note exact par names and current values.
2. `update_td_node_parameters` with only the pars you intentionally change. Pulse-type pars are not booleans — trigger them via `exec_node_method` (`method: "press"` on the par) if needed.
3. `get_td_node_errors` on the parent. 4. Screenshot if visual. 5. Persist or state clearly that the change is session-only.

### 4. Build and wire a node chain

1. Ensure the parent COMP exists (`get_td_nodes`); create with `create_td_node nodeType="containerCOMP"` if not.
2. Create each node; TD may rename duplicates (`noise1` → `noise2`) — always use the names returned by `create_td_node`.
3. Read the existing wiring with `get_td_network` on the parent COMP before changing it, so you connect into the right inputs instead of duplicating a wire. Wire only after all nodes exist:

```python
op("/project1/sandbox/noise1").outputConnectors[0].connect(
	op("/project1/sandbox/level1")
)
```

4. Lay out for readability (`nodeX`, `nodeY`), then `get_td_node_errors` on the parent, then screenshot the terminal TOP.

### 5. Load and save components (.tox)

- Load into a parent COMP (ask the user first): `exec_node_method` on the target parent, `method="loadTox"`, `args=["<abs path>.tox"]` — API: `COMP.loadTox(filepath, unwired=False, pattern=None, password=None)`.
- Save a component: `exec_node_method` `nodePath="<comp>"`, `method="save"`, `args=["<abs path>.tox"]` (`OP.save(filepath)`; TOPs save images with the same method).
- Follow the project's own naming/location conventions (check the project's `AGENTS.md` / existing files).

### 6. Project persistence (CRITICAL)

The live session is RAM. Save explicitly, with the user's confirmation:

- Main project, routine save → `project.save()` **without** a path. This is TD's plain *Save* and increments the numbered filename, preserving the save-history chain (`Project_Class`: "the default/current filename is incremented and used"). Never present the increment as broken.
- An explicit path is a deliberate Save-As/branch: exactly that file is written, but the increment chain resets to `<project>.1.toe` (observed 2026-12-02). Use it only when the user explicitly wants a new artifact/branch; confirm first.
  - If the project references external `.tox` files, `project.save(path, saveExternalToxs=True)` also writes those `.tox` files.

**Numbered `.toe` files are TouchDesigner's own save history — expected, not debris.**

- Preferences → General → *Increment Filename when Saving* (on by default): "the name of your `.toe` file will have a number suffix that increments every time you save the file. This does not happen with Save As, only with Save." With *Copy to Backup Folder* the older versions move into `Backup/` beside the project; *Create Link Filename when Saving* keeps the un-numbered `project.toe` mirroring the most recent save.
- Docs, *Troubleshooting in TouchDesigner*: "every time you save your project, an incremented version is saved in your work folder and the prior file placed in the Backup folder. This ensures that you can jump back to previous working versions." That chain is the user's rollback path.
- Therefore: **never delete, prune, rename or "clean up" `project.N.toe`, `Backup/`, or `CrashAutoSave*`** — not even when they look like duplicates of the open project. Do not call them junk, leftovers or anomalies, and do not offer to remove them; act only if the user explicitly asks.
- Being gitignored is a version-control decision (one canonical `.toe` in git), **not** a statement that the files are disposable. Read the project's `.gitignore` to learn which name is canonical, not which files are rubbish.

### 7. Error triage

- `get_td_node_errors` checks errors AND warnings, recursively. Warnings = missing files, dangling references, shader failures — treat as broken.
- Red errors on the MCP webserver component (`mcp_webserver_base`) are the user's setup domain: report, don't touch.
- After 2 failed attempts at the same fix: stop and ask the user.

## Python recipes (keep them SHORT — they block the TD UI thread)

```python
# find nodes by operator type (recursive)
[(c.name, c.path) for c in op("/project1").findChildren(type="noiseTOP")]

# wire output 0 of A into first input of B
op("/project1/sandbox/noise1").outputConnectors[0].connect(
	op("/project1/sandbox/level1")
)

# disconnect an input
op("/project1/sandbox/level1").inputConnectors[0].disconnect()

# batch parameter set, guarded
for c in op("/project1/sandbox").children:
	if "opacity" in c.par:
		c.par.opacity = 0.5

# tidy network layout
n = op("/project1/sandbox/noise1")
n.nodeX, n.nodeY = 0, 0

# save component as .tox / routine project save (increments the chain)
op("/project1/sandbox").save("/abs/path/component.tox")
project.save()
```

## Anti-patterns (do NOT)

Especially costly with fast/compact models — follow these strictly:

- ❌ Guess node paths, names, or parameter names → read first.
- ❌ Mix tool namespaces (`touchdesigner_*` vs `touchdesigner-wiki_*` vs project-local servers).
- ❌ Dump whole networks or raw verbose JSON → `detailLevel: "summary"`, `limit`, `pattern`; `get_td_network` reads exactly one COMP level, never the project.
- ❌ Retry failed connections in a loop.
- ❌ Long or blocking scripts (no `time.sleep` loops, no infinite loops, no heavy file I/O).
- ❌ Delete or overwrite nodes/files without explicit user confirmation.
- ❌ Treat numbered `.toe` files, `Backup/` or `CrashAutoSave*` as junk to tidy up — that is TD's documented save history (see Persistence). Never propose deleting them.
- ❌ Batch many blind edits → one change, verify, then the next.
- ❌ Use `execute_python_script` to look around, to read many pars "in one go", or to discover wiring — it is a write channel and it blocks the UI thread (rules 2–3). Use `get_td_network` for wiring.
- ❌ Answer an unclear request with a broader query instead of one narrow query plus one question.
- ❌ Retry a call that was interrupted, denied or declined, expecting a different result — re-read the rule that stopped you.
- ❌ Quote a project rule (from `AGENTS.md`) and then act against it in the next call.
