# opencode harness (local, not part of the shipped plugin)

Personal [opencode](https://opencode.ai) configuration for driving a live TouchDesigner
instance through this repository's MCP server. Nothing in here is packaged for Codex or
Claude — `npm run plugin:sync` copies only `plugin/touchdesigner/skills/`, and these files
use opencode frontmatter (`mode`, `temperature`, `permission`/`permissions`, `agent`)
that no other client understands. The directory exists so the harness has a versioned
home next to the skill it drives.

| File | Installed as |
|---|---|
| `agents/td.md` | `~/.config/opencode/agent/td.md` — primary agent, preflight + golden loop, `ask` on delete/script |
| `agents/td-reviewer.md` | `~/.config/opencode/agent/td-reviewer.md` — read-only live-state auditor (TD get/describe/wiki + Code Mode only; no writes, no shell) |
| `commands/td.md` | `~/.config/opencode/command/td.md` — `/td <task>`, runs in the `td` agent |
| `commands/td-review.md` | `~/.config/opencode/command/td-review.md` — `/td-review <task>`, runs in the `td-reviewer` agent |
| `instructions/td-always.md` | referenced from `opencode.jsonc` → `"instructions"`: ambient TD rules that apply in **every** agent and mode, including the built-in `plan` agent |

## Install (symlinks, so edits here take effect immediately)

```bash
ln -sfn "$PWD/opencode/agents/td.md" ~/.config/opencode/agent/td.md
ln -sfn "$PWD/opencode/agents/td-reviewer.md" ~/.config/opencode/agent/td-reviewer.md
ln -sfn "$PWD/opencode/commands/td.md" ~/.config/opencode/command/td.md
ln -sfn "$PWD/opencode/commands/td-review.md" ~/.config/opencode/command/td-review.md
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

Only `agents/td.md` overrides it (`permission: touchdesigner_*: allow`, then `ask` on
`delete_td_node` and `execute_python_script`). Agent rules are merged over the global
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
stay denied by the catch-all, and `.env*` reads are denied explicitly. Code review
remains `reviewer`; `td-reviewer` only audits the live TD state.

`agents/td.md` still uses the V1 `permission` map. OpenCode reads a Markdown agent as
one format, so adding a V2 `permissions` list to that file would make it read as V2 and
ignore the V1 `permission` map (with a log warning), dropping the TD write rules. The
harness therefore does not add a `subagent` allowlist to `td.md`; the guaranteed
handoff is `/td-review`, which runs in the `td-reviewer` agent. Converting `td.md` to
native V2 `permissions` (which could then allow `subagent: td-reviewer` and deny the
rest) is a separate change.

Verified live: with the rules in place the `build` agent's catalog held exactly the
read-only TD tool set. Changing the agent frontmatter needs an opencode restart;
changing `opencode.jsonc` is picked up without one.

Verified in an isolated opencode instance (`XDG_CONFIG_HOME` copy, `--standalone`):
the `td-reviewer` frontmatter resolves with the rules above; effective decisions deny
`shell`, `edit`, `subagent`, `webfetch`, `websearch`, every TD write tool and `.env*`
reads, and allow the TD read families (`get_*`/`describe_*`/wiki) plus
`read`/`glob`/`grep`/`skill` and Code Mode. Loading it in the real session still needs
the symlink above and an opencode restart.

Adding the `instructions` entry was picked up mid-session as well (the file was injected
into the running session without a restart). If a new or moved file does not show up,
restart opencode — and note that the skill text is re-read per session either way.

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
