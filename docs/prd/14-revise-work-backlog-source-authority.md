# 14 Revise Work Backlog Source Authority

## Purpose

Revise the active PRD set so plan-derived `docs/work/` backlog generation uses repo-local contracts and templates as the primary backlog-shape authority before consulting skills, archived examples, or mirrored assets.

This change belongs in the active PRD namespace because work backlog generation is part of the repo-root `docs/` dogfood workflow, and future maintainers need a deterministic source order when translating an approved plan into executable `docs/work/` phases.

## Change Type

`revision`

This revision clarifies source-authority precedence for generated work backlogs. It does not retire `decompose-codebase`; it narrows how agents should explain and use that skill when canonical repo contracts already exist.

## Baseline Being Revised or Removed

This revision updates the active requirements around dogfood and maintainer operations, generated documentation maintenance, skill projection, and mirror parity.

Affected baseline areas:

- [00-index.md](00-index.md), which lists active PRD revision docs and audience paths.
- [09-dogfood-and-maintainer-operations.md](09-dogfood-and-maintainer-operations.md), which defines repo-root `docs/` as a first-class dogfood runtime surface and maintainer workflow boundary.

## Rationale

The W14 R2 backlog generation flow correctly loaded `decompose-codebase` because the available skill description includes producing `docs/work/...` rebuild backlogs. The problem was explanatory: saying that the skill supplied the backlog shape over-promoted a secondary surface.

The canonical work backlog shape already lives in repo-local docs and templates:

- `docs/work/AGENTS.md`
- `docs/assets/references/execution-workflow.md`
- `docs/assets/references/output-contract.md`
- `docs/assets/references/wave-model.md`
- `docs/assets/templates/work-index.md`
- `docs/assets/templates/work-phase.md`

Those sources should lead backlog generation. Skills can still provide workflow help, installed-skill projections, and validation support, but they should not displace repo contracts that are present in the active checkout.

Code anchors:

- `docs/work/AGENTS.md`
- `docs/assets/references/execution-workflow.md`
- `docs/assets/references/output-contract.md`
- `docs/assets/references/wave-model.md`
- `docs/assets/templates/work-index.md`
- `docs/assets/templates/work-phase.md`
- `packages/skills/decompose-codebase/SKILL.md`

## Effective Requirement

When generating a plan-derived `docs/work/` backlog, agents must apply this source-priority ladder:

1. Repo-local work contracts and templates: `docs/work/AGENTS.md`, `docs/assets/references/execution-workflow.md`, `docs/assets/references/output-contract.md`, `docs/assets/references/wave-model.md`, `docs/assets/templates/work-index.md`, and `docs/assets/templates/work-phase.md`.
2. The approved plan being translated, which drives backlog content, phase order, dependencies, validation hints, and traceability.
3. Archived examples, only as historical examples after confirming they still match the current repo-local contract.
4. Package skill projections, such as `packages/skills/decompose-codebase/`, as workflow, installed-skill, and validation surfaces.
5. `.agents` and `.claude` mirrors only as generated parity outputs or installed-skill-specific inputs; they are not independent authoring sources.

For this repository, if the root contracts are present, explanations should name them as the backlog-shape authority. If the root contracts are missing or stale in an installed-skill context, the packaged skill-local references and templates may be used as projections of the same contract.

Code anchors:

- `docs/designs/2026-05-06-work-backlog-source-authority.md`
- `docs/plans/2026-05-06-w15-r0-work-backlog-source-authority/00-overview.md`
- `docs/work/2026-05-06-w15-r0-work-backlog-source-authority/00-index.md`

## Impacted Docs and Dependencies

- `docs/work/AGENTS.md` should state the source-authority ladder before agents write work backlogs.
- `docs/assets/references/execution-workflow.md` should carry the ladder in the backlog-generation workflow.
- `docs/assets/references/output-contract.md` should be reviewed for required-path wording that needs the same authority note.
- `docs/assets/templates/work-index.md` and `docs/assets/templates/work-phase.md` should be reviewed for template comments that imply ambiguous authority.
- `packages/skills/decompose-codebase/` should explain that root `docs/assets` contracts are primary inside this repo and that skill-local assets are bundled projections for installed execution.
- `.agents/skills/decompose-codebase/` and `.claude/skills/decompose-codebase/` must stay parity outputs after package skill updates.

Code anchors:

- `packages/skills/decompose-codebase/references/`
- `packages/skills/decompose-codebase/assets/templates/`
- `.agents/skills/decompose-codebase/`
- `.claude/skills/decompose-codebase/`
- `packages/cli/tests/consistency.test.ts`

## Required Baseline Annotations

- `docs/prd/00-index.md`: add this revision doc to the reading order and document map.
- `docs/prd/09-dogfood-and-maintainer-operations.md`: add a focused change note under maintainer rebuild notes because that baseline covers generated docs, skill, and mirror maintenance.
- `docs/prd/03-open-questions-and-risk-register.md`: no required update unless implementation discovers unresolved ambiguity around source-authority precedence or mirror parity.

## Source Anchors

- `docs/designs/2026-05-06-work-backlog-source-authority.md`
- `docs/plans/2026-05-06-w15-r0-work-backlog-source-authority/00-overview.md`
- `docs/work/2026-05-06-w15-r0-work-backlog-source-authority/00-index.md`
- `docs/work/2026-05-06-w15-r0-work-backlog-source-authority/01-prd-change-and-baseline-annotations.md`
