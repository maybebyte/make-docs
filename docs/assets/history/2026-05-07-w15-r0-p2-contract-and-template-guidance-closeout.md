---
date: 2026-05-07
coordinate: W15 R0 P2
closeout: phase
summary: "Closed out W15 R0 P2 contract and template guidance for work backlog source authority."
---

# W15 R0 P2 Contract and Template Guidance Closeout

## Changes

W15 R0 P2 made the repo-local source-authority ladder visible in the work backlog router, execution workflow, output contract, and root work templates. The phase keeps the approved plan as the content driver while making `docs/work/AGENTS.md`, `execution-workflow.md`, `output-contract.md`, `wave-model.md`, `work-index.md`, and `work-phase.md` the primary backlog-shape sources.

Task completion decisions:

| Task | Decision | Evidence |
| --- | --- | --- |
| `t1` | Complete | `docs/work/AGENTS.md` includes the source-authority note. |
| `t2` | Complete | `docs/work/AGENTS.md` names the work router, execution workflow, output contract, wave model, and work templates as primary for backlog shape. |
| `t3` | Complete | `docs/work/AGENTS.md` states that the approved plan drives phase content, dependencies, acceptance criteria, validation hints, and traceability. |
| `t4` | Complete | `docs/assets/references/execution-workflow.md` includes the source-priority ladder in `## Backlog Rules`. |
| `t5` | Complete | `docs/assets/references/output-contract.md` now carries the source-authority note in required-path, work phase structure, and work backlog guidance. |
| `t6` | Complete | Existing active-set evolution and delta backlog path rules were preserved. |
| `t7` | Complete | `docs/assets/templates/work-index.md` was reviewed and updated with minimal authority wording. |
| `t8` | Complete | `docs/assets/templates/work-phase.md` was reviewed and updated with minimal authority wording. |
| `t9` | Complete | Template edits were limited to top-of-file comments clarifying authority and content-driver roles. |

Gap capture:

- No novel gaps were found.

Guide decisions:

- No new developer guide was needed because this phase clarifies root contracts and templates rather than adding a new maintainer procedure.
- No new user guide was needed because user-facing behavior did not change.
- No existing guide enrichment was needed. The guide coverage probe identified workflow and dogfood guides, but later skill/package phases are better suited for durable maintainer-facing guidance if needed.

Validation performed:

- `python3 .agents/skills/closeout-phase/scripts/work_phase_state.py docs/work/2026-05-06-w15-r0-work-backlog-source-authority/02-contract-and-template-guidance.md --json`
- `python3 .agents/skills/closeout-phase/scripts/closeout_probe.py --repo-root . --scope auto --json`
- `python3 .agents/skills/closeout-phase/scripts/guide_coverage_probe.py --repo-root . --changed-files-json /tmp/w15p2-probe.json`
- `python3 .agents/skills/closeout-phase/scripts/closeout_validate.py --repo-root . --probe-json /tmp/w15p2-probe.json --print-only`
- `jdocmunch` local docs reindex.
- `git diff --check`
- `bash scripts/check-instruction-routers.sh`

## Documentation

### Project

- Updated [docs/work/AGENTS.md](../../work/AGENTS.md) and [docs/work/CLAUDE.md](../../work/CLAUDE.md) with source-authority routing guidance.
- Updated [execution-workflow.md](../references/execution-workflow.md), [output-contract.md](../references/output-contract.md), [work-index.md](../templates/work-index.md), and [work-phase.md](../templates/work-phase.md).
- Checked off completed Phase 2 tasks in [02-contract-and-template-guidance.md](../../work/2026-05-06-w15-r0-work-backlog-source-authority/02-contract-and-template-guidance.md).

### Developer

No new developer guide was needed for this contract-wording phase.

### User

No new user guide was needed for this contract-wording phase.
