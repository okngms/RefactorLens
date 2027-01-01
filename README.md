# RefactorLens

**Measure the design of your Python code, ask an AI for refactoring advice based
on those measurements, then check whether the advice did what it promised.**

## What it does

1. **It measures.** `rlens scan` reads your code and reports design metrics:
   complexity, coupling, cohesion and size, per class and per function.
2. **It asks with evidence.** `rlens advise` sends the worst classes and functions to
   a model you choose, together with their numbers. Every suggestion must predict what
   it will change, for example "WMC down, DCC up".
3. **It checks.** After you make the change, `rlens verify` measures again and tells
   you which predictions came true.

Step 1 works on its own. It needs no AI, no account and no network.

## Install

```bash
pipx install refactorlens     # recommended: its own isolated environment
pip install refactorlens      # or into the current environment
```

Requires Python 3.11 or newer.

If you are upgrading, read the notes first:
[from 3.1.0](https://github.com/okngms/RefactorLens/blob/main/CHANGELOG.md#upgrading-from-310),
[from 3.0.x](https://github.com/okngms/RefactorLens/blob/main/CHANGELOG.md#upgrading-from-301),
[from 2.x](https://github.com/okngms/RefactorLens/blob/main/CHANGELOG.md#upgrading-from-230).
3.0.0 was the first stable release.

## First scan

Run these in your project directory. Neither needs an API key.

```bash
rlens scan .
rlens explain . --no-llm
```

`scan` prints tables and writes a JSON report to `reports/`. `explain --no-llm` puts
the same measurements into sentences, using fixed templates. Your code is parsed, not
executed, and nothing leaves your machine.

You may want to add `reports/` and `.rlens-cache/` to your `.gitignore`.

## Reading the output

This is real output for
[`examples/messy_project`](https://github.com/okngms/RefactorLens/tree/main/examples/messy_project),
a small project that is badly designed on purpose. The module table and the notes
below it are left out here.

```
Class metrics
┌─────────────────────────────┬───────┬─────┬─────┬───────┬─────┬────────┐
│ Class                       │ Layer │ NOM │ WMC │ LCOM4 │ DCC │ Smells │
├─────────────────────────────┼───────┼─────┼─────┼───────┼─────┼────────┤
│ god:OrderManager            │ —     │  25 │  49 │     4 │   8 │ envy   │
│ reporting:ReportBuilder     │ —     │   6 │   7 │     2 │   0 │        │
│ models:Customer             │ —     │   6 │   6 │     3 │   0 │        │
│ services:Order              │ —     │   4 │   6 │     2 │   2 │        │
│ models:Product              │ —     │   4 │   5 │     2 │   0 │        │
│ models:OrderLine            │ —     │   3 │   3 │     1 │   1 │        │
│ services:ShippingCalculator │ —     │   1 │   2 │     1 │   0 │        │
│ services:AuditEntry         │ —     │   1 │   1 │     1 │   0 │        │
│ services:EmailNotifier      │ —     │   1 │   1 │     1 │   0 │        │
│ services:Invoice            │ —     │   1 │   1 │     1 │   0 │        │
└─────────────────────────────┴───────┴─────┴─────┴───────┴─────┴────────┘

Functions over threshold
┌────────────────────────────┬────┬────────┬─────────┬─────┐
│ Function                   │ CC │ Params │ Nesting │ LOC │
├────────────────────────────┼────┼────────┼─────────┼─────┤
│ utils.classify_order       │ 15 │      7 │       1 │  24 │
│ utils.deep_transform       │  8 │      1 │       7 │  14 │
│ utils.build_shipping_label │  2 │      7 │       0 │   3 │
└────────────────────────────┴────┴────────┴─────────┴─────┘

8 items over threshold.
```

This project sets a stricter LCOM4 threshold than the default, so more rows count as over
threshold. The first row is the interesting one: `OrderManager` has 25 methods in 4 unrelated
groups and depends on 8 other classes of the project.

| Metric | What it tells you |
|---|---|
| NOM | Number of methods in the class |
| WMC | Total complexity of those methods |
| LCOM4 | How many groups the methods fall into that share no attribute and do not call each other; 1 is cohesive |
| DCC | How many other classes of your project the class refers to |
| CC | Cyclomatic complexity: one plus the number of branches |
| Params, Nesting, LOC | Parameters, deepest block nesting, lines of code without comments and docstrings |

- **WARN and CRITICAL.** Each metric has a warning threshold and some have a critical
  one. In the terminal a value at the warning level is yellow and at the critical level
  red. In a prompt sent to a model the same values carry `[WARN]` or `[CRITICAL]`.
- **`—` means "not computed", not zero.** A class without methods has no LCOM4. In the
  `Layer` column it means that no layer is declared.
- **Smells** name a pattern, such as `god_class` or `long_method`; `envy` is short for
  `feature_envy_candidate`.

A value over a threshold is a reason to look, not proof of a problem. Definitions,
default thresholds and all smells:
[docs/metrics.md](https://github.com/okngms/RefactorLens/blob/main/docs/metrics.md).

## Commands

| Command | What it does | Calls a model |
|---|---|---|
| [`rlens scan`](https://github.com/okngms/RefactorLens/blob/main/docs/commands.md#scan) | Measure a project, print the tables, write a JSON report | no |
| [`rlens arch`](https://github.com/okngms/RefactorLens/blob/main/docs/commands.md#arch) | Map layers, list layer violations, import cycles and module coupling | no |
| [`rlens advise`](https://github.com/okngms/RefactorLens/blob/main/docs/commands.md#advise) | Ask for refactoring advice on the worst classes and functions | yes |
| [`rlens explain`](https://github.com/okngms/RefactorLens/blob/main/docs/commands.md#explain) | Put the measurements into words; experimental unless you pass `--no-llm` | only without `--no-llm` |
| [`rlens verify`](https://github.com/okngms/RefactorLens/blob/main/docs/commands.md#verify) | Measure again after a change and score the predictions | no |
| [`rlens apply`](https://github.com/okngms/RefactorLens/blob/main/docs/commands.md#apply) | Turn one suggestion into a patch on a separate git branch, kept only if your tests pass | yes |
| [`rlens chartests`](https://github.com/okngms/RefactorLens/blob/main/docs/commands.md#chartests) | Write tests that record what a class does today | yes |
| [`rlens loop`](https://github.com/okngms/RefactorLens/blob/main/docs/commands.md#loop) | Repeat advise, apply and measure, feeding each result back | yes |
| [`rlens diff`](https://github.com/okngms/RefactorLens/blob/main/docs/commands.md#diff) | Compare two git revisions; can fail a CI build | no |
| [`rlens hotspots`](https://github.com/okngms/RefactorLens/blob/main/docs/commands.md#hotspots) | Rank files by how often they change times how complex they are, from the git history | no |
| [`rlens baseline`](https://github.com/okngms/RefactorLens/blob/main/docs/commands.md#baseline-update) | Accept today's findings, so `diff` fails only on new ones | no |
| [`rlens bench`](https://github.com/okngms/RefactorLens/blob/main/docs/commands.md#bench-run) | Research harness for comparing models; not needed for normal use | yes |

`apply`, `chartests`, `loop`, `diff`, `hotspots` and `advise --by hotspot` need a git
repository; the others do not.

`rlens <command> --help` lists the options. Details and examples:
[docs/commands.md](https://github.com/okngms/RefactorLens/blob/main/docs/commands.md).

## Getting AI advice

First choose a [provider](#providers). Then:

```bash
rlens scan .                   # 1. measure; this is the "before" report
rlens advise . --dry-run       # 2. see exactly what would be sent
rlens advise .                 # 3. ask about the 3 worst targets
```

4. Make one of the suggested changes yourself.
5. **Run your tests.**
6. Measure again and score the prediction. Use the report name that `advise` printed:

```bash
rlens verify . --advice reports/<file>.json --applied "god:OrderManager=1"
```

`--applied` says which suggestion you followed: here, the first one for `OrderManager`.
This is part of the real output for one such change, suggested by a model in the
project's first experiment:

```
│ god:OrderManager        │ improved │ WMC 49→25, DCC 8→4 │

│ Suggestion                                            │ Metric │ Predicted │ Actual │   │
│ 1. Extract the four components into dedicated classes │ LCOM4  │ down      │ same   │ ✗ │
│                                                       │ NOM    │ down      │ same   │ ✗ │
│                                                       │ WMC    │ down      │ down   │ ✓ │
│                                                       │ DCC    │ up        │ down   │ ✗ │

prediction accuracy: 1/4 (25%)
```

The class did get simpler, and the model was wrong about three of its four predictions.

**Step 5 is not optional. No change in the metrics counts unless your behaviour tests
pass.** A change can improve every number and still break the program, and `verify`
cannot see that.

`rlens apply` automates steps 4 to 6 on a separate git branch. It runs your own test
command, deletes the branch if the tests fail, and never merges: you review the branch.

## Providers

Put your settings in `rlens.yaml` in the project root:

```yaml
provider:
  name: groq
  model: <model-id>      # from your provider's documentation
```

There is no default model, because providers change their catalogues often.

| `name` | Runs | Where the key goes |
|---|---|---|
| `groq` | cloud | `GROQ_API_KEY` |
| `gemini` | cloud | `GEMINI_API_KEY` |
| `nvidia` | cloud | `NVIDIA_API_KEY` |
| `ollama` | on your machine | no key |
| `openai_compatible` | any server with an OpenAI-style API (LM Studio, vLLM, a gateway) | the variable you name in `api_key_env`; no key if you leave it out |

Set the variable in your environment or in a `.env` file in the project, and keep `.env`
out of git. Never write the key itself into `rlens.yaml`. For `openai_compatible`, also
give the address:

```yaml
provider:
  name: openai_compatible
  model: <model-id>
  base_url: http://localhost:1234/v1
  api_key_env: MY_LLM_KEY      # the variable's name, not the key
```

**What leaves your machine:**

- `scan`, `arch`, `verify`, `diff`, `hotspots`, `baseline` and `explain --no-llm` send
  nothing.
- `advise` sends the source of each selected class or function, its measurements, and the
  signatures of the project classes it depends on. Where its layer is declared, it also
  sends the layer rules, smells and the violations involving its module. With
  `--by hotspot` it also sends how many commits changed the target's file.
- `apply` and `chartests` send the whole file that holds the target, and `apply` also the
  files you list in `apply.allow_files`. `loop` sends what `advise` and `apply` send.
- `explain` without `--no-llm` sends module and class names, measurements and architecture
  violations, but no source code.

Add `--dry-run` to any of these commands to print the request without sending it. It needs
no key. With `ollama`, or a server on your own machine, the code stays with you.

## Teams and CI

Compare a branch with main, and fail only on **new** findings:

```bash
rlens diff origin/main..HEAD --fail-on new-violation
```

A finding is a value over its threshold, a smell, or a layer violation. Findings that
main already has do not fail the build, even if the code was renamed or moved. To accept today's findings explicitly, run this
and commit the `.rlens-baseline.json` it writes:

```bash
rlens baseline update
```

As a GitHub Action, start with only a comment on each pull request:

```yaml
name: refactorlens
on: pull_request

permissions:
  contents: read
  pull-requests: write   # to post the comment

jobs:
  refactorlens:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v7
        with:
          fetch-depth: 0       # the base commit must be available
      - uses: okngms/RefactorLens/action@v3.2.0
        with:
          fail-on: none        # comment only; new-violation turns the gate on
```

Turn the gate on when the comments look right to your team:
[Starting with a team](https://github.com/okngms/RefactorLens/blob/main/docs/commands.md#starting-with-a-team).
The Action's inputs are listed in
[action/README.md](https://github.com/okngms/RefactorLens/blob/main/action/README.md).

Other gates: `scan --fail-on-violation`, `arch --fail-on-violation`,
`verify --fail-on-regression` and `diff --fail-on regression`.

| Exit code | Meaning |
|---|---|
| 0 | Success |
| 1 | An error, or a gate failed |
| 2 | Invalid command usage |

If no module can be measured any more, for example after a wrong path pattern, the `verify`
and `diff` gates fail instead of passing silently.

## Configuration

Everything has a default, so `rlens.yaml` is optional. It is searched for upward from the
directory you scan. A typical file:

```yaml
scan:
  include: ["src/"]                  # relative to the directory you scan
  exclude: ["tests/", "migrations/"]

thresholds:
  cyclomatic_complexity: {warn: 12, critical: 25}
  max_params: {warn: 6}

arch:
  layers:                            # turns on the layer rules
    presentation: ["src/myapp/cli.py", "src/myapp/views/"]
    application: ["src/myapp/services/"]
    domain: ["src/myapp/domain/"]
    infrastructure: ["src/myapp/db/"]

tests:
  command: "pytest -q"               # used by apply and loop
```

| Setting | Use it to |
|---|---|
| `scan.include`, `scan.exclude` | Choose what is measured |
| `thresholds` | Change when a value is flagged |
| `arch.layers` | Declare layers, so that `arch` can check who may import whom |
| `provider` | Choose the model |
| `tests.command` | Tell `apply` and `loop` how to run your tests |

An unknown key is an error, so a typo cannot silently leave you on the defaults. Every
setting with its default:
[docs/commands.md](https://github.com/okngms/RefactorLens/blob/main/docs/commands.md#configuration).

## Known limitations

- **The link to bugs is not validated.** We tested whether LCOM4 and `god_class` point at
  files that later need bug fixes, on the history of 11 open-source projects. The result is
  undecided for both: the data shows neither a relation nor its absence. Read `god_class` as
  "large and possibly unfocused, take a closer look", not as "must be split".
  [Numbers](https://github.com/okngms/RefactorLens/blob/main/docs/metrics.md#no-validated-link-to-later-bugs).
- **LCOM4 also flags good data classes.** A class with one accessor per field has methods
  that share nothing, so it scores high. In the output above, `Customer` is such a class.
  WMC and DCC separate overloaded classes from data holders more reliably.
- **Names are resolved on a best-effort basis.** RefactorLens reads the syntax tree (`ast`)
  and has no type information. On a hand-counted sample of 36 classes, DCC found 96.1% of
  the real references, and 97.4% of what it counted was right.
- **Module-level code is not measured.** Only functions and classes are. A project written
  as scripts will look emptier than it is.
- **`chartests` runs test code written by the model**, and so does `apply` on a project
  without a test command. It runs in a separate worktree with a time limit, but not in a
  sandbox.
- **Python only.**

The full list, with measurements:
[docs/metrics.md](https://github.com/okngms/RefactorLens/blob/main/docs/metrics.md#known-limitations).

## More

- [docs/metrics.md](https://github.com/okngms/RefactorLens/blob/main/docs/metrics.md): metric definitions, thresholds, smells, limitations
- [docs/commands.md](https://github.com/okngms/RefactorLens/blob/main/docs/commands.md): every command, option and setting
- [docs/research.md](https://github.com/okngms/RefactorLens/blob/main/docs/research.md): the research question, the experiments, how the metrics were checked
- [FINDINGS.md](https://github.com/okngms/RefactorLens/blob/main/FINDINGS.md) and [FINDINGS-2.md](https://github.com/okngms/RefactorLens/blob/main/FINDINGS-2.md): how well models predict the effect of their own advice
- [CHANGELOG.md](https://github.com/okngms/RefactorLens/blob/main/CHANGELOG.md): what changed, and when to regenerate reports
- [STRUCTURE.md](https://github.com/okngms/RefactorLens/blob/main/STRUCTURE.md): a map of the code and the development setup, for contributors

License: [MIT](https://github.com/okngms/RefactorLens/blob/main/LICENSE)
