# Working on RefactorLens

Context for an assistant picking this project up cold. Read this before
changing anything; [STRUCTURE.md](STRUCTURE.md) maps the files, this explains
the reasoning behind them.

---

## If you are reading this as a flat file list

When this repository is pasted into a chat context, directory structure is lost:
every file arrives as a bare name. Two consequences to keep in mind.

**Same-named files collide.** There are two `README.md` (root and
`examples/sample_reports/`) and six `__init__.py`. Only one of each survives.

**Paths must come from [STRUCTURE.md](STRUCTURE.md), not guessed.** `model.py`
and `models.py` are different files in different packages, as are
`report/verify.py` and the `verify/` package. When proposing an edit, always
give the full path relative to the repository root.

---

## What this project is

A CLI tool that measures object-oriented design metrics in Python code, feeds
those measurements to an LLM as **evidence** for refactoring advice, and then
checks whether the model's own prediction about its advice came true.

The last part is the point. Plenty of tools show code to an AI. This one asks
the AI to commit to a falsifiable claim — "this change lowers LCOM4 and leaves
DCC unchanged" — and then measures whether it was right.

The research question, in one line: **how accurately do LLMs predict the
structural effect of their own refactoring suggestions?**

---

## Where the project stands

| Phase | Contents | Status |
|---|---|---|
| 0 | Package skeleton, config, test fixture | done |
| 1 | Metric engine (`scan`) | done |
| 2 | First PyPI release | done, v0.1.0 |
| 3 | AI advisor (`advise`) | done |
| 4 | Verification loop (`verify`) | done, released as v0.2.0 |
| 5 | Experiment and `FINDINGS.md` | done, released as v1.0.0 |
| v2 | Architecture, smells, calibration, `FINDINGS-2.md` | done, released as v2.0.0 |
| v2.1 | Hardening against a 26-project corpus, `explain` (experimental) | done, released as v2.1.0 |
| v2.2 | Python-specific measures, pre-registered (K11-K17) | done, released as v2.2.0 |
| v2.3 | `explain --no-llm`, hardening blocks 2-5 (robustness, dogfooding, tests, docs) | done, released as v2.3.0 |
| v2.4 | Closed loop and LensBench (`docs/02`, planned as v3) | done, released in v3.0.0 together with the schema 4 metric fixes; LensBench v1 closed as a pilot |
| 3.0.0 | First stable product release: schema 4, the v2.4 commands, first-run experience (roadmap Phases A-B) | done, released 2026-12-23 |
| 3.0.1 | GitHub Action fixes | done, released 2026-12-25 |
| 3.1.0 | Fewer false alarms from the `diff` gate (K24), no false import cycles from submodule imports (K25, scan schema 5) | done, released 2026-12-27 |
| 3.2.0 | `hotspots` and `advise --by hotspot` (K26); `advise`, `apply` and `loop` work on exactly the code that was measured | done, released 2027-01-01 |
| product | Product roadmap (`docs/urun-yol-haritasi.md`): schema 4, first-run experience, team use, time axis, then other languages | **active scope**: Phases A-C done, Phase D (time axis) in progress |

Published on PyPI as `refactorlens` (latest release 3.2.0). The commands of
v2.0.0 (`scan`, `arch`, `advise`, `verify`) work end to end against a real
provider; that statement has not been re-checked for the commands added since.
~3200 package tests plus the fixture's 91 behaviour tests, ruff clean.

The package figure is deliberately approximate: an exact count rots on every
commit and nobody updates it, so it ends up lying to the next reader. The
fixture's 91 is exact because it is a gold value — if that number moves,
something changed in the fixture.

---

## Current focus — product first (owner's decision)

The thesis work is paused. The goal is a solid, usable product in two layers:
measurement at the base, the AI layer on top of it. The research is picked up
again once the product reaches its milestone.

- **Active scope is `docs/urun-yol-haritasi.md`.** Items marked "karar
  verildi" are implemented; items marked "onay bekliyor" are not, and the
  owner is asked when their turn comes; items marked "yapılmaz" are not
  proposed.
- **Python first.** Other languages (C#, then Java) start only after the
  owner declares the Python side done (roadmap Phase E). Jupyter notebooks
  are out of scope.
- **LensBench v1 is closed as a pilot** (pre-registration N9, commit
  `ad2ae5a`). Its records under `bench/results/` are kept untouched. The
  pre-registration freeze is lifted: prompts, smell evidence fields and
  `validate_constraints` may change for roadmap work. A future experiment
  (LensBench v2) starts with a new pre-registration and a new freeze.
- **The invariants below still hold.** They were written to protect the
  thesis, and they are also what makes the product trustworthy: no raw
  thresholds in the prompt, structured predictions, `null` instead of a
  made-up number, no delta without passing behaviour tests.
- **Locked decisions stay locked unless the owner changes them in writing in
  the roadmap.** Already decided there: DAM and CAM left the Python analyzer (K19).
  "Python only" and "only `ast`" are revisited when the multi-language phase
  starts, not before.
- **Ideas from other tools, not code.** Similar tools (pyscn, skylos,
  repowise) may inspire measurement features; their code is never copied, and
  nothing is taken from AGPL projects. RefactorLens is MIT.

---

## Locked decisions — do not reopen

These were argued through and settled. Reopening them wastes time and usually
reintroduces a bug that was already fixed once.

**Python only.** No Java, no C#.

**No auto-fix.** The tool suggests; a human applies. Automatic application would
make the behaviour-test rule unenforceable, and that rule is load-bearing.
v2.4's `apply` (`docs/02`, §2) stays inside this rule: it writes a patch only
into an isolated git worktree and branch, runs the user's own tests as a gate,
and never touches the working tree or merges. A human reviews the branch and
merges it.

**No `history` command.** `reports/` is gitignored, so history lives on one
machine and dies with it. `verify` covers the useful case.

**Only `ast`, no third-party parser.** Known cost: name and type resolution stay
best-effort. Accepted for zero dependencies and full control.

**Model names are never hard-coded.** Provider catalogues change; a baked-in name
breaks quietly when the package ages. Config supplies it, and the error message
when it is missing explains why.

**Two core providers: Groq and Ollama.** Cloud with a free tier, and local for
code that must not leave the machine. Gemini and Anthropic adapters are optional
future work — about thirty lines each against `providers/base.py`.

**Inference never overrides a declaration.** When a layer is declared — in
`rlens.yaml` or in an existing `import-linter` contract — that declaration is
the answer. Convention-based inference (v2.1) may only fill gaps. A tool that
silently disagrees with the config it was handed cannot be trusted to report a
violation, and the user has no way to correct it.

**`confidence` is optional and its absence never downgrades a suggestion.** A
model that omits the field is not less right; it is less talkative. Missing
confidence is excluded from the Brier/ECE computation and reported as a coverage
number, exactly like an unverifiable prediction. Treating absence as low
confidence would let the calibration numbers be moved by prompt formatting.

**`suspicious` does not substitute for the behaviour gate.** The Goodhart check
reads the public interface; it cannot see a broken call site, a changed return
value, or a member that moved somewhere it no longer works. The audit-log
extraction under *No metric delta counts unless the behaviour tests pass* is
exactly that case: the vanished members were found in the
new class, so they are `moved` and nothing is flagged suspicious — and six
behaviour tests still failed. `suspicious` narrows where to look; only the
tests decide whether a delta counts.

**LOC does not count comments, blank lines or docstrings.** Physical line counts
let a refactoring "improve" LOC by deleting documentation, and no check in the
tool can see that. Scan schema 3; `docs/v2-tanim-kararlari.md` K1. Do not
restore physical lines for simplicity — the token rule is already exact.

**`god_class` keeps its LCOM4 gate until v2.2.** LCOM4 counts calls as
connections, so hub-method classes escape the smell (34 of 107 large classes on
the corpus). This is known and documented. Changing the gate means a new
density metric through the nine-item template in `docs/v2.2-python-metrikleri.md`,
not a threshold picked today. `docs/v2-tanim-kararlari.md` K4.
Two density candidates (Hitz–Montazeri LCOM3, direct TCC) were measured and
rejected (K9). The one exception since then is narrow and leaves the gate
alone: a class whose method names are at least half stubs (`pass`, `...`,
`raise NotImplementedError`) is an interface and gets no `god_class` (K10).

---

## Invariants — breaking these breaks the project's thesis

Each of these exists for a specific reason and each has tests guarding it. If a
change makes one of them fail, the change is wrong, not the test.

### Raw threshold numbers never reach the model

The prompt shows measured values and a `[WARN]` / `[CRITICAL]` flag, never the
threshold itself. A model that knows the limit can learn to satisfy the number
instead of fixing the design — the Goodhart trap this tool is meant to expose.

Guarded by `tests/test_prompts.py::TestNoRawThresholds` and a CLI-level test.

**The invariant test covers the whole prompt, not one block.** A new prompt
block does not get merged without extending it. Thresholds leaked once through
a smell's evidence field (`dcc_threshold`), which the block-scoped test did not
see.

**Thresholds live only under `evidence["thresholds"]`.** The prompt side prints
from a **whitelist** of measurement keys, never a blacklist: a new smell must
default to not leaking.

### `expected_effect` is structured, not prose

A list of `{metric, direction}` where direction is `up` / `down` / `same` and
metric is one of the tool's own names. Phase 4 compares it against the measured
delta **by machine**. Free text would make the entire verify loop impossible.

Invalid entries are dropped and reported as warnings, never silently accepted.

### Schema violations are tagged, not dropped

A suggestion linked to no metric gets the `unlinked` tag and stays in the report.
A reply that cannot be parsed at all gets `unstructured` and its raw text is
kept. Dropping them would make phase 5 unable to measure how often models ignore
the contract.

### `suspicious` is only for deleted members, never moved ones

Extract Class moves members to a new class. A check that only looks at the
target's own interface calls every Extract Class suspicious — the tool would
punish exactly the refactoring it recommends, and `apply` (v2.4) would reject
all of them.

Vanished members are searched for elsewhere in the project first. Found →
`moved`, reported separately. Not found → `deleted`, and only those raise
suspicion. FINDINGS-1's two cases are the litmus test: in one the members
vanished, in the other they moved.

### Unverifiable predictions are excluded from the accuracy ratio

If the model predicts "LCOM4 down" and LCOM4 cannot be computed in one of the
reports (a class left without methods), that is our
measurement gap, not the model's error. Counting it as a miss would bias every
number in phase 5 against the model. They are counted separately and shown.

### Uncomputable metrics report `null`, never zero

A class without methods has no LCOM4 (46% of the corpus classes, K2), and a
function without parameters has no annotation coverage. Forcing a
number would feed the model noise dressed as evidence — which would undermine the
project's own thesis from the inside. `null` propagates through the report, the
terminal (`—`), and the delta logic (not comparable).

### Every report carries `schema_version`

Metric rules change between versions. `verify` refuses to draw conclusions from
two reports whose schema versions differ, because the deltas would be
arithmetically valid and semantically meaningless. Scan reports and advice
reports version independently.

### No metric delta counts unless the behaviour tests pass

This is not theoretical. Extracting the audit-log component from `OrderManager`
produces exactly this:

```
NOM 25→20, WMC 49→42, LCOM4 4→3   →   verdict: improved
6 failed, 85 passed                →   the code is broken
```

Three metrics improved, the tool said "improved", and the program stopped
working. `examples/messy_project/tests/` is the only thing that catches it.

---

## Conventions

**Language.** Everything the user sees is English: terminal output, error
messages, `--help`, README. Docstrings and inline comments are Turkish — they
serve the developer, not the user. Do not mix the two.

**Gold values before implementation.** For every metric, the expected value on
`examples/messy_project` was computed by hand first, then the test written, then
the code. Reversing the order makes the test certify the code's bugs.

**Commit style.** Conventional prefix, imperative subject, and a body that
explains *why* when the reason is not obvious from the diff. Example:

```
fix: never trust the target name reported by the model

The model echoed the schema placeholder "module:Name" verbatim. That
string matches no class, and verify --advice matches advice to classes
by this name, so it would have broken phase 4 silently.
```

**Fixture changes come with test changes.** Every number in
`examples/messy_project/SMELLS.md` is asserted somewhere. Changing the fixture
without updating the gold values makes tests fail for reasons nobody can trace.

**Exit codes.** 0 success, 1 user or environment error, 2 reserved for
click/typer usage errors, 3 not implemented. Do not collide with 2.

---

## Traps already hit — do not step on them again

**rich eats square brackets.** `console.print()` treats `[...]` as markup, so
`self._orders[key]` printed as `self._orders`. Any model-produced or code-derived
text must go through `rich.markup.escape()` or `markup=False`. This failure is
silent: the user reads wrong code without noticing.

**`ast.walk` flattens the tree.** It descends into nested function and class
definitions, so "skip nested definitions" cannot be implemented by `continue`
inside a `walk` loop. `func_metrics._walk_own_scope` exists for this.

**The model echoes schema placeholders.** It returned `"target": "module:Name"`
verbatim — the literal example from the prompt. The requested target is
authoritative; the model's is only recorded as a warning.

**LCOM4 flags well-written data classes.** `Customer` has one accessor per field,
they share no state, so LCOM4 counts three components. This is a documented
property of the metric, not a bug. The fixture was deliberately *not* reshaped to
make the number look better — that would be the exact trap the tool warns about.
WMC and DCC separate real god classes from data holders far more reliably.

**Default `scan.include` is `["."]`, not `["src/"]`.** The old default silently
matched nothing when scanning a path already inside `src/`. The path argument is
the user's choice of scope; config should not narrow it again by default.

**Singular and plural.** "1 modules", "1 suggestions" — caught twice. There are
tests now.

---

## What phase 5 is

A small but controlled experiment, then `FINDINGS.md`.

The protocol is fixed in advance and must not be adjusted after seeing results:

- **n = 3 repetitions** per (model × target) pair, temperature fixed at 0.2 and
  reported. A single sample cannot answer "do models differ" — run-to-run
  variance may exceed the difference between models.
- **Narrowest possible interpretation** when applying a suggestion. Nothing the
  text does not explicitly say gets improved. This stops the person applying it
  from unconsciously rescuing a weak suggestion.
- **Behaviour tests after every application.** Failure means the case is tagged
  `broken`, its metric delta is void, and it is reported as a separate finding
  rather than hidden.

Research questions, in priority order:

1. Do the model's predictions hold? (`expected_effect` accuracy)
2. Are suggestions genuinely grounded in the metrics, or is
   `rationale_metric_link` filled in as a formality?
3. Do applied suggestions improve metrics, or fix one while breaking another?
4. Is there a difference between models that exceeds n=3 variance?

Limitations that must be stated plainly in `FINDINGS.md`: the person applying
the suggestions also designed the experiment; the sample is small; the metrics
are adapted to Python; and "metric improvement" is not the same thing as "design
improvement".

### The experiment is done

See [FINDINGS.md](FINDINGS.md). Headline: 6 of 13 verifiable predictions correct,
split cleanly — 6/6 on **subtractive** metrics (CC, WMC, PARAMS), 0/7 on
**residue-dependent** ones (NOM, LCOM4, DCC, LOC). One case predicted every
metric correctly while breaking 42 behaviour tests.

**The grouping was refined in v2 and the metric is not the determinant.**
5b measured DCC at 56% and LCOM4 at 45%, against 0/2 each in v1. What decides
predictability is whether the change leaves **residue** in the target: a
delegating wrapper keeps NOM and LCOM4 exactly where they were, and models
almost never predict that. The same metric is predictable when the methods
genuinely leave. See `docs/SPEC-duzeltme-2.5-v2.md`.

**Do not relabel these groups "arithmetic" and "structural".** That naming was
tried and is wrong: NOM is literally a count, yet it was mispredicted every
time. What separates the groups is whether the change leaves a replacement
behind — a delegating wrapper, a new attribute, a new dependency. A v2 planning
document made this error and it is corrected in `docs/SPEC-duzeltme-2.5.md`;
reintroducing it would report v1's accuracy as 6/9 instead of 6/6 and erase the
finding.

The grouping is a **hypothesis from 13 predictions**, not a taxonomy. Report
per-metric results first, grouping second, and state the refutation condition.

Two rules were added to the protocol while running it, both fixed before results
were seen: **repetition 1 always**, and **suggestion 1 always**.

### The data point that started it

From a real Groq run against `openai/gpt-oss-120b`, suggestion applied under the
narrow-interpretation rule:

| Metric | Predicted | Actual | |
|---|---|---|---|
| LCOM4 | down | same | miss |
| NOM | down | same | miss |
| WMC | down | down | hit |
| DCC | up | down | miss |

One of four. The model's diagnosis was correct — the class genuinely should be
split — but it did not know what its own suggestion would do to the numbers.
Leaving thin delegating wrappers behind keeps NOM identical and keeps LCOM4 at
four, and moving the collaborators out *lowers* the target's coupling rather
than raising it.

That single case is not a finding. It is the shape of what phase 5 will measure.

---

## How to work on this

Phases are closed in order and each splits into parts. A part is one coherent
idea that leaves the test suite green — that is also the unit of a commit.

Before every commit:

```bash
pytest tests                        # ~3200
pytest examples/messy_project/tests # 91
ruff check . && ruff format --check .
```

When adding files, give their full paths relative to the repository root. Two
directories are easy to confuse: the root `tests/` tests the package, while
`examples/messy_project/tests/` tests the fixture.

New ideas go to [FUTURE.md](FUTURE.md), not into the current phase.
