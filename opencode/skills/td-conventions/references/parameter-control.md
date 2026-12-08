# Parameter control

Rules P1-P8: how a COMP exposes control, how consumers reach it, and how parameters are
named and bounded. Each rule has a check; a check the live read surface cannot satisfy is
an evidence gap, never a finding. Provenance tags and the severity policy are in
`../SKILL.md`.

### P1 — Component contract on the COMP itself

**Rule:** A reusable COMP exposes its behaviour through custom parameters on the COMP
itself; no consumer writes parameters of nodes inside it.
**Why:** The custom parameters are the component's public contract. A consumer reaching
inside couples itself to nodes the component is free to rename, rewire or delete.
**Check:** `get_td_node_parameters` on the COMP — custom parameters are recognizable by
name casing (first letter uppercase; built-ins are fully lowercase). Any write to a child
node's parameter made on the consumer's side is the violation.
**Provenance:** [doc] Custom Parameters, Component.
**Default:** should-fix

### P2 — Resolve the enclosing component through its Parent Shortcut

**Rule:** Nodes inside a COMP resolve the enclosing component through its Parent Shortcut
(`parent.<Shortcut>`), never through an absolute path or `parent(N)`.
**Why:** The shortcut resolves from any depth and survives moving the component; an
absolute path breaks a `.tox` the moment it is loaded elsewhere.
**Check:** `parentshortcut` is set on the COMP (visible in the parameter payload). Which
children actually resolve through it — their `par.expr` texts — read
`get_td_node_parameters` with `includeParameterModes: true` and inspect `expr` in
`parameterModes`.
**Provenance:** [doc] Parent Shortcut.
**Default:** should-fix

### P3 — One control source, many bind consumers

**Rule:** One control source feeds many BIND consumers; the same formula is not duplicated
across N expressions.
**Why:** A duplicated formula drifts: each copy is edited independently, and the network
ends up with two control surfaces that disagree.
**Check:** `bindMaster` / `bindExpr` per consumer — read `get_td_node_parameters` with
`includeParameterModes: true` and inspect `parameterModes.<name>.bindMaster` and
`.bindExpr`. Do not infer a binding from equal values.
**Provenance:** [doc] Binding, Parameter Mode.
**Default:** should-fix

### P4 — Never assign `par.expr` to a BIND parameter

**Rule:** Never assign `par.expr` to a parameter that is in BIND mode.
**Why:** Assigning `expr` places the parameter in expression mode by definition. That a
BIND parameter loses its binding is measured, not documented — so this is the project's
rule, not a doc fact. It is marked `blocker` because it destroys every affected bind at
once and silently.
**Check:** `par.mode` and `par.bindMaster` — read `get_td_node_parameters` with
`includeParameterModes: true` and inspect `parameterModes.<name>.mode` and `.bindMaster`.
**Provenance:** [project] `td-dc-visuals/AGENTS.md` "Parameter control bus"; the
interaction itself is undocumented.
**Default:** blocker

### P5 — A Parent Shortcut is load-bearing

**Rule:** Never rename or clear `parentshortcut` on a COMP whose children resolve it.
**Why:** Every bind and expression using `parent.<Shortcut>` resolves through it; the
failure mode on rename is undocumented but it invalidates all of them at once. It is marked
`blocker` for that blast radius, not for the rename itself. Rename the COMP, not the
shortcut.
**Check:** Compare the `parentshortcut` value against the project-declared name and the
caller's before/after evidence.
**Provenance:** [doc] resolution rule; [observed] failure mode.
**Default:** blocker

### P6 — Usable defaults and explicit bounds

**Rule:** Every exposed custom parameter has a usable default and, where the consumer
assumes a range, explicit `min` / `max` with `clampMin` / `clampMax`.
**Why:** An unbounded parameter accepts values the consumer's maths does not survive, and a
missing default makes the component behave differently the moment it is dropped in.
**Check:** Values are in the payload; defaults and bounds are not — evidence gap for the
bounds. Value plausibility is checkable.
**Provenance:** [doc] Par Class, Custom Parameters.
**Default:** should-fix

### P7 — Custom parameter naming

**Rule:** Custom parameter naming: first letter uppercase, remaining letters lowercase, keep
it short (<12 characters, preferably <=10); prefer no underscores. Group controls on one
page; use `startSection` to separate blocks.
**Why:** TouchDesigner fails creation if the first letter is not uppercase; the rest is
convention. All-caps and underscores are **not** hard rules — the docs contradict
themselves there, so report neither as a failure.
**Check:** Parameter names in the payload.
**Provenance:** [doc] Custom Parameters (first letter only).
**Default:** nit

### P8 — Exports originate from one dedicated CHOP per component

**Rule:** Export wiring originates from one dedicated out/null CHOP per component, not from
scattered deep nodes.
**Why:** A single export node is the one place to read and to break; scattered exports
cannot be enumerated from the COMP boundary and go stale without notice.
**Check:** `exportOP` / `exportSource` — read `get_td_node_parameters` with
`includeParameterModes: true` and inspect `parameterModes.<name>.exportOP` and
`.exportSource`.
**Provenance:** [project] `td-dc-visuals/AGENTS.md` "Parameter control bus"; [doc]
Parameter for the export mechanism.
**Default:** should-fix
