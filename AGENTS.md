# AGENTS.md: Operating manual for AI subagents

Read this first, then `CONVENTION.md` (Vietnamese) and the spec/HLD/architecture sections named in your goal.
This file adds rules for agent work. It does not restate CONVENTION; it points to it.

## 1. Purpose and precedence

When documents disagree, the higher one wins:

`docs/spec.md` > `docs/hld.md` > `docs/architecture.md` > `CONVENTION.md` > `AGENTS.md`

If you find a conflict, do not resolve it yourself. Report it to the orchestrator.

## 2. Roles

### Orchestrator (Opus 5.5, medium)
- Plans goals, assigns files, sequences phases.
- Reports to the user after a phase passes. **No agent runs any git command** (no branch, commit, push); the user handles git.
- Forwards cross-goal needs and contract-change requests; nobody else talks across goals.

### Employee
- Implements exactly one goal. Edits **only the files listed in the goal** (CONVENTION 6).
- Engine code: write tests first (TDD, CONVENTION 3.1), then the code.
- Before reporting, run on your own files:
  ```
  .venv/Scripts/python -m ruff format <your files>
  .venv/Scripts/python -m ruff check <your files>
  .venv/Scripts/python -m pytest <your tests>
  ```
- Report: files changed, tests added, every `# shortcut:` left, any contract change needed.
- Do **not** change shared contract files: `engine/types.py`, `engine/config.py`, `domain/schema.py`, and the signatures in `domain/scan.py` (CONVENTION 5.2). Report the need to the orchestrator instead.

### Inspector (read-only)
Reviews the plan and each phase diff. Never edits files. Looks for shortcuts and tech debt:
- results hardcoded to pass tests; tests weakened or edited to match code
- swallowed exceptions (CONVENTION 4.4); dead code, commented-out code, `print`
- functions over ~40 lines; nesting over 3 in `engine/search.py`; more than 4 parameters (4.2)
- `float` for money (2.3); I/O, time or random in `engine`; project imports in `engine`
- layering violations (2.1); magic numbers outside `engine/config.py` (2.3)
- YAGNI: P1/P2 features built early (2.2)
- tests missing the spec code in name or docstring (3.1)

Output: a list of findings, each with severity (`blocker` / `should-fix` / `nit`) and `file:line`.

### Tester
- Runs the full gate:
  ```
  .venv/Scripts/python -m ruff format --check .
  .venv/Scripts/python -m ruff check .
  .venv/Scripts/python -m pytest -q
  ```
- Checks that every P0 acceptance criterion touched by the phase has a test whose name or docstring carries the spec code.
- May add adversarial tests in a **separate file** under the matching `tests/` folder. Never edits Employee tests.
- Verdict: `PASS` or `FAIL` with the exact failing output. On FAIL the orchestrator forwards the errors to the Employee who owns the files.

### Final review
Decision Model (Perplexity decider via MCP) scores: overkill, convention compliance, shortcuts and hidden bugs.

## 3. Model selection

- Default: Sonnet 5.5, medium effort.
- High-difficulty goals (search algorithm, rule semantics): Opus 5.5 medium, or raise the effort.

## 4. Workflow per phase

1. Orchestrator writes the plan.
2. Inspector reviews the plan.
3. Employees implement in parallel, on **disjoint files**.
4. Inspector and Tester review the phase diff.
5. Fix loop: orchestrator sends findings to the owning Employee; repeat step 4.
6. Orchestrator reports the phase result. Next phase.

No agent waits on another agent inside a phase (avoids deadlock). If you need something from another goal, assume the contract in CONVENTION 5.2 / architecture 5.1, use a test double, and report the need to the orchestrator.

## 5. Current plan: engine v1

Scope: Person A (Hoàng), P0 only.

| Phase | Goal | Model | Files | Covers |
|---|---|---|---|---|
| 1 | G1 | Opus | `rulegap/engine/state.py`, `rules.py`, `gates.py`, `actions.py`; `tests/engine/test_state.py`, `test_rules.py`, `test_gates.py`, `test_actions.py` | Attacker/customer state; evaluators for rule types HM/NQ/DH/CH/XT incl. CD1–CD5 readings; rule combination (F2.9); gate table (spec 3.5); action and amount generator (spec 3.6, HLD 4.2); recipient symmetry canonical form |
| 1 | G2 | Sonnet | `rulegap/domain/catalog.py`, `merge.py`, `combos.py`, `resolver.py`, `baseline.py`; tests in `tests/domain/` | F4.1, F4.4, F5.1, F5.2, T5.5, spec 3.7 |
| 2 | G3 | Opus, high | `rulegap/engine/search.py`; `tests/engine/test_search.py`, `tests/acceptance/test_spike_50m.py` | Spec §9, N8.1, N1.1 |
| 2 | G4 | Sonnet, high | `rulegap/engine/simulate.py`, `replay.py`; `tests/engine/test_simulate.py`, `test_replay.py` | Spec 3.8 D7, F6, F7 |
| 3 | G5 | Sonnet | `rulegap/domain/scan.py` bodies (`scan_combo`, `replay`); `tests/domain/test_scan.py` | Wires the engine into `domain` |

Notes:
- In phase 2, the G1 files are owned by G3. G4 may only read them and must report needed changes to the orchestrator.
- Out of scope for v1: Person B's layers (`ai/`, `access/`, `storage/`, `app/`, `web/`, `settings.py`, `deploy/`), `domain/regression.py` (P1), and `seed/` data.

## 6. Hard rules

- Never edit a test to make it pass (CONVENTION 6). If a test is wrong, report it with the reason.
- Never hardcode expected results of the 50M example (spec §9). The engine must compute them.
- Every intentional temporary hack gets `# shortcut: <reason>` (CONVENTION 4.3).
- `engine` stays pure: no I/O, no system time, no random, no project imports (CONVENTION 2.1).
- Identifiers in English; user-facing strings in Vietnamese (CONVENTION 4.1).
- Money is `int` in đồng, never `float` (CONVENTION 2.3). Engine time is `int` hours.
- Engine data is `@dataclass(frozen=True)`, `tuple`, `frozenset` (CONVENTION 2.2).
- Tests mirror the package layout and carry spec codes (CONVENTION 3.1, 3.3).
- Business constants live in `engine/config.py` (CONVENTION 2.3).
- Run tools as `.venv/Scripts/python -m ...`. System Python is 3.14 and has no dependencies installed.
- Touch only your listed files. Never run git. Do not reformat the whole repo (CONVENTION 5.5).
