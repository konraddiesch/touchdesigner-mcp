# opencode harness (local, not part of the shipped plugin)

Personal [opencode](https://opencode.ai) configuration for driving a live TouchDesigner
instance through this repository's MCP server. Nothing in here is packaged for Codex or
Claude — `npm run plugin:sync` copies only `plugin/touchdesigner/skills/`, and these files
use opencode frontmatter (`mode`, `temperature`, `permission`, `agent`) that no other
client understands. The directory exists so the harness has a versioned home next to the
skill it drives.

| File | Installed as |
|---|---|
| `agents/td.md` | `~/.config/opencode/agent/td.md` — primary agent, preflight + golden loop, `ask` on delete/script |
| `commands/td.md` | `~/.config/opencode/command/td.md` — `/td <task>`, runs in the `td` agent |
| `instructions/td-always.md` | referenced from `opencode.jsonc` → `"instructions"`: ambient TD rules that apply in **every** agent and mode, including the built-in `plan` agent |

## Install (symlinks, so edits here take effect immediately)

```bash
ln -sfn "$PWD/opencode/agents/td.md"   ~/.config/opencode/agent/td.md
ln -sfn "$PWD/opencode/commands/td.md" ~/.config/opencode/command/td.md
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

Verified live: with the rules in place the `build` agent's catalog held exactly the
nine read-only TD tools. Changing the agent frontmatter needs an opencode restart;
changing `opencode.jsonc` is picked up without one.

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
