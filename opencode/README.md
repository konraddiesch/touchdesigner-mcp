# opencode harness (local, not part of the shipped plugin)

Personal [opencode](https://opencode.ai) configuration for driving a live TouchDesigner
instance through this repository's MCP server. Nothing in here is packaged for Codex or
Claude — `npm run plugin:sync` copies only `plugin/touchdesigner/skills/`, and these files
use opencode frontmatter (`mode`, `temperature`, `permission`/`permissions`, `agent`)
that no other client understands. The directory exists so the harness has a versioned
home next to the skill it drives.

| File | Installed as |
|---|---|
| `agents/td.md` | `~/.config/opencode/agent/td.md` — primary agent, preflight + golden loop, `ask` on delete/script, spawns `td-reviewer` after graph/COMP/persistence changes |
| `agents/td-reviewer.md` | `~/.config/opencode/agent/td-reviewer.md` — read-only live-state auditor (TD get/describe/wiki + Code Mode only; no writes, no shell) |
| `commands/td.md` | `~/.config/opencode/command/td.md` — `/td <task>`, runs in the `td` agent |
| `commands/td-review.md` | `~/.config/opencode/command/td-review.md` — `/td-review <task>`, runs in the `td-reviewer` agent |
| `skills/td-conventions/SKILL.md` | `~/.config/opencode/skills/td-conventions/` — the rulebook (`SKILL.md` + `references/`) `td-reviewer` audits against and `td` builds to |
| `instructions/td-always.md` | referenced from `opencode.jsonc` → `"instructions"`: ambient TD rules that apply in **every** agent and mode, including the built-in `plan` agent |

## Install (symlinks, so edits here take effect immediately)

```bash
ln -sfn "$PWD/opencode/agents/td.md" ~/.config/opencode/agent/td.md
ln -sfn "$PWD/opencode/agents/td-reviewer.md" ~/.config/opencode/agent/td-reviewer.md
ln -sfn "$PWD/opencode/commands/td.md" ~/.config/opencode/command/td.md
ln -sfn "$PWD/opencode/commands/td-review.md" ~/.config/opencode/command/td-review.md
ln -sfn "$PWD/opencode/skills/td-conventions" ~/.config/opencode/skills/td-conventions
```

The `touchdesigner-mcp` skill itself is packaged content and lives in the plugin source:
`plugin/touchdesigner/skills/touchdesigner-mcp/SKILL.md`, symlinked to
`~/.config/opencode/skills/touchdesigner-mcp/SKILL.md`.

`instructions/td-always.md` is **not** symlinked — opencode only reads instruction
files that are referenced from the config, so `~/.config/opencode/opencode.jsonc`
carries the absolute path directly:

```jsonc
"instructions": [
  "/mnt/c/Code/touchdesigner-mcp/opencode/instructions/td-always.md"
]
```

It is deliberately short: it only holds the trigger ("load the skill before the first
TD call"), the non-negotiables (preflight, golden loop, token discipline, safety,
persistence) and the read-only rule for plan mode. The detailed playbook stays in the
skill, and the agent-specific bits (temperature, `ask` permissions) stay in
`agents/td.md` — so the three files do not drift apart.

## Permissions — TD writes only from the `td` agent

`~/.config/opencode/opencode.jsonc` carries a global, fail-closed rule set:

```jsonc
"permission": {
  "touchdesigner_*": "deny",        // catch-all, must come first (last match wins)
  "touchdesigner_get_*": "allow",   // get_td_info, get_td_nodes, get_top_image, ...
  "touchdesigner_describe_*": "allow",
  "touchdesigner-wiki_*": "allow"
}
```

Only `agents/td.md` overrides it: its V2 `permissions` list allows the whole
`touchdesigner_*` family, then pulls `delete_td_node` and `execute_python_script`
back to `ask` (last matching rule wins). Agent rules are merged over the global
ones, so every other agent — `build`, `plan`, `general`, `explore`, subagents — gets
the read-only set and never sees `create_td_node`, `update_td_node_parameters`,
`delete_td_node`, `exec_node_method` or `execute_python_script` in its tool list.

`agents/td-reviewer.md` is the read-only counterpart. Its `permissions` list denies
everything, then re-allows `read`/`glob`/`grep`/`skill` and Code Mode (`execute`,
additionally allowed for scripted reads; it also exposes raw `fetch` — the prompt
restricts it to the TD MCP namespaces). The TD families it re-allows are only the
already-globally-allowed `touchdesigner_get_*`, `touchdesigner_describe_*` and
`touchdesigner-wiki_*`; there is deliberately no `touchdesigner_*` allow, because that
would re-open the write tools. `shell`, `edit`, `subagent`, `webfetch` and `websearch`
stay denied by the catch-all, and `.env*` reads are denied explicitly. The list must also
re-open `external_directory`: the deny-all catch-all matches that action too, and without
a later allow it would hide the skill's `references/` (symlinked out of this repo) and any
`AGENTS.md` outside the session Location. Code review remains `reviewer`; `td-reviewer`
only audits the live TD state.

`agents/td.md` uses the same native V2 `permissions` list. Besides the TD rules above,
it allows exactly one child: `subagent: *` is denied, then `subagent: td-reviewer` is
allowed (last match wins, the same shape as `developer` → `reviewer`). A V1
`permission` map cannot coexist with the list — OpenCode reads a Markdown agent as one
format — so the frontmatter was converted wholesale.

Graph/COMP/persistence changes now spawn `td-reviewer` automatically after the `td`
agent's own verification. The handoff manifest carries the task, target COMP, expected
nodes/edges/connector indices/parameters, acceptance check and the agent's evidence
(`get_td_network` before/after, parameters, errors, screenshot when visual). The `td`
agent triages the verdict: `CHANGES_REQUIRED` → fix, re-verify and re-review (at most 2
`td-reviewer` audits in total), `APPROVED_WITH_NITS` → report the nits, `APPROVED` →
done. A `BLOCKED` audit or a failed spawn is reported as an open block, never as done.
`/td-review` remains the manual audit entry point, not the normal loop. Code/DAT/Python
work stays with `developer`/`reviewer`; `td` cannot spawn them, so it hands that back to
the user. Because `td` is a primary agent, this spawn needs no `subagent_depth` bump;
the depth-2 setting exists for `developer` → `reviewer`.

Verified live: with the rules in place the `build` agent's catalog held exactly the
read-only TD tool set. Changing the agent frontmatter needs an opencode restart;
changing `opencode.jsonc` is picked up without one.

Verified in an isolated opencode instance (`XDG_CONFIG_HOME` copy, `--standalone`):
the `td` and `td-reviewer` frontmatters resolve with the rules above. For `td`, the
merged list leaves `create_td_node`/`update_td_node_parameters`/`exec_node_method`
allowed, `delete_td_node` and `execute_python_script` at `ask`, and `subagent` denied
except for `td-reviewer`; `mode: primary` and the description are preserved. For
`td-reviewer`, effective decisions deny `shell`, `edit`, `subagent`, `webfetch`,
`websearch`, every TD write tool and `.env*` reads, and allow the TD read families
(`get_*`/`describe_*`/wiki) plus `read`/`glob`/`grep`/`skill` and Code Mode. Loading
it in the real session still needs the symlink above and an opencode restart.

Adding the `instructions` entry was picked up mid-session as well (the file was injected
into the running session without a restart). If a new or moved file does not show up,
restart opencode — and note that the skill text is re-read per session either way.

## Conventions — the rulebook `td-reviewer` audits against

`skills/td-conventions/` is a reviewable rulebook, not prose: every rule has an id, a check
a tool can answer, a provenance tag and a default severity. `td` builds to it and
`td-reviewer` cites it — a finding without a rule id is only an `observation` at `nit`.

It is a baseline, not an override: the project's own `AGENTS.md` — especially its
`Review Focus` section — wins, and a baseline rule that conflicts with a project rule is
not reported.

Provenance tags decide how much weight a rule carries: `[doc]` means the official
TouchDesigner documentation states it, `[project]` a verified practice from a real project,
`[observed]` measured behaviour that is undocumented. Severity follows from that,
conservatively — `blocker` only for `[doc]`-backed hard failures that break the network or
its portability, for project rules declared blocking, and for the two rules the baseline
marks on measured blast radius (P4, P5); an `[observed]`-only rule defaults to `should-fix`
and never blocks.

The limit is the live read surface. By default `get_td_node_parameters` returns only
`par.eval()` values (`td/modules/mcp/services/api_service.py`, `_get_node_properties`), so a
constant and a bound parameter look identical. Pass `includeParameterModes: true` to add a
`parameterModes` map with each parameter's `mode` and its `expr`, `bindExpr`, `bindMaster`,
`exportOP` and `exportSource`, read without evaluating the parameter; an absent entry means
the wiring could not be read. Display/render flags and cooking state remain unreadable, so a
rule that needs them is reported as an `evidence gap`, never guessed; those rules still need
manifest evidence from the caller.

## Runtime wiring (one directory — this clone *is* the server)

TouchDesigner loads the component `/mcp_webserver_base`, whose `externaltox` par points at
`td/mcp_webserver_base.tox` **in this clone**:

```
externaltox = /Users/konraddiesch/Code/touchdesigner-mcp/td/mcp_webserver_base.tox
```

`td/import_modules.py` derives the module path from it
(`os.path.dirname(externaltox) + "/modules"`), so this checked-out source is the running
server — there is no extract copy and no symlink to keep in sync. The old
`~/TouchDesigner/touchdesigner-mcp` (a symlink to `td/` for one afternoon) and
`touchdesigner-mcp.extract-v2.1.0` were removed on 2026-10-18, and the par value was
persisted by saving the main `.toe` with `project.save()` (no path; increments the numbered chain).

Two consequences:

- Editing a module here changes what a **fresh** import loads, but a running TD keeps the
  already-imported modules in `sys.modules`. Verified re-import recipe:

  ```python
  import sys
  base = op('/mcp_webserver_base')
  for k in list(sys.modules):
      if k.split('.')[0] in ('mcp', 'utils', 'import_modules'):
          del sys.modules[k]
  base.op('import_modules').module.setup()
  import mcp
  print(mcp.__file__)   # -> <clone>/td/modules/mcp/__init__.py
  ```

  Conversely, `git checkout` of another branch does not silently change the running server
  — the switch only becomes live after that re-import.

- Build artifacts required at runtime are gitignored and must exist locally:
  `td/modules/td_server/openapi_server/openapi/openapi.yaml` (bundled spec — copied from the
  `v2.1.0` release, or `npm run gen:openapi` with full `npm ci`) and
  `td/modules/mcp/controllers/generated_handlers.py` (`node td/genHandlers.js`, needs the
  `yaml` + `mustache` packages).
