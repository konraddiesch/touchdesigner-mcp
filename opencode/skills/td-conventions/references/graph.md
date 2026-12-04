# Graph

Rules G1-G7: what a component's boundary is, what the internal graph must look like, and
how its wiring and health are read. Each rule has a check; a check the live read surface
cannot satisfy is an evidence gap, never a finding. Provenance tags and the severity policy
are in `../SKILL.md`.

### G1 — Reach the internals only through the boundary

**Rule:** A component's internal network is reachable only through its COMP connectors and
its custom parameters; In/Out operators create those connectors.
**Why:** The boundary is the only thing a consumer can rely on; anything deeper is private.
The docs say In/Out operators *create* connectors, not that they are *required*, so "a
component must have `in1`/`out1`" is a project convention, not a doc rule.
**Check:** `get_td_network` on the parent, plus `includeExternal: true` when the task
expects boundary wiring. A consumer wired straight into an internal child is the violation.
**Provenance:** [doc] In/Out operators, Component.
**Default:** should-fix

### G2 — No dead branches

**Rule:** No dead branches: every node lies on a path to the declared output, a viewer, or
an export.
**Why:** A branch nobody consumes costs maintenance and hides the real path from the next
reader.
**Check:** Internal edges from `get_td_network` — a node with no outgoing edge that is not
the declared output. Exports and binds are not edges in the payload; require manifest
evidence before calling a leaf dead.
**Provenance:** [project] verified network practice; not documented.
**Default:** nit (a scratch node may be intentional)

### G3 — display/render flags sit only on the intended output

**Rule:** Display/render flags sit only on the intended output.
**Why:** A stray display flag makes the wrong node the thing the network shows, and a stray
render flag changes what a render picks up.
**Check:** Flag state is not in the parameter payload (flags are OP state, not pars) —
manifest evidence from the caller. If the contract does not name the flags, this is an
evidence gap.
**Provenance:** [observed] measured flag behaviour; not documented as a convention.
**Default:** should-fix

### G4 — Edges land on the named connector index

**Rule:** Every edge lands on the connector index the contract names, with no double-wiring.
**Why:** Two edges into one input silently keeps one of them, and the surviving one is not
the one the caller assumed.
**Check:** `get_td_network` `connections[].connectorIndex` against the contract.
**Provenance:** [doc] connector indices are operator-specific.
**Default:** blocker

### G5 — Zero errors, triaged warnings

**Rule:** The target subtree reports zero errors; warnings are triaged individually.
**Why:** An error is a broken network; a warning may be a missing file or a dangling
reference that only bites later.
**Check:** `get_td_node_errors` on the target COMP. A node that never cooks reports no
errors, so an empty report is not proof.
**Provenance:** [doc] tool contract.
**Default:** blocker for errors, should-fix for warnings

### G6 — No family-crossing wire without a converter

**Rule:** No wire crosses operator families without the matching converter; materials attach
through the `material` parameter.
**Why:** A cross-family wire is not legal wiring — it either fails or connects something the
author did not intend.
**Check:** Compare the `opType` families of both endpoints of each edge the contract did not
declare. TD rejects an illegal wire at creation, so a payload edge is one TD accepted;
family legality beyond the declared edges needs manifest evidence.
**Provenance:** [doc] fundamentals — operator families, materials.
**Default:** blocker

### G7 — Cooking guards are COMP-only

**Rule:** Cooking guards are COMP-only: batch mutations set `allowCooking = False` on the
enclosing COMP and restore it; there is no equivalent on TOPs, so never assume a TOP-level
guard.
**Why:** A batch write without a guard recooks every intermediate state; assuming a TOP
guard exists means the batch was never guarded at all.
**Check:** Not reliably visible in the payload — manifest evidence.
**Provenance:** [doc] Cooking Flag, OP Class.
**Default:** nit
