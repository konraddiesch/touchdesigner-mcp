---
name: td-conventions
description: Use when building or auditing TouchDesigner networks against a reviewable rulebook — parameter control (custom parameters, parent shortcuts, bindings, exports, naming), graph structure (boundaries, wiring, connector indices, errors, operator families) and persistence (.tox/.toe references, save history). Provides the rule ids P1-P8, G1-G7 and S1-S4 that td-reviewer findings must cite and the td operator builds to, with provenance tags, a conservative severity policy and the evidence gaps of the live read surface.
version: 0.1.0
---

# TouchDesigner conventions

A reviewable rulebook shared by the `td` operator (builds to it) and `td-reviewer` (audits
against it). Rules are checks, not opinions: each carries an id, a check a tool can answer,
a provenance tag and a default severity.

## What this is

The frame, not the rule list. The rules live in `references/`, one section per rule — a
title plus `Rule`, `Why`, `Check`, `Provenance` and `Default`. Never restate a rule here;
cite its id.

## Precedence

The project's `AGENTS.md` wins, especially a `Review Focus` section; this baseline only
fills the gaps. On conflict the project rule applies and the baseline rule is **not**
reported, not even as a nit.

## How to apply

1. Read the project `AGENTS.md` first.
2. Load only the reference file matching the audit scope — `parameter-control.md`,
   `graph.md` or `persistence.md`. Do not load all three to be safe.
3. Every finding cites a rule id.
4. A rule whose check cannot be satisfied with the available evidence is an **evidence
   gap**, never a finding. Name the rule id the gap belongs to.

## Provenance tags

- `[doc]` — official TouchDesigner documentation states it.
- `[project]` — a verified practice from a real project; not documented.
- `[observed]` — measured behaviour; undocumented.

The tag drives the default severity. A rule with several tags is only as strong as the tag
backing the part under audit: a documented mechanism plus an undocumented failure mode
cannot borrow the documented severity for the failure mode.

## Severity policy (conservative)

- `blocker` — `[doc]`-backed hard failures that break the network or its portability, and
  `[project]` rules the project's `AGENTS.md` explicitly declares blocking. P4 and P5 are
  also marked `blocker` on documented mechanism plus measured blast radius; each says so in
  its `Why`.
- `should-fix` — a convention deviation. An `[observed]`-only rule defaults here and never
  becomes `blocker`.
- `nit` — style.

When in doubt, step down. A false blocker costs a rebuild; a missed nit costs nothing.

## No invented findings

A finding without a rule id may only be reported as an `observation` with `nit`. Never
generalise a rule beyond its written check: if the check reads `parentshortcut`, it does not
also license a claim about expression text.

## Index

| File | Rule ids |
|---|---|
| `references/parameter-control.md` | P1-P8 — custom parameters, parent shortcuts, bindings, exports, naming |
| `references/graph.md` | G1-G7 — boundaries, dead branches, flags, connector indices, errors, families, cooking guards |
| `references/persistence.md` | S1-S4 — `externaltox`/`relpath`, machine paths, save history, `.tox` re-save |

## Evidence gaps

By default `get_td_node_parameters` returns only `par.eval()` values
(`td/modules/mcp/services/api_service.py`, `_get_node_properties`), so a constant and a
bound parameter are indistinguishable in that payload. Pass `includeParameterModes: true`
to add a `parameterModes` map keyed by parameter name: each entry carries `mode`
(`constant | expression | export | bind`) plus `expr`, `bindExpr`, `bindMaster`,
`exportOP` and `exportSource`, read without evaluating the parameter. Every parameter is
listed, constant ones included; an absent entry means that parameter's wiring could not be
read, which is an evidence gap, not a constant.

What remains unreadable is outside parameter control: display/render flags (G3) and cooking
state. `get_td_network` describes each node only by `path`, `name` and `opType`, so flags
are not in its answer either. Rules that depend on those need **manifest evidence supplied
by the caller** — a read-back from the Textport, a project note, or an explicit statement of
what was done. Without it, report an evidence gap for that rule id. Do not infer a mode from
a value, and do not treat a plausible number as proof of a binding.
