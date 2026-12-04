# Persistence

Rules S1-S4: where a `.tox`/`.toe` points, what must not be baked into it, and how saving
works. Each rule has a check; a check the live read surface cannot satisfy is an evidence
gap, never a finding. Provenance tags and the severity policy are in `../SKILL.md`.

### S1 — Portable component references

**Rule:** `externaltox` is resolved relative to the `.toe` or the `.tox` according to the
COMP's `relpath` (`inherit` / `project` / `externaltox`); no machine path may appear in any
parameter.
**Why:** A machine path makes the project work on exactly one machine. The resolution rule
is documented; the default of `relpath` is not, so never assume it is relative.
**Check:** `externaltox`, `relpath` and file-valued parameters in the payload.
**Provenance:** [doc] Base COMP, Project Class; [project] `td-dc-visuals/AGENTS.md` (an
`externaltox` that resolves relative to the `.toe` while the file is absent).
**Default:** blocker

### S2 — No machine-specific file parameters in a saved `.tox`

**Rule:** Before saving a `.tox`, clear machine-specific file parameters.
**Why:** A `.tox` travels; the absolute path it was authored with does not, and the
component opens broken on the next machine.
**Check:** file-ish parameters (`file`, `filesource`, `externaltox`) in the payload.
**Provenance:** [project] `td-dc-visuals/AGENTS.md`.
**Default:** should-fix

### S3 — Save history is never touched

**Rule:** Save history is never touched: numbered `project.N.toe`, `Backup/` and
`CrashAutoSave*` are TouchDesigner's incremental save history, never deleted, pruned,
renamed or "tidied". Routine save is `project.save()` **without** a path.
**Why:** The numbered chain is the way back to a previous working version, and an explicit
path is a Save-As that resets the chain to `<project>.1.toe`. That reset is measured, not
documented.
**Check:** What the task promised, and the caller's evidence.
**Provenance:** [doc] Troubleshooting in TouchDesigner, Preferences Dialog, Project Class;
[observed] the explicit-path reset.
**Default:** blocker

### S4 — Re-save the `.toe` after editing a `.tox`

**Rule:** After editing a `.tox`, re-save the main `.toe` so references stay current.
**Why:** The `externaltox` value lives in a parameter inside the `.toe`; saving the `.tox`
alone leaves the `.toe` unchanged, so the project still describes the previous version.
**Check:** What the task promised, and the caller's evidence.
**Provenance:** [project] `td-dc-visuals/AGENTS.md`.
**Default:** should-fix
