# Commands and configuration

Detailed usage of every `rlens` command, every option, and the full
`rlens.yaml`. For a first look, start with the
[README](../README.md). What the numbers mean is in
[metrics.md](metrics.md).

| Command | Calls a model | Writes |
|---|---|---|
| [`scan`](#scan) | no | `reports/scan-*.json` |
| [`arch`](#arch) | no | `reports/arch-*.json` |
| [`advise`](#advise) | yes | `reports/advice-*.json`, `.md` |
| [`explain`](#explain) | yes, unless `--no-llm` | `reports/explain-*.json`, `.md` |
| [`verify`](#verify) | no | `reports/verify-*.json`, `.md` |
| [`apply`](#apply) | yes | a git branch, `reports/apply-*.json`, `.md` |
| [`chartests`](#chartests) | yes | `reports/chartests-*.py`, `.json` |
| [`loop`](#loop) | yes | git branches, `reports/loop-*.json`, `.md` |
| [`diff`](#diff) | no | nothing |
| [`hotspots`](#hotspots) | no | nothing |
| [`baseline update`](#baseline-update) | no | `.rlens-baseline.json` |
| [`bench run`](#bench-run), [`bench report`](#bench-report) | `run` only | `bench/results/` |

`<file>` in the examples stands for a report name you fill in. Targets are
written `module:Name`, as `advise` prints them: a class or a module-level function,
for example `utils:classify_order`. The function table of `scan` prints the same
function with a dot, `utils.classify_order`, and leaves out a package name that all
modules share.

`apply`, `chartests`, `loop`, `diff`, `hotspots` and `advise --by hotspot` need a git
repository with at least one commit. The other commands do not.

## scan

```bash
rlens scan .                          # tables, plus a JSON report in reports/
rlens scan . --no-report              # tables only
rlens scan . --fail-on-violation      # exit 1 if anything is over threshold
rlens scan . --format json            # the report itself on stdout
```

`scan` prints the class metrics, worst first, then only the functions that are
over a threshold, then module coupling: Ca (modules that import this one), Ce
(modules it imports) and I, the instability Ce / (Ca + Ce). A value shown as
`—` was **not computed**, which is different from zero.

`--no-arch` skips layer analysis and violations. Every smell except
`layer_misfit`, and the public interface that `verify` uses, are still
computed.

When nothing could be measured, `scan` says why: the directory has no `.py`
files, `scan.include` / `scan.exclude` select none of them, or none could be
parsed. The patterns are relative to the directory you scan, so a config
written for a project root can match nothing in a subdirectory.

| Option | Meaning |
|---|---|
| `--config`, `-c` | Path to rlens.yaml. If omitted, searched upward from the target directory. |
| `--output-dir`, `-o` | Report directory (overrides the config). |
| `--no-report` | Skip the JSON report and only print the tables. |
| `--no-arch` | Skip layer analysis and violations. Smell labels and the public interface are still computed. |
| `--fail-on-violation` | Exit with code 1 if anything is over threshold (useful in CI). |
| `--format` | What to print on stdout: the tables, or the report itself. table or json. Default: `table`. |

## arch

```bash
rlens arch .                          # layers, violations, module coupling
rlens arch . --fail-on-violation      # exit 1 on a firm violation
rlens arch . --format json
```

`arch` assigns each module to a layer — from `arch.layers` in `rlens.yaml`, or
from an existing `import-linter` layers contract — and checks every import
against the layer rules (see [Layers](#layers)). A module that matches no
declared prefix is `unknown` and takes part in no layer rule. Layers are never
guessed. Without any declared layer, `arch` still reports import cycles and
module coupling, and says where to declare layers.

| Code | Alias | Meaning |
|---|---|---|
| `LV-DIR` | back-call | an import against the direction the scheme allows |
| `LV-SKIP` | skip-call | a layer reaches past its neighbour |
| `LV-CYCLE` | cyclic | modules import each other in a cycle through imports at module top level |
| `LV-LEAK` | leak | a public signature exposes a type from a lower layer (visible only where annotated) |

The aliases follow the names used in the architecture-erosion literature
(Sarkar et al.; HUSACCT). `LV-CYCLE` corresponds to Arcan's cyclic-dependency
smell. RefactorLens reports Ca, Ce and instability per module but raises no
unstable-dependency smell from them, and it does not detect hub-like
dependencies.

**Deferred cycles.** A cycle that only closes through an import inside a
function, under `TYPE_CHECKING`, in an `if __name__ == "__main__"` block or
behind another condition is not a violation. `arch` lists it apart as a
*deferred import cycle*, with the file and line of the imports that close it,
and it never fails CI. Deferring an import does not remove the dependency: when
a `LV-CYCLE` turns into a deferred cycle, `verify` and `diff` say "deferred, not
resolved" instead of counting it as fixed.

**Import resolution.** Imports are resolved by Python 3's rules, so scanning a
package from its own directory or from its parent gives the same edges. Two
consequences: a file's bare `import json` is never your package's own
`json.py`, and a vendored package exposed under a bare name at run time
(through `sys.path` or `sys.modules`) gets no edges.

`from package import name` depends on the submodule `name` when it is one of the
scanned modules, and not on the package's `__init__.py`. When at least one imported
name is something else (a function, a class, `*`, a module that was not scanned),
the import also depends on `__init__.py`.

**Certainty.** The `Certainty` column separates `firm` from `tentative`
violations, and only firm ones count for `--fail-on-violation`. Today every
violation is firm: `tentative` is reserved for inferred layers, and inference is
not implemented.

| Option | Meaning |
|---|---|
| `--config`, `-c` | Path to rlens.yaml. |
| `--output-dir`, `-o` | Report directory (overrides the config). |
| `--no-report` | Skip the JSON report and only print the tables. |
| `--fail-on-violation` | Exit with code 1 if there is a non-tentative violation (useful in CI). |
| `--format` | What to print on stdout: the tables, or the report itself. table or json. Default: `table`. |

## advise

```bash
rlens advise . --dry-run              # print the prompts, send nothing
rlens advise .                        # the 3 worst targets
rlens advise . --top-n 1              # just the worst one
rlens advise . --by hotspot           # start with files that change often
rlens advise . --provider ollama --model <model-id>
```

`advise` picks the classes and functions with the worst threshold violations
and asks the model about each one. The prompt holds the target's source, its
measurements, the signatures of the project classes it depends on and, where its
layer is declared, its place in the architecture: the layer, what that layer may
import, open violations and smells. Threshold numbers are never
sent, only a `[WARN]` or `[CRITICAL]` mark: a model that knows the limit can aim
at the number instead of the design.

Every suggestion must name at least one metric and make a **measurable
prediction**, such as "LCOM4 down, DCC up". A suggestion that names no metric is
kept and tagged `unlinked`. Where the prompt carried the layer rules, one that
breaks them is kept and marked `rejected`: it names a layer the project does not
have, moves work to a layer the target may not import, or says itself that it breaks
the rules. A reply that cannot be parsed is kept as `unstructured`.

One kind of forbidden move is not rejected. If the target's module already imports the
destination layer against the rules (`LV-DIR` or `LV-SKIP`), moving that code there can
remove the violation, so the suggestion gets a note that names the violation instead.
RefactorLens does not check that the suggestion moves the right code: the violation may
belong to another class in the same file. An `LV-LEAK` does not count: it matches class names and needs no import.

If one target fails (an empty, unreadable, cut-off or timed-out reply), the
others are still asked. A rate limit, a quota or a server error stops the run.
Either way the report is written, says it is partial, and names each target
without suggestions and why. The exit code is 1 when the run stopped early or no
target gave a readable reply.

Replies are cached in `.rlens-cache/`, so asking the same question again makes
no call. `--no-cache` ignores the cache. `budget` in `rlens.yaml` limits the
calls per run and the code sent in one prompt: the target's source and the signatures.
The fixed instructions come on top of that limit, about 550 tokens or more by rlens's own
estimate, and so do the architecture block, the change history and the 200 tokens of
`--metric-rules`. The architecture block lists at most 10 violations and 10 smells and
says how many more there are; when it cuts the smells, those of the class itself come
before those of its methods.

**`--by hotspot`** changes the order, not the candidates: they are still the classes and
functions over a threshold. Files are taken by their [`hotspots`](#hotspots) score
(changes × complexity, last 365 days), highest first. The score belongs to the file, so
the list goes in rounds: the worst target of each file, then the second of each file, and
so on. Within a file, and between equal scores, the usual order holds. Targets in files
that did not change, or are not in the last commit, come after all rounds. The order says
where to look first. It is not proof that the code is worse.

With `--by hotspot` the prompt also says how many commits changed the file, as a fact
about the whole file. When the history is incomplete (a shallow or partial clone, or git's
rename limit exceeded) the count can be too low or too high, and the prompt says that the
real number may differ. The score and the rank are not sent. A new commit to the file
changes that number, so the cached reply is no longer used. The option needs a git
repository; `--by severity`, the default, never looks at git. The chosen targets and their
numbers are in the `selection` field of the JSON report.

`--no-arch-context` and `--metric-rules` change the prompt for A/B comparisons;
normal use needs neither.

| Option | Meaning |
|---|---|
| `--config`, `-c` | Path to rlens.yaml. If omitted, searched upward from the target directory. |
| `--top-n`, `-n` | How many targets to ask about. |
| `--by` | Which targets come first: severity (worst threshold violations) or hotspot (files with the most changes x complexity, one target per file first; needs git). Default: `severity`. |
| `--provider`, `-p` | Override the configured provider. |
| `--model`, `-m` | Override the configured model name. |
| `--output-dir`, `-o` | Report directory (overrides the config). |
| `--no-report` | Skip the report files and only print to the terminal. |
| `--no-arch-context` | Drop the architectural context block from the prompt (A/B). |
| `--metric-rules` | Add the metric computation rules to the prompt (A/B). |
| `--no-cache` | Ignore the response cache and always call. |
| `--dry-run` | Print the prompt that would be sent and stop. Needs no API key. |

## explain

```bash
rlens explain . --no-llm              # fixed templates, no model, no key
rlens explain . --report reports/<file>.json --no-llm
rlens explain . --dry-run             # print the prompt, send nothing
rlens explain .                       # ask the configured model
```

`--no-llm` turns the report into sentences with fixed templates: each threshold
a value meets, with the metric's definition; each smell with its evidence; and
every metric that could not be computed, with the reason. The same report always
gives the same text. It writes `explain-template-*.json` and `.md`.

**Without `--no-llm` the command is experimental.** It asks the model to
describe what the measurements say — which metrics point at the same structure,
which classes share a pattern — with no advice. Its output is **not scored** and
never enters an accuracy figure: a sentence like "this class carries too many
responsibilities" can be fluent and wrong, and nothing checks it. An observation
that names no metric is marked `unlinked`. In two recorded runs the model still
graded values ("high", "low") it had been told not to grade, and its
observations mostly restated the table.

The prompt holds module and class names, measurements, smells and architecture
violations, but no source code and not the project's directory path.

| Option | Meaning |
|---|---|
| `--config`, `-c` | Path to rlens.yaml. If omitted, searched upward from the target directory. |
| `--report`, `-r` | Scan report to interpret. If omitted, the project is measured now. |
| `--provider`, `-p` | Override the configured provider. |
| `--model`, `-m` | Override the configured model name. |
| `--max-classes` | How many classes to put in the prompt. Default: `25`. |
| `--output-dir`, `-o` | Report directory (overrides the config). |
| `--no-report` | Skip the report files and only print to the terminal. |
| `--no-cache` | Ignore the response cache and always call. |
| `--dry-run` | Print the prompt that would be sent and stop. Needs no API key. |
| `--no-llm` | Translate the measurements with fixed templates. Calls no model. |

## verify

```bash
rlens verify .                                   # changes since the last scan
rlens verify . --advice reports/<file>.json      # plus prediction scoring
rlens verify . --advice reports/<file>.json --applied "orders:OrderManager=1"
rlens verify . --fail-on-regression              # exit 1 if anything got worse
rlens verify . --format markdown > verification.md
```

`verify` measures the project again and compares it with a scan report taken
before the change. Without `--before`, that is the most recent scan report in
the report directory.

**`--applied` matters more than it looks.** If a target got three suggestions and
you applied one, scoring all three punishes the model for advice you never
followed. `"orders:OrderManager=1"` means: suggestion 1 of that target. A target or a
number that is not in the advice file is an error, and so is `--applied` without
`--advice`.

**Verdicts.** Each class and function is `improved`, `regressed`, `mixed`,
`unchanged`, `added` or `removed`. No verdict counts unless your behaviour tests
pass: an improvement in every number is worthless if the program broke, and
`verify` cannot check that for you.

**Unverifiable predictions.** A prediction about a metric that could not be
computed, a class that no longer exists, or a name that is defined more than once
is counted separately and
**excluded** from the accuracy ratio. "We could not measure it" is not "the model
was wrong".

**Suspicious improvements.** When a class's metrics improve while its public
interface shrinks, the change is marked `suspicious`: part of the improvement
may come from deleting work rather than restructuring it. Every member that
disappeared is first searched for in the rest of the project; found elsewhere,
it counts as `moved` (an Extract Class does exactly this) and raises no
suspicion. Only members that are gone everywhere count as `deleted`. This is a
question, not a verdict: deleting dead code shrinks the interface too, and the
check cannot see a broken call site. With the default
`verify.treat_suspicious_as_regression: true`, `--fail-on-regression` also fails
on a suspicious change.

**Calibration.** A suggestion may state a `confidence` for each prediction.
`verify` then reports a Brier score and the expected calibration error (ECE):
does the model's "80% sure" come true about 80% of the time? A prediction
without a confidence is left out of both and counted separately; it is never
treated as low confidence.

**Schema versions.** `verify` refuses a baseline report written under a different
scan schema: the same code produces different numbers under different metric
rules. It stops with exit code 1 before scanning and says which schema each side
uses. After upgrading RefactorLens, regenerate the baseline report with the new
version. Which release changed what is in the
[changelog](../CHANGELOG.md).

| Option | Meaning |
|---|---|
| `--before`, `-b` | Baseline scan report. Defaults to the most recent one. |
| `--advice`, `-a` | Advice JSON. If given, the model's predictions are checked. |
| `--applied` | Which suggestions you applied, e.g. "god:OrderManager=1". Repeatable. Without it, every suggestion is scored. |
| `--config`, `-c` | Path to rlens.yaml. |
| `--output-dir`, `-o` | Report directory (overrides the config). |
| `--no-report` | Skip the report files and only print to the terminal. |
| `--fail-on-regression` | Exit with code 1 if anything regressed (useful in CI). |
| `--format` | What to print on stdout: the tables, or the report itself. table, json or markdown. Default: `table`. |

## apply

```bash
rlens apply . --advice reports/<file>.json --dry-run    # print the patch request
rlens apply . --advice reports/<file>.json              # suggestion 1 of the only target
rlens apply . --advice reports/<file>.json --target app.orders:Orders --suggestion 2
```

`apply` asks the model for a patch that implements one suggestion, applies it in
a separate git worktree, runs **your** test command there, and measures the
result the way `verify` does. It needs a git repository with a clean working
tree, and a test command in `rlens.yaml`:

```yaml
tests:
  command: "pytest -q"     # runs in the worktree, at the repository root
  timeout: 300
```

What it guarantees:

- Your working tree, your branch and your HEAD never change. The patch lands on
  a new branch, `rlens/<run-id>/<target>`, which you review and merge yourself.
  **RefactorLens never merges.**
- The patch may touch only the target's file and `apply.allow_files`; the commit
  contains only the files the patch touched.
- Every line the patch does not remove stays byte for byte the same. Added lines
  get the line ending the file uses most. If an added line becomes the last line
  of the file, it ends with a line ending unless the patch marks it with
  `\ No newline at end of file`.
- A patch is applied whole or rejected with the reason. Renames, copies, file mode
  changes and binary files are not supported and are rejected. One exception: a
  line without a diff marker at the end of a hunk is read as the model's comment
  and skipped.
- If your tests fail, the worktree and the branch are deleted and the outcome is
  `broken`: no metric change counts.
- The model gets one repair attempt for a reply that cannot be applied, and every
  reply is kept in the report.
- The patch request carries the suggestion's text but not the model's own
  predictions, so the patch cannot be written to make them come true.

The request holds the **whole** target file and every file in
`apply.allow_files`.

If `advise` marked the suggestion `rejected`, `apply` says so and gives the reason before
it asks the model, then goes on: the decision is yours. Other notes `advise` left on the
suggestion are shown too. They go to stderr and are not sent to the model. The report
keeps them as `advice_status` and `advice_notes`. This `rejected` is about the suggestion;
the outcome `rejected` below is about the patch.

If the target's name is defined more than once in its file, `apply` stops with
exit code 1 before asking the model: the name does not say which definition to
change. Rename one of them. `@overload` stubs do not count.

Outcomes are `improved`, `regressed`, `mixed`, `unchanged` and `suspicious`, as in
`verify`, plus `broken` (tests failed), `rejected` (no applicable patch) and
`no_gate` (no usable tests, see below). A finished run exits 0 whatever the
outcome; read the outcome from the report.

The report also names what the patch did — `extract_method`, `move_method`,
`extract_class`, `inline`, `rename` or `unknown`, each with a confidence — by
comparing the code before and after with `ast`. When a member moved but a thin
method delegating to it stayed behind, the report says so. Those wrappers are why
NOM and LCOM4 often stay put after an Extract Class.

**A project without tests.** If `tests.command` is not set and
`chartests.enabled_when_no_tests` is true (the default), `apply` first asks the
model for characterization tests (see [`chartests`](#chartests)) and uses them as
the gate. If none of them passes on the unchanged code, no patch is requested and
the outcome is `no_gate`. Those tests live only in the worktree and are never
committed.

| Option | Meaning |
|---|---|
| `--advice`, `-a` | Advice JSON from `rlens advise`. Required. |
| `--target`, `-t` | Which target in the advice file (module:Name). |
| `--suggestion`, `-s` | Which suggestion of that target. Default: `1`. |
| `--config`, `-c` | Path to rlens.yaml. |
| `--provider`, `-p` | Override the configured provider. |
| `--model`, `-m` | Override the configured model name. |
| `--output-dir`, `-o` | Report directory (overrides the config). |
| `--no-report` | Skip the report files. |
| `--no-cache` | Ignore the response cache and always call. |
| `--dry-run` | Print the patch request and stop. Needs no API key. |

## chartests

```bash
rlens chartests . --target inventory.stock:Stock --dry-run
rlens chartests . --target inventory.stock:Stock
```

`chartests` asks the model for *characterization tests*: pytest tests that record
what a class does today. They run on the unchanged code in a worktree. Every test
that fails is dropped, the rest must pass a second run too, and the pass rate is
reported. The surviving tests go to `reports/chartests-*.py`; moving them into
your test suite is up to you. They pin down current behaviour, bugs included, and
do not claim it is correct.

**This runs test code written by the model** against your code, with a time limit
and in a separate worktree, but not in a sandbox. Use `--dry-run` to see the
request, and do not use it on a machine where you would not run a stranger's
tests.

The request holds the whole file that contains the class.

`chartests.python` must be your project's Python, with pytest installed. It is not
RefactorLens's own: when RefactorLens is installed with pipx, your dependencies
are not in its environment.

| Option | Meaning |
|---|---|
| `--target`, `-t` | Class to characterize (module:Name). Required. |
| `--config`, `-c` | Path to rlens.yaml. |
| `--provider`, `-p` | Override the configured provider. |
| `--model`, `-m` | Override the configured model name. |
| `--output-dir`, `-o` | Report directory (overrides the config). |
| `--no-cache` | Ignore the response cache and always call. |
| `--dry-run` | Print the request and stop. Needs no API key. |

## loop

```bash
rlens loop . --target app.orders:Orders --dry-run     # print the first request
rlens loop . --target app.orders:Orders               # up to loop.max_iter iterations
rlens loop . --target app.orders:Orders --max-iter 5
```

`loop` runs `advise` → `apply` (suggestion 1, always) → measure, then asks again
with feedback about the previous attempt: which predictions held and which missed
(directions only, never threshold numbers), whether the tests passed, whether
public members were deleted. It has the same requirements as `apply`, including a
target name that is defined only once in its file.

Every iteration starts from HEAD; changes do not build on each other. The loop
stops when every prediction held and the tests passed, at the iteration limit, or
when the call budget runs out.

The report gives, per iteration and overall: prediction accuracy, whether the
tests passed, the suspicious rate, the Brier score of the stated confidences, and
the number of calls. Each iteration that passes the tests leaves its own branch. An
iteration that used a suggestion `advise` rejected is named, with the reason.

| Option | Meaning |
|---|---|
| `--target`, `-t` | Class or function to work on (module:Name). Required. |
| `--max-iter` | Most iterations (overrides loop.max_iter). |
| `--config`, `-c` | Path to rlens.yaml. |
| `--provider`, `-p` | Override the configured provider. |
| `--model`, `-m` | Override the configured model name. |
| `--output-dir`, `-o` | Report directory (overrides the config). |
| `--no-report` | Skip the report files. |
| `--no-cache` | Ignore the response cache and always call. |
| `--dry-run` | Print the first advice request and stop. Needs no key. |

## diff

```bash
rlens diff origin/main..HEAD                          # tables
rlens diff origin/main..HEAD --format pr-comment      # markdown for a pull request
rlens diff origin/main..HEAD --fail-on new-violation  # CI gate: new findings only
```

`diff` checks out both revisions in temporary worktrees outside your repository,
scans them with today's config, and reports what `verify` reports — metric
changes, violation and smell changes, suspicious improvements — plus the
refactorings detected in the changed files. It calls no model and leaves your
working tree alone.

A *finding* is an architecture violation, a smell, or a value over its threshold.
The pull request comment puts findings with the same cause on one line, such as
`too_many_params` and `PARAMS` of one function, with the measured value before and
after. The tables and the JSON report list each finding separately.

- `--fail-on new-violation` fails only on findings that are not accepted: by
  `.rlens-baseline.json` when it exists, otherwise by the base revision. That is a
  ratchet: an existing codebase is not blocked by what it already has, but nothing
  new gets in.
- `--fail-on regression` fails when a metric got worse.

New to a team project? See [Starting with a team](#starting-with-a-team).

**Candidates.** `feature_envy_candidate` never fails `new-violation`. It goes by names
alone, so it can mistake a module (`signal.SIGTERM`) for an object. A new one is still
listed, marked "candidate, does not fail the build"; in the JSON report it is in
`new_findings` and in `non_gating_findings`.

**Renamed and moved code.** A finding is identified by the name of its function, class
or module. When that name changes, a finding the old code already had is reported as
moved with the code (`relocated_findings` in the JSON report), not as new or resolved.
This happens only when the match is certain: the old definition is gone, at least 80%
of the lines are the same, and no other candidate is as similar. When a file or class
was matched, what kept its name inside it follows. Otherwise the finding stays new, and
so does any finding the old code did not have.

A baseline file lists findings by name. If the change renames code whose findings are
accepted there, the comparison passes, but run `rlens baseline update` in the same
change: later comparisons see only the new name and report it as new.

**Nothing measured.** When no module could be measured at the newer revision but
the base has modules, both gates fail. `new-violation` also fails when both sides
are empty and the baseline file still accepts findings. A project that cannot be
measured does not pass.

| Option | Meaning |
|---|---|
| `--path` | Directory to scan on both sides, inside the repository. Default: `.`. |
| `--config`, `-c` | Path to rlens.yaml. |
| `--format` | table, json or pr-comment (markdown for a PR). Default: `table`. |
| `--fail-on` | Exit 1 on: none, regression (a metric got worse), new-violation (a finding not in the baseline, or not in base; feature_envy_candidate is shown but never fails). Default: `none`. |
| `--baseline` | Accepted findings. Defaults to .rlens-baseline.json in --path if it exists. |

### Starting with a team

Turn the gate on last. The steps are for the
[GitHub Action](../action/README.md); its `fail-on` input is `--fail-on` here.

**1. Only comment.** Keep `fail-on: none`, the default. Every pull request gets the
comment and findings never fail the build. After a few pull requests, ask of each new
finding: would we have wanted to fix this?

**2. Match the limits you already enforce.** If ruff or flake8 has
`max-complexity: 15`, put this in `rlens.yaml` in your project root:

```yaml
thresholds:
  cyclomatic_complexity: {warn: 16, critical: 20}
```

It is 16 because those tools report values *above* their limit, and RefactorLens reports
values *at or above* `warn`. The match is not exact: RefactorLens also counts each extra
`and`/`or` and comprehensions, which ruff does not, so code that ruff accepts can still
be reported.

A looser limit also misses real problems. In 60 pipx commits, this setting cut the
failing ones from 12 to 8, but of the 9 we had judged to be real problems, only 5 still
failed. That is one project, judged by one person.

`diff` measures both sides with the `rlens.yaml` you have checked out, so changing a
limit does not by itself create new findings. It also means a pull request that loosens
a limit is judged by the looser one: review changes to that file like code.

**3. Turn the gate on.** Set `fail-on: new-violation`. Findings the base branch already
has do not fail the build.

You do not need a baseline file for this. Add one with
[`rlens baseline update`](#baseline-update) only if you want the accepted findings as a
list in your repository. Then that list alone decides: a finding missing from it fails
even if the base branch already has it, so run the command again after making a limit
stricter.

## hotspots

```bash
rlens hotspots .                      # the 10 highest scores of the last 365 days
rlens hotspots . --top 25 --days 180
rlens hotspots . --format json
```

`hotspots` answers "where is complex code changing often?". For every file `scan` would
measure, it multiplies two numbers:

- **Changes:** the commits that touched the file in the window, merges not counted. The
  window ends at the date of the last commit, not today, so the same commit always gives
  the same result.
- **Complexity:** the file's `total_complexity`, one plus every decision point in it (see
  [metrics.md](metrics.md#descriptive-measures)).

This is the top of the table for the [click](https://github.com/pallets/click) repository
at commit `433aba86`:

```text
│ # │ File                      │ Changes │ Complexity │ Score │
│ 1 │ src/click/core.py         │      63 │        562 │ 35406 │
│ 2 │ src/click/_termui_impl.py │      22 │        135 │  2970 │
│ 3 │ src/click/types.py        │      18 │        132 │  2376 │
```

**How to read it.** Only the order matters. Start at the top and ask whether the file's
complexity makes those changes harder. Scores of two projects cannot be compared.

**What it does not say.** A high score is not proof of bad code: a central file of a
healthy project changes often too. There is no threshold, no warning and nothing that can
fail a build. The idea follows Adam Tornhill's work on hotspots.

**Dormant.** Files that did not change in the window are listed apart, most complex first:
the five most complex in the table, all of them in the JSON. They may be complex, but
nobody is working on them now. Files without any branch are left out, and so are files with
uncommitted changes.

**Renames.** Changes made under an old name count for today's name, across several renames
and from outside the scanned directory. Git recognises a rename when the old and new
contents are similar enough. A file split off from another one, or copied, starts at its
own first commit. A path that was deleted and created again counts as one file.

Known limits. In these cases a file's earlier changes can be missing, or counted for
another file that has the old name:

- A rename made in the merge commit itself is not followed. Files that came in with
  `git subtree add` lose their earlier changes.
- A file is renamed, a new file takes the old name, and another branch keeps editing the
  old file under the old name.
- A file is renamed and a new file takes the old name in the same commit.
- A file was renamed before the window, and a branch still uses the old name.
- A file is created on two branches separately, or deleted and created again on a branch
  while work goes on elsewhere, and is renamed later.

Git does not search for similar files in a commit that adds and deletes too many Python
files (more than 1000 of each, for example). The output says when that happened; a file
renamed and edited in such a commit is not followed.

**Uncommitted work.** Complexity is measured on the files as they are now, changes are
counted from commits. A file that is not in the last commit has no count and is not ranked;
the output says how many there are.

**Shallow clones.** When the fetched history starts inside the window, changes are missing.
Counts can be too low, or too high for a file that took the old name of another one, and an
old file can look dormant; the output warns and suggests `git fetch --unshallow`.
On GitHub Actions, `actions/checkout` needs `fetch-depth: 0`. In a partial clone
(`--filter=blob:none`) `hotspots` does not download the missing contents; it then follows
only files that were renamed without any edit, and says so. Those counts can be too low or
too high as well.

The JSON has its own `schema_version` and always lists every changed file; `--top` only
cuts the table. Paths are relative to the scanned directory. Nothing is written to disk,
and nothing is sent anywhere.

| Option | Meaning |
|---|---|
| `--config`, `-c` | Path to rlens.yaml. |
| `--top`, `-n` | Rows in the table. The JSON always lists every file. Default: `10`. |
| `--days` | Length of the window, counted back from the last commit. Default: `365`. |
| `--format` | What to print on stdout: the tables, or the report itself. table or json. Default: `table`. |

## baseline update

```bash
rlens baseline update                 # accept today's findings
```

Writes every current finding to `.rlens-baseline.json` in the project directory.
Commit that file with your code. If nothing could be measured, the command exits 1
and leaves the file as it was.

The file has its own schema, so a new RefactorLens version still reads an old one.
When the version changes how something is measured, a finding can get a new name and
show up as new. The [changelog](../CHANGELOG.md) says when to run this command after
upgrading.

| Option | Meaning |
|---|---|
| `--config`, `-c` | Path to rlens.yaml. |

## bench run

LensBench is the research harness behind the project's experiments; you do not
need it to use the tool. What it measures and where it stands is in
[research.md](research.md#lensbench).

```bash
rlens bench run --suite bench/lensbench-v1/suite.yaml --dry-run    # plan and call count
rlens bench run --suite bench/lensbench-v1/suite.yaml --provider groq --model <model-id>
```

The suite files are in the repository, not in the installed package, so run it
from a clone. A run stopped by a rate limit keeps what it finished and continues
when you run the same command again.

| Option | Meaning |
|---|---|
| `--suite` | Suite file (YAML). Required. |
| `--provider`, `-p` | Provider. |
| `--model`, `-m` | Model name. |
| `--models` | Models file; runs every model in it. |
| `--root` | Base for the suite's projects. Default: `.`. |
| `--out`, `-o` | Results directory. |
| `--dry-run` | Print the plan and its call count, call nothing. |
| `--wait-minutes` | When every model is rate limited, wait this long and retry (0: stop). |

## bench report

```bash
rlens bench report bench/results/<model>/<file>.json
```

Prints the tables and the pre-registered verdicts. It refuses to mix results whose
suite, project or prompt hashes differ.

| Option | Meaning |
|---|---|
| `--output`, `-o` | Markdown file. |
| `--models` | Models file; verdicts use its pre-registered (primary) models only. |
| `--root` | Base of bench/results/, where removed models' journals are read. Default: `.`. |

## Machine-readable output

`--format` prints the report itself on stdout instead of the tables: `json` for
`scan`, `arch`, `verify`, `diff` and `hotspots`, `markdown` for `verify`, and
`pr-comment` for `diff`. It is the same content as the report file, which `scan`,
`arch` and `verify` still write unless you pass `--no-report`. Status lines go to stderr, so
the output can be piped. `advise`, `explain`, `apply` and `loop` write their JSON
and markdown to files only.

Every report carries a `schema_version`. Example files are in
[examples/sample_reports](../examples/sample_reports/README.md).

## Exit codes

| Code | Meaning |
|---|---|
| 0 | Success |
| 1 | An error (config, provider, unwritable report), or a gate you asked for failed: `--fail-on-violation`, `--fail-on-regression`, `--fail-on` |
| 2 | Invalid command usage |

## Configuration

RefactorLens works without a config file. To change something, put `rlens.yaml` in
your project root; it is searched for upward from the scanned path. Your file is
merged over the defaults, so write only what you change.

Unknown keys are an **error**, not a warning. A typo like `max_nestings` would
otherwise leave you silently running on defaults.

These are all the settings with their default values:

```yaml
provider:
  name: groq                   # groq, gemini, nvidia, ollama or openai_compatible
  model: null                  # required for advice; there is no default model
  base_url: null               # null: the provider's own address
  timeout_seconds: 60
  max_retries: 3
  max_output_tokens: null      # null: the provider's own limit
  api_key_env: null            # openai_compatible only

scan:
  include: ["."]               # relative to the directory you scan
  exclude: ["tests/", "venv/", ".venv/", "migrations/", "build/", "dist/"]
  output_dir: reports/

thresholds:
  cyclomatic_complexity: {warn: 10, critical: 20}
  max_params: {warn: 5}
  max_nesting: {warn: 4}
  lcom4: {warn: 5, critical: 10}
  dcc: {warn: 7}
  wmc: {warn: 50}
  nom: {warn: 20}
  by_layer: {}                 # see Layers below

smells:
  god_class: {nom: 20, wmc: 50, lcom4: 3}
  data_class: {max_nom: 5, accessor_ratio: 0.7}
  feature_envy: {ratio: 2.0, min_accesses: 3}
  long_method: {loc: 40}

arch:
  enabled: true
  layers: {}                   # see Layers below
  scheme:
    layers: [presentation, application, domain, infrastructure]
    allowed:
      presentation: [application, domain]
      application: [domain]
      infrastructure: [domain]
      domain: []
    allow_skip: false

advise:
  top_n: 3
  max_context_tokens: 12000
  temperature: 0.2

budget:
  max_calls_per_run: 10
  max_tokens_per_call: 4000    # limits the code in a prompt; the instructions are extra

cache:
  enabled: true
  dir: .rlens-cache/

verify:
  treat_suspicious_as_regression: true

tests:
  command: null                # your test command; `apply` and `loop` need it
  timeout: 300                 # seconds

apply:
  allow_files: []              # files besides the target's own that a patch may touch
  keep_failed: false           # keep a failed worktree for inspection
  max_output_tokens: 16384

chartests:
  enabled_when_no_tests: true
  per_method_cases: 3
  python: python               # your project's Python, with pytest installed

loop:
  max_iter: 3
```

`arch.conventions` and `arch.min_confidence` are accepted but have no effect yet;
they belong to layer inference, which is not implemented.

### Providers

| `provider.name` | API key variable | Default address |
|---|---|---|
| `groq` | `GROQ_API_KEY` | `https://api.groq.com/openai/v1` |
| `gemini` | `GEMINI_API_KEY` | `https://generativelanguage.googleapis.com/v1beta` |
| `nvidia` | `NVIDIA_API_KEY` | `https://integrate.api.nvidia.com/v1` |
| `ollama` | none | `http://localhost:11434` |
| `openai_compatible` | the variable named in `provider.api_key_env` | none; `provider.base_url` is required |

Put the key in the environment, or in a `.env` file in the scanned directory or
one of its parents. A variable that is already set wins over the file. The key
itself never goes into `rlens.yaml`: a `provider.api_key` field is refused.
`provider.api_key_env` is only for `openai_compatible`; without it the request is
sent without a key.

```yaml
provider:
  name: openai_compatible
  model: <model-id>
  base_url: http://localhost:1234/v1
  api_key_env: MY_LLM_KEY        # optional: the variable's name, not the key
```

Patches are longer than advice replies. If a reply is cut off, raise
`provider.max_output_tokens`, or `apply.max_output_tokens` for `apply`.

### Layers

Layers are declared by path prefix, relative to the directory you scan. If you
already keep an `import-linter` layers contract, it is read when `arch.layers` is
not set.

```yaml
arch:
  layers:
    presentation: ["src/myapp/cli.py", "src/myapp/views/"]
    application: ["src/myapp/services/"]
    domain: ["src/myapp/domain/"]
    infrastructure: ["src/myapp/db/", "src/myapp/clients/"]
```

The default scheme assumes dependencies point inward, with infrastructure
implementing interfaces the domain owns. In a classic layered project where
services call a database client directly, every such call is a violation. If that
is your design, allow it:

```yaml
arch:
  scheme:
    layers: [presentation, application, domain, infrastructure]
    allowed:
      presentation: [application, domain]
      application: [domain, infrastructure]
      infrastructure: [domain]
      domain: []
```

A threshold can differ per layer. Coupling that is normal for a presentation
module can be a warning sign in the domain:

```yaml
thresholds:
  by_layer:
    domain:
      dcc: {warn: 4}
```
