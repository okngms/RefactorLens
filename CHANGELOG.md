# Changelog

Scan, advice and explain reports carry their own `schema_version`; `verify`
refuses to compare scan reports whose schema versions differ. After upgrading,
regenerate any `before` report with the new version.

## Unreleased

**The advice schema is now 3; the other schemas are unchanged.** The fields are the same and
`verify --advice` and `apply --advice` still read older advice files. Prompts are unchanged,
so cached replies are still used.

- **Fixed: `advise` no longer rejects a move that can remove an open layer violation.** When
  a `domain` module already imports `infrastructure`, moving that code to `infrastructure`
  was marked `rejected`. It is now kept with a note that names the violation. Without such an
  import violation (`LV-DIR` or `LV-SKIP`) the move is still rejected. The share of
  `rejected` suggestions is therefore not comparable with reports of schema 2.
- **Fixed: `advise` no longer crashes when a reply has `addresses_smells` as `null` or a
  number,** or an absurdly large `confidence`. A single label written as plain text counts as
  one label; it used to be split into letters.
- **Changed: `apply` warns before it uses a suggestion that `advise` rejected,** and shows the
  reason and any other notes. It still goes on. They are also in its report, as
  `advice_status` and `advice_notes`. `loop` names the iterations that used a rejected
  suggestion.
- **Changed: the Markdown advice report shows the notes of each suggestion,** including why
  it was rejected. The heading now only says `rejected`.
- **Fixed: the sample output in the README lines up on PyPI.** The tables were drawn with
  box characters, and on the PyPI page their columns did not line up. They are Markdown
  tables now. Documentation only; the terminal output is unchanged.

## 3.2.0 — 2027-01-01

A new command, `rlens hotspots`, ranks files by how often they change times how complex
they are, and `rlens advise --by hotspot` starts with those files. The fixes make
`advise`, `apply` and `loop` work on exactly the code that was measured.
**Scan, arch, diff and advice schemas are unchanged.**

### Upgrading from 3.1.0

- **No need to regenerate `before` reports or update a `.rlens-baseline.json`.** The
  metrics and the findings of `diff` are computed as before.
- **`rlens advise` can answer differently on unchanged code, and calls the model again,
  for some targets:** those with a declared layer, those whose name is defined more than
  once, those in files that share a module name or contain a form feed or a similar
  character, and every target with `--metric-rules`. Other targets get the same prompt,
  so their cached replies are still used.
- **`rlens loop` sends a shorter prompt for a target with a declared layer and more than
  10 open violations or smells,** so its cached reply is not used.
- **`rlens apply` and `rlens loop` refuse some cases they used to accept:** a target
  defined more than once, a patch that cannot be applied whole, and a reply where the end
  of the patch is unclear, for example when a line such as `+1/-1 lines changed` follows
  the closed diff block. The model gets its usual repair attempt for the last two.
- **`rlens verify --applied` exits 1 when an entry matches nothing** in the advice file,
  and when `--advice` is missing. It used to exit 0 without scoring that entry, so a
  script with a wrong name can start to fail.

### Added

- **New command: `rlens hotspots <path>`.** Ranks the files `scan` measures by how often
  they changed times how complex they are: commits in the last 365 days (`--days`) ×
  `total_complexity`. Renamed files keep their earlier changes; renames made inside a
  merge commit are not followed. The output says when counts can be too low or too high:
  shallow or partial clones, and commits too large for git's rename search. Complex files
  that did not change are listed apart as dormant. It is an order, not a verdict: no threshold, no
  warning, nothing that fails a build. Needs a git repository; calls no model and does not
  use the network. `--format json` has its own schema, version 1. The other commands and
  report schemas are unchanged.
- **New option: `rlens advise --by hotspot`.** Asks first about targets in the files with
  the highest `hotspots` score (last 365 days): the worst target of each file, then the
  second of each file, and so on. The candidates are the same as before, classes and
  functions over a threshold; only the order changes. The output lists each chosen
  target with its file's numbers, also with `--dry-run`. The prompt gets one more fact:
  how many commits changed the file. Needs git.
  The default, `--by severity`, picks the same targets and sends the same prompts as
  without the option.
- `advice-*.json` has a new field, `selection`: how the targets were ordered and, with
  `--by hotspot`, each file's change count and complexity. The schema version is unchanged.

### Fixed and changed

- **Fixed: `rlens advise` now sends the prompt that `--dry-run` shows.** Since 2.0.0 a
  real run left out two blocks that `--dry-run` printed: the architectural context (the
  target's layer, its import rules, open violations and smells) and, with
  `--metric-rules`, the metric computation rules. So `--metric-rules` and
  `--no-arch-context` had no effect on what the model got, and the `--dry-run` count of
  cached prompts could be wrong. What changes for you:
  - It affects targets whose layer is declared, and any run with `--metric-rules`. Other
    prompts are the same as before, and so are their cached replies.
  - For the affected targets the model can answer differently on unchanged code, and the
    first run calls it again instead of using the cached reply.
  - Suggestions for a target with a declared layer are now checked against the layer
    rules. One that breaks them stays in the report, marked `rejected`.
  - `--no-arch-context` gives the prompt that earlier versions really sent.
- **Fixed: `rlens loop --dry-run` shows the whole first request.** Since 3.0.0 it left
  out the architectural context that a real run sends for a target with a declared layer.
  What `loop` sends is unchanged, and so are its cached replies.
- **Fixed: the retry after an unreadable reply asks for the same fields as the first
  request.** In `rlens loop`, a target without a known layer was asked for layer fields
  the first request had not mentioned, and could be marked `rejected` by layer rules the
  model was never shown.
- **Fixed: a clear error when git is not installed.** `rlens diff`, `apply`, `chartests`,
  `loop` and `bench run` printed a Python traceback. They now say that `git` was not found
  and exit 1. Commands that do not use git are unchanged.
- **Fixed: `rlens advise` and `rlens loop` show the model the right file when two files
  share a module name**, such as `pkg.py` next to `pkg/__init__.py`. The advice request
  could contain the code of one file with the measurements of the other, or the target
  could be reported as not found. Projects without such a pair get the same prompts and
  cached replies as before. `verify` still tells them apart by module name only: if
  both files define the same name, it shows the metrics of one of the two.
- **Fixed: `rlens apply`, `chartests` and `loop` change and test the file that defines the
  target when two files share a module name.** They could send the other file to the model
  and accept a patch to it. If both files define the target, they stop before asking the
  model, name both files and exit 1.
- **Fixed: `rlens advise` sends the code that was measured when a file defines a name
  more than once.** It sent the first definition, for example a one-line `@overload` stub,
  with the metric values of another. Each definition now goes with its own values.
  `rlens loop` no longer sends an `@overload` stub instead of the function. The request
  also no longer lists a smell that belongs to another function of the same name.
  Prompts for other targets are the same as before, and so are their cached replies.
- **`rlens apply` and `rlens loop` stop when the target's name is defined more than once
  in its file**, also with `--dry-run`. `loop` changed the first definition and measured
  the last, so a correct prediction could count as a miss. They now name the file and the
  lines, ask the model nothing and exit 1; rename one of the definitions. `@overload`
  stubs do not count, and `chartests` still works on such a target.
- **Fixed: `rlens verify --advice` no longer scores predictions for a name that is defined
  more than once.** All of them were compared with one of the definitions. They now count
  as unverifiable, outside the accuracy ratio, and the report says why. The terminal now
  lists the reason for every kind of unverifiable prediction.
- **Fixed: `--dry-run` prints the prompt exactly as it is sent.** In `advise`, `explain`,
  `apply`, `chartests` and `loop`, text such as `:fire:` became an emoji, long lines were
  split at the terminal width, and tabs became spaces.
- **Fixed: wrong lines sent from files that contain a form feed** or another character that
  some tools treat as a line end, such as `U+2028`. The advice request of `advise` and
  `loop` could contain the wrong lines of code. `chartests` could remove the wrong lines
  from a generated test file.
- **Fixed: `rlens apply` and `rlens loop` could damage lines the patch did not touch.**
  Your working tree was never affected, only the branch they create. A form feed, `U+2028`
  and similar characters became line ends, and mixed line endings were made uniform. Now
  every line the patch does not remove stays exactly as it was, including trailing spaces
  and a missing line end at the end of the file. A file that starts with a byte order mark
  can be patched on its first line.
- **Fixed: `rlens apply` and `rlens loop` could apply half of a patch without saying so.**
  Changes were lost after such a character, after a line that belongs to no hunk, after
  three backticks inside the patched code, when a patch named the same file twice, and in a
  new file whose lines did not all start with `+`. Renames, file mode changes and sections
  without `---` and `+++` lines were ignored. The patch is now applied whole or rejected
  with the reason, and the model gets its usual repair attempt. One case is left: a line
  with no diff marker at the end of a hunk is read as a comment and skipped.
- **Fixed: Python's own warnings about the scanned code no longer reach your terminal.** A
  string such as `"\["` made `scan`, `arch`, `hotspots` and other commands print a
  `SyntaxWarning` with the source line. With `PYTHONWARNINGS=error` such a file was skipped
  as a syntax error; results no longer depend on that setting. With the default setting
  the reports are the same as before.
- **The architectural context lists at most 10 violations and 10 smells of a target,** then
  says how many more there are; the target's own smells come before those of its methods.
  The list had no limit, and `budget.max_tokens_per_call`
  does not count it: 60 violations made a prompt far larger than `--dry-run` announced.
- **Fixed: names are printed as they are.** In messages of `advise`, a function `key` in
  `app.py` appeared as `app` and a key emoji. In the tables and messages of `scan`,
  `arch`, `advise`, `verify` and `diff`, a file name with square brackets such as
  `[id].py` could lose them.
- **Fixed: `rlens verify --applied` no longer ignores a wrong entry.** A target that is not
  in the advice file, a suggestion number it does not have, or `--applied` without
  `--advice` is now an error that says what the file contains. No report is written. Code
  that was removed or renamed since is still counted as unverifiable, not as an error.
- **Errors about a wrong target name say how to write it.** `apply`, `chartests` and `loop`
  name the form `module:Name` and suggest the target when you used the dotted name from
  the function table of `scan`: "Did you mean `utils:classify_order`?"
- **Fixed: outside a git repository, `diff`, `chartests` and `loop` no longer talk about
  `apply`.** They say that the command needs a git repository and how to get one.

## 3.1.0 — 2026-12-27

Fewer false alarms from the `rlens diff` gate, found by running it on 180 commits
of three outside projects, and fewer false import cycles: `from . import module` no
longer closes one through the package. Class and function metrics are unchanged.
**Scan schema is now 5, arch schema 3 and diff schema 2.**

### Upgrading from 3.0.1

- **Regenerate `before` reports.** `verify` exits 1 on a report with scan schema 4,
  before scanning.
- **If you commit a `.rlens-baseline.json`, run `rlens baseline update` when you
  upgrade.** A cycle is identified by its modules, so an accepted cycle that is now
  smaller counts as a new finding and can fail an unrelated change. Without a baseline
  file nothing is needed: `diff` measures both sides with the same version.
- **The GitHub Action may upgrade by itself.** Without a `version` input it installs the
  newest release, even if the workflow still names an older Action tag.
- **Expect fewer violations and lower Ca and Ce on unchanged code.** `LV-CYCLE`, and with
  declared layers `LV-DIR` and `LV-SKIP`, can go down. Nothing to do.
- **Expect fewer red builds from `--fail-on new-violation`.** Envy candidates and findings
  that moved with their code no longer fail it.

### Import cycles and module coupling

- **`from package import submodule` no longer counts as a dependency on the package's
  `__init__.py`.** It depends on the submodule only, as `from package.submodule import x`
  and `import package.submodule` already did. The package counts when at least one
  imported name is not a scanned module, such as a function, a class or `*`.
- **Fewer and smaller `LV-CYCLE` violations.** On the 26-project corpus, load-time
  cycles went from 42 (247 modules) to 27 (138 modules). `--fail-on-violation` can now
  pass where it failed on such a cycle.
- **One `LV-DIR` or `LV-SKIP` instead of two** when such an import crosses declared
  layers: the submodule is reported, the package no longer is.
- **Ca, Ce and instability change.** Ca and Ce only go down: at least one of them
  changed in 1,132 of 5,237 corpus modules. The largest drops are in the Ca of
  packages.

### `rlens diff`

- **`feature_envy_candidate` no longer fails `--fail-on new-violation`.** It goes by
  names alone and can mistake a module for an object. It is still listed, marked as
  a candidate. JSON: new field `non_gating_findings`, a subset of `new_findings`.
- **A finding that moved with its code is not new.** When a function, method, class
  or file is renamed or moved, findings it already had are reported as moved, not as
  one new and one resolved finding. The match must be certain; otherwise the finding
  stays new. JSON: new field `relocated_findings`, and these findings are no longer in
  `new_findings` and `fixed_findings`. With a baseline file, run
  `rlens baseline update` in the change that renames the code.
- **The pull request comment is shorter.** Findings with the same cause share a line,
  such as `too_many_params` and `PARAMS`, with the measured value before and after.
  The heading counts findings and lines.

### Documentation

- New guide "Starting with a team" in `docs/commands.md`: comments first, then your
  team's limits, then the gate. The Action examples now start with `fail-on: none`.

## 3.0.1 — 2026-12-25

Fixes for the GitHub Action, and a clearer pull request comment. Metrics, report
schemas, the terminal output and the JSON output are unchanged.

### GitHub Action

- **Pull requests from forks no longer fail.** Their token is read-only, so the
  comment cannot be posted. That is now a warning: the result is in the job
  summary and the gate still applies. Before, every such pull request was red,
  even a clean one.
- **It updates only its own comment**, found by a hidden marker and its author.
  Before, it could overwrite the last comment of another workflow. Two uses with
  a different `path` keep one comment each, and the comment names the path when
  it is not the repository root. A comment posted by 3.0.0 has no
  marker and is left as it is, so a pull request open during the upgrade gets a
  second comment once.
- **Findings the base branch gained later are not blamed on the pull request.**
  The base is the commit the pull request is merged into, or the merge base when
  its head is checked out. A `base` input still wins. A clone that is too shallow
  now gets a message that says what to set.
- **When RefactorLens cannot finish, the comment and the job summary say why.**
  Before, the summary was empty and an old comment stayed. The job is red, as
  before.
- `setup-python` moved to v7, which runs on Node 24. The documented workflow uses
  `checkout@v7` and names its job `refactorlens` instead of `diff`. If a branch
  protection rule requires the `diff` check, update the rule when you rename the
  job. Self-hosted runners need version 2.327.1 or later.

### `rlens diff --format pr-comment`

- It says "No new findings" when the comparison was made and found none, and
  names how many files did not parse.
- A revision given as a commit SHA is shown once, in its short form. Branch and
  tag names stay as they are.

## 3.0.0 — 2026-12-23

The first stable product release.

The loop closes: `apply` writes a suggestion as a patch on an isolated git
branch behind your tests, `loop` feeds the measured result back to the model,
and `diff` compares two revisions with a ratchet for CI. DAM and CAM are no
longer measured. **Scan schema is now 4**; advice schema stays 2; the new
reports (`apply`, `loop`, `diff`, baseline, bench) start at version 1. The
LensBench harness ships, but its first run was closed as a pilot and no
benchmark results are published.

### Upgrading from 2.3.0

Only what needs an action from you or can change a CI result; the details are
in the sections below.

- **Regenerate `before` reports.** The scan schema is 4. `verify` exits 1 on a
  report with another schema, before scanning; 2.3.0 printed the deltas and
  exited 0. Check out the old code, run `rlens scan`, and compare with that
  report.
- **Delete two settings** from `rlens.yaml` if you have them:
  `metrics.cam_min_annotation_coverage` and `smells.data_class.min_dam`. DAM
  and CAM are no longer measured, and a config that still has them is rejected.
- **`provider.name: anthropic` is rejected.** It never had an adapter, but a
  config with it could still run `scan`. Use one of the names the message lists.
- **`--fail-on-violation` may now pass** on an import cycle that closes only
  through a deferred import (inside a function, under `TYPE_CHECKING`, ...).
  Such a cycle is reported apart and is no longer an `LV-CYCLE` violation.
- **Look at `rlens arch .` once after upgrading.** Imports are resolved
  differently, so layer violations, Ca, Ce and instability can differ on
  unchanged code, and so can the result of `--fail-on-violation`.
- **A missing API key or model stops the command with exit 1** even when every
  reply is already in the response cache. A CI job that relied on cached
  replies needs the model set, and the key if the provider uses one.
- **`advise` exits 1** when the run stopped early (rate limit, quota, server
  error) or when no target gave a readable reply. A run whose replies were all
  `unstructured` used to exit 0.
- **`verify --fail-on-regression` exits 1** when nothing could be measured now
  but the `before` report has modules; it used to pass.

### Added

- Provider `openai_compatible`: any server that speaks the OpenAI
  `/chat/completions` API (LM Studio, vLLM, llama.cpp, a gateway).
  `provider.base_url` is required. `provider.api_key_env` names the
  environment variable that holds the key; without it the request is sent
  with no `Authorization` header, for local servers. rlens.yaml never holds
  the key itself: a value that does not look like a variable name, or a
  `provider.api_key` field, is refused without being printed.
- `rlens apply`: asks the model for a patch implementing one suggestion,
  applies it in a separate git worktree, runs your `tests.command` there and
  measures the result like `verify`. The result is a branch you review and
  merge yourself; your working tree, branch and HEAD never change. A failed
  test run deletes the worktree and the branch (`broken`). The patch may
  touch only the target's file and `apply.allow_files`, and the commit holds
  only the files it touched. Every reply is kept in `reports/apply-*.json`.
- Characterization tests for projects without tests (`chartests` config
  section). `apply` asks the model for tests that record what the target does
  today, runs them on the unchanged code, drops every test that fails or does
  not pass a second run, reports the pass rate, and uses the survivors as the
  behaviour gate. No surviving test means no patch is requested (`no_gate`).
  `rlens chartests` produces the tests alone and writes them to
  `reports/chartests-*.py`. This runs model-written test code in an isolated
  worktree; `--dry-run` shows the request.
- `examples/untested_project`: a fixture with no tests, for the above.
- `rlens diff base..head`: compares two git revisions in temporary worktrees
  (your tree is untouched) — metric changes, violation and smell changes,
  suspicious improvements, detected refactorings, and new and resolved
  findings. `--format table|json|pr-comment`. No model call.
- Ratchet: `--fail-on new-violation` fails only on findings not accepted by
  `.rlens-baseline.json` (or by the base revision when there is none);
  `rlens baseline update` writes the file. `--fail-on regression` fails when a
  metric got worse.
- `rlens bench run` / `rlens bench report` (LensBench): runs a suite's
  targets × conditions × repeats as `rlens loop` runs on frozen copies of the
  projects, without a response cache, journalling each run so an interrupted
  benchmark resumes; the report gives per-model, per-metric and per-condition
  accuracy and the pre-registered verdicts. Suite `bench/lensbench-v1`.
  `--dry-run` states the call count. The first run (LensBench v1) was
  closed as a pilot before its third primary model finished, so no results
  are published; a new pre-registered run is planned.
- A models file for `rlens bench run --models` / `rlens bench report
  --models`: verdicts use only its pre-registered (`primary`) models; models
  added later appear in the tables only. Models under `removed` are not run;
  the report reads their journals (`--root`) and shows them apart as
  incomplete, never in a verdict.
- Optional providers `gemini` (`GEMINI_API_KEY`) and `nvidia` (NVIDIA NIM,
  `NVIDIA_API_KEY`). Groq and Ollama stay the core providers; `nvidia` shares
  Groq's OpenAI-compatible request code.
- Report field `cyclomatic_complexity_with_nested` on functions and methods: the
  cyclomatic complexity including every nested function. JSON only, no
  threshold; `cyclomatic_complexity` is unchanged. `verify` and `diff` add
  "complexity moved into nested functions, not reduced" to a row whose
  complexity drops while this value does not; the verdict stays the same. A
  complexity finding resolved that way keeps its place in `diff`'s resolved
  list and carries the same note (`moved_findings` in the JSON report).
- Report fields `function_count`, `class_count` and `total_complexity` on modules.
  `total_complexity` is one plus every decision point in the file, module-level
  code included; it is not the sum of the functions' complexities. JSON only,
  no threshold, and `verify` and `diff` do not compare them.
- `rlens loop` takes the `advise` A/B conditions (architectural context,
  metric rules) and records each applied suggestion's status.
- A GitHub Action in `action/` that runs `rlens diff` on pull requests,
  comments with the result and applies the `fail-on` gate.
- Refactoring kind detection in `apply` and `loop` reports: `extract_method`,
  `move_method`, `extract_class`, `inline`, `rename` or `unknown`, each with a
  confidence, from an `ast` comparison of the touched files. An Extract Class
  or Move Method that leaves a delegating wrapper behind lists those wrappers.
- `rlens loop`: `advise` → `apply` → measure, repeated with a feedback block
  that tells the model which of its predictions held, whether the tests passed
  and whether public members were deleted. Each iteration starts from HEAD.
  Stops when every prediction held and the tests passed, at `loop.max_iter`
  (3), or when the budget runs out. Per-iteration accuracy, gate result,
  suspicious rate, Brier score and calls go to `reports/loop-*.json`.
  The feedback carries directions only, never threshold numbers, and without
  feedback the advice request is unchanged.
- `provider.max_output_tokens`: the per-reply output limit sent to the
  provider (by default the provider's own). `apply.max_output_tokens`
  (16384) is used for patch requests.

### Changed

- The README is rewritten for first-time users. Metric definitions, detailed
  command usage and the research background moved to `docs/metrics.md`,
  `docs/commands.md` and `docs/research.md`.
- `explain` no longer sends the project's directory path to the model; the
  explain report still records it in `root`. Cached replies to the old prompt
  are not reused.
- `explain --help` says the command is experimental without `--no-llm`.
- `scan` ends with a short next step on an interactive terminal: `explain
  --no-llm` and `advise` when there are findings, `verify` once a report is
  written. Piped output and `--format json` never show it.
- `scan` and `arch` say when no `rlens.yaml` was found and the built-in
  defaults are used (information, not an error; on stderr with `--format
  json`).
- A scan that finds no files says why: the directory has no `.py` files, or
  `scan.include` / `scan.exclude` select none of them. In that case it names
  the patterns and the config file they came from, and explains that the
  patterns are relative to the scanned directory, so a root config matches
  nothing in a subdirectory.
- `advise` keeps what finished when a target fails. An empty, unreadable,
  cut-off or timed-out reply skips only that target; a rate limit, quota or
  server error stops the run. Either way the report is written, says it is
  partial, and lists each target without suggestions and why
  (`failed` in the JSON report). Exit code 1 when the run stopped early or no
  target gave a readable reply, including when every reply was
  `unstructured` (that used to exit 0).
- Provider errors say what happened and what to do: empty replies (also `""`
  and whitespace, not only `null`), non-JSON answers (usually a wrong
  `provider.base_url`), quota and rate limits, unavailable servers, timeouts
  and rejected keys. A key echoed back by a server is replaced with `***`.
- User info and query parameters in `provider.base_url`
  (`http://user:pass@host/v1?key=...`) are hidden in every message and
  report, also when the server echoes them. An address that cannot be parsed
  is an error message instead of a traceback, and a YAML error in
  `rlens.yaml` gives the line and reason without quoting the line.
- A query in `provider.base_url` stays at the end of the request address:
  `http://host/v1?a=b` now calls `/v1/chat/completions?a=b`. Before, the API
  path was added after the query and the request went to the wrong address.
- HTTP 401 and 403 are explained by what was sent: without a key,
  `openai_compatible` points to `provider.api_key_env`; user info in
  `provider.base_url` is named as the thing to check; `ollama` sends no key and
  says so.
- `advise`, `explain`, `arch` and `verify` say why nothing was measured (no
  Python files, no pattern matched, or no file could be parsed), like `scan`.
  `advise` used to say "Nothing over threshold". Exit codes are unchanged.
- `verify --fail-on-regression` and `diff --fail-on regression` or
  `new-violation` exit 1 when nothing could be measured now but the other side
  has modules; they used to pass. `new-violation` also fails when both sides
  are empty but the baseline file accepts findings. `diff` says why nothing was
  measured. `rlens baseline update` exits 1 in that case and leaves the
  baseline file alone; it used to replace the accepted findings with an empty
  list.
- When a reply cannot be parsed as JSON, `advise` and `explain` say to run
  again or try another model.
- One warning at the end of a run (on stderr) when replies could not be
  written to the response cache, with the reason; on Windows it names the
  260-character path limit. The run and its exit code are not affected.
- Replies that could not be read are no longer cached: an `unstructured`
  advice reply and its repair, an unreadable `explain` reply, and
  characterization tests in the wrong format. The next run asks the model
  again. Empty, cut-off and failed replies were never cached.
- A missing model or API key stops `advise`, `explain`, `apply`, `chartests`
  and `loop` before the first request, not after "asking about ...". The
  messages show the `rlens.yaml` lines to add, say the key goes in the
  environment or a `.env` file in the project (never in `rlens.yaml`), and
  mention `ollama` for running without a key. They no longer point at
  `.env.example`, which exists only in this repository. This check runs
  before the response cache is read, so a missing key stops the command even
  when every reply is already cached.
- `verify` now stops with exit code 1 when the baseline report has a
  different scan schema, before scanning, and says how to regenerate it
  (`git stash`, `rlens scan`, `git stash pop`). It used to print the deltas "for information only" and exit 0.
- `god_class` is worded as "large and possibly unfocused, take a closer
  look" rather than as a verdict: `scan` prints that note when the label
  appears, and `explain --no-llm` adds it to the label's sentence. The gate
  itself (NOM ≥ 20, WMC ≥ 50, LCOM4 ≥ 3) is unchanged. Checked against later
  bug-fix history on 11 corpus projects, neither LCOM4 nor `god_class` showed
  a relation that held beyond file size; the result is undecided, see
  [docs/metrics.md](https://github.com/okngms/RefactorLens/blob/main/docs/metrics.md#no-validated-link-to-later-bugs).
- `data_class` no longer looks at attribute naming (it required DAM ≥ 0.5).
  An accessor must now return an attribute the class itself defines, and a
  `@staticmethod` returning `root.x` is not an accessor. On the 26-project
  corpus the label goes from 12 to 22 classes; all 12 keep it. The report's
  `public_interface.accessors` follows the same rule.
- The `advise` prompt describes LOC as lines of code without blank lines,
  comments and docstrings; it still said "physical lines", the rule before
  schema 3. The allowed metrics and the example reply now follow the target:
  NOM, WMC, LCOM4 and DCC for a class, CC, LOC, PARAMS and NESTING for a
  function. A prediction for a metric the target does not have could never be
  checked; it is now dropped with a warning in the report. Cached replies to
  the old prompt are not reused.
- LOC no longer counts documentation embedded in a signature as
  `Annotated[T, Doc("...")]` (PEP 727), for the same reason it skips
  docstrings. On the 26-project corpus only FastAPI changes: its functions go
  from 11,315 to 5,464 lines in total; no `long_method` finding changes.
- The smell target of a module-level function is `module:function`, the name
  used everywhere else; it was `module.function`.
- `LV-CYCLE` covers only cycles made of imports at module top level. A cycle
  that closes through an import inside a function, under `TYPE_CHECKING`, in a
  `__main__` block or behind another condition is reported apart in
  `deferred_cycles` (scan and arch reports), with the file, line and kind of
  every import that closes it; it is not a violation and does not affect
  `--fail-on-violation`, the ratchet or prompts. `in_cycle` follows the same
  rule. Ca, Ce and layer rules still count every import. On the 26-project
  corpus: 42 cycles of 247 modules, and 39 deferred ones. A CI that failed on a
  deferred cycle may now pass. **Arch schema is now 2.**
- `verify` and `diff` report a `LV-CYCLE` that became a deferred cycle as
  "deferred, not resolved" instead of gone or resolved.
- Imports resolve by Python 3's rules, and a package gives the same edges
  whether it is scanned from its own directory or its parent. Ca, Ce and
  instability change in 1,912 of the 5,237 corpus modules. A package exposed
  under a bare name at run time (awscli's `botocore`) loses its edges.

### Removed

- DAM and CAM: the report fields `dam`, `dam_strict`, `cam` and
  `cam_skipped_reason`, their table columns, and their place in the `advise`
  and `explain` prompts and in the metrics a model may predict. An old advice
  file that predicts them can still be scored: those predictions count as
  unverifiable, not as misses.
- The settings `metrics.cam_min_annotation_coverage` and
  `smells.data_class.min_dam`. A config that still has them is rejected with
  a message that says why; delete them.

### Fixed

- `provider.name: anthropic` passed the config check although there is no such
  adapter; it is now refused with the list of valid names. `env.example` no
  longer asks for `ANTHROPIC_API_KEY`.
- Paths and other text containing square brackets were printed wrong: a
  project in `pr[a]oj` showed as `proj`, because rich read `[a]` as markup.
  Error messages, report paths, skipped-file reasons, notes and model-written
  fields of `advise` are now escaped.
- On Windows, output piped to another command or redirected to a file crashed
  with `UnicodeEncodeError` when a table contained `→` (for example
  `rlens arch . | more`). Redirected output is now UTF-8; an encoding set with
  `PYTHONIOENCODING` is respected, and characters it lacks become `?`. A reader that
  stops early (`rlens arch . | head`) no longer causes a traceback.
- A bare `import typing` inside a package was bound to that package's own
  `typing.py`, and a relative import in an `__init__.py` was resolved one level
  too high, so edges were lost or pointed at the wrong module. `from . import x`
  in the scanned package's root was ignored, and imports of the root package
  itself had no edge.
- A reply with no text content (`content: null`, returned by an NVIDIA model
  on long prompts) crashed `advise` with a `TypeError`; it is now a provider
  error that describes the reply.
- A reply cut off at the model's output limit passed silently. Groq returned
  `finish_reason: length` and the text was treated as complete: in `advise` a
  cut-off JSON reply counted as the model ignoring the contract
  (`unstructured`). It is now detected; `advise` skips that target and marks
  the report partial.

## 2.3.0 — 2026-09-30

`advise` no longer skips most of the large targets it selects, `explain` gains
a deterministic `--no-llm` reading, and `scan`, `arch` and `verify` can print
their report on stdout for pipes and CI. Scan schema stays 3: 2.2.0 reports
remain comparable with `verify`. One behaviour change: an unknown threshold
name in `rlens.yaml` is now a config error instead of being silently ignored.

### Added

- `rlens explain --no-llm`: a deterministic reading of the report with fixed
  sentence templates — threshold findings with the metric's definition, smells
  with their evidence, and uncomputed metrics with their reasons. Calls no
  model and needs no key; writes `explain-template-*.json` and `.md`. The text
  never reaches a prompt.
- `--format` on `scan`, `arch` (`json`) and `verify` (`json`, `markdown`):
  print the report itself on stdout instead of the tables, for pipes and CI.
  The content is the report file's; status lines go to stderr.
- Scan reports: `modules[].layer_source` and `modules[].layer_confidence`,
  as classes already had. Adding fields does not change the schema version.
- Config sections `tests` (`command`, `timeout`) and `apply` (`allow_files`,
  `keep_failed`), groundwork for the upcoming `apply` command (v2.4). Nothing
  reads them yet.

### Changed

- An unknown threshold name (`thresholds.max_nestings`, or one under
  `thresholds.by_layer`) is now a config error; it was silently ignored and
  the default threshold used — the very typo the README warns about.
- Config errors say what is valid and suggest the nearest name (for example
  "Did you mean `exclude`?"). A section written as a list or a string
  (`scan: ['.']`) is a config error instead of a crash; an integer setting
  shows what it got.
- A path prefix declared under two layers in `arch.layers` is now a config
  error. Which layer won depended on declaration order, and nothing said so.
- `arch`'s violation table names its last column (`Certainty`: `firm` or
  `tentative`); the column had no header and firm violations left it blank.
- `arch` without declared layers now says what it still checks (import
  cycles) and where to declare layers, instead of promising inference.
- `data_class` detection builds a class's public interface only when the
  numeric conditions already hold; results are identical, scans are slightly
  faster on large projects.
- The `explain` warning about graded words no longer says the thresholds were
  calibrated for another language; since 2.1.0 every default is checked
  against the distribution of a 26-project Python corpus.

### Fixed

- `advise` skipped many targets without asking about them. The context was
  built against `advise.max_context_tokens` (12000) while any prompt over
  `budget.max_tokens_per_call` (4000) was skipped, so every context between
  the two was dropped and truncation never ran there. The context is now
  built against the smaller of the two. On the 26-project corpus, skipped
  prompts went from 31 of 74 to 10; the rest are classes whose signatures
  alone exceed the ceiling, and one long function. Both settings are
  unchanged.
- The context budget measured the code without the header and separators of
  the dependency-signature block, so a context could come out a few tokens
  over the ceiling and be skipped.
- `advise` told the model that a **function** target's layer was `unknown`
  with confidence 0.00 even when the layer was declared; class targets were
  right. Function targets now carry the module's layer source and confidence.

### Documentation

- README: how to declare layers and the default scheme; the `arch` command,
  its violation codes and their relation to Arcan; the smell labels and what
  `--no-arch` turns off; `verify`'s suspicious-versus-moved check and
  confidence calibration; per-layer thresholds; `--format`.
- README pointed to `.env.example`; the file has always been `env.example`.
- README: "RefactorLens on itself" — its own layer declaration and a full
  `advise` → `verify` loop on three of its functions.

## 2.2.0 — 2026-09-23

Three descriptive report fields from the Python-specific metric set. Each was
pre-registered with its refutation conditions before it was measured on the
26-project corpus, and checked against a signal the measure itself does not
use. Only fields are added: scan schema stays 3, and 2.1.0 reports remain
comparable with `verify`. None of the new fields has a threshold or a smell,
and none reaches the `advise` prompt.

### Added

- Report fields `functions[].dynamic_sites` and
  `classes[].dynamic_attribute_hooks`: where static analysis cannot see the
  target (non-constant `getattr`/`setattr`, `eval`/`exec`, dynamic imports,
  forwarded `**kwargs`, attribute hooks). Descriptive, no threshold (K13).
- Report field `functions[].duck_coupling`: distinct `(parameter,
  attribute)` pairs a function touches on its arguments; `null` without
  parameters. Descriptive, no threshold (K14).

### Documentation

- `god_class`: a blind sample of 32 large classes, labelled by an LLM
  (Claude Sonnet 5) rather than a person, found that only about one in ten
  flagged classes clearly holds several unrelated responsibilities. The gate
  is unchanged — no alternative did measurably better — and the README now
  says to read the smell as "large, look closer" (K17).
- Measured and documented without changing the tool: classes and functions
  defined under `if`/`try` stay out of the report (0.4% of functions; K15);
  a module-level cohesion measure was tested and rejected (K16).

## 2.1.0 — 2026-09-22

The metrics were checked against a 26-project calibration corpus: CC
cross-checked against radon, LCOM4 against the `cohesion` tool, DCC counted by
hand; every metric's coverage and distribution measured; default thresholds
derived from that distribution; and every definition change recorded with its
measured effect in
[v2-tanim-kararlari.md](https://github.com/okngms/RefactorLens/blob/main/docs/v2-tanim-kararlari.md).

### Breaking: scan schema 3

Reports from 2.0.0 (schema 2) and 2.1.0 (schema 3) cannot be compared.

- `loc` counts lines that contain code; blank lines, comment-only lines and
  docstrings no longer count (K1). Deleting documentation can no longer
  "improve" LOC.
- `lcom4` is `null` for a class with no methods, previously `0` (K2).
- `dcc` no longer counts a class's own nested classes (K3); Django's
  `class Meta(Base.Meta)` was adding a false dependency to hundreds of classes.

### Changed defaults

- `thresholds.lcom4` is `{warn: 5, critical: 10}`, previously `{warn: 2,
  critical: 4}`. At 2 it flagged a third of all classes; the new values sit at
  about the 95th and 99th percentile, like the other thresholds (K8). The
  `god_class` smell keeps its own `lcom4: 3` rule. To keep the old behaviour, set
  the old values in `rlens.yaml`.

### Added

- `rlens explain` (experimental): reads the measurements back as observations,
  with no advice. Its output is not scored and is not part of any finding; in
  two runs the model still graded values it was told not to grade.
- Report fields: `functions[].annotation_coverage`,
  `functions[].returns_annotated`, `classes[].annotation_coverage` (share of
  parameters with a type annotation; descriptive, no threshold, K11),
  `functions[].entry_point` (K6), `classes[].stub_methods` (K10). Adding fields
  does not change the schema version.
- Explain reports record the `rlens_version` that produced them.

### Smells

- `too_many_params` is not reported for framework entry points: click/typer
  commands, HTTP route handlers, Django/SQLAlchemy signal handlers, pytest
  fixtures (K6). The parameter count is still measured and shown.
- `god_class` is not reported for interfaces — classes whose method names are
  at least half stub bodies (`pass`, `...`, `return None`,
  `raise NotImplementedError`) (K10). Metrics and evidence fields are unchanged.

### Fixed

These change metric values on some classes without a schema change, because
they correct the implementation rather than the definition. A 2.0.0 report and
a 2.1.0 report of the same code can differ on classes using these idioms.

- Import resolution when the scan root is a nested package (`pandas/core`):
  the import graph was silently empty, so Ca, Ce, instability and cycles were
  blank.
- Cyclomatic complexity no longer counts decorator, default-value and
  annotation expressions; `except*` is a nesting level.
- `@overload` stubs are no longer counted as methods (pandas' `DataFrame` NOM
  dropped by 43), and the public interface no longer lists property
  getter/setter pairs and overload stubs twice.
- The first parameter of a `@staticmethod` is no longer taken for `self`.
- A nested class's `self` is no longer attributed to the outer class.
- DCC resolves string annotations and `import ... as` aliases from project
  modules; `Literal[...]` and `Annotated` metadata are not references.

### Documentation

- README limitations now rest on corpus measurements: DCC precision and recall
  (97.4% / 96.1%, measured by hand), DAM and CAM coverage, the `god_class`
  gate's known false negatives and positives, and code the tool does not see.

## 2.0.0 — 2026-09-10

`arch` (layers and violations), smells, architectural context for `advise`,
calibration (Brier, ECE) in `verify`, the Goodhart check, and the second
experiment ([FINDINGS-2.md](https://github.com/okngms/RefactorLens/blob/main/FINDINGS-2.md)).
Scan schema 2, advice schema 2.

## 1.0.0

The first experiment ([FINDINGS.md](https://github.com/okngms/RefactorLens/blob/main/FINDINGS.md)).

## 0.2.0

`advise` and `verify`.

## 0.1.0

`scan`: the metric engine.
