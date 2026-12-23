# Research behind RefactorLens

You do not need this page to use the tool. It covers the question the project
started from, what its experiments found, and how the metrics were checked. For
usage, see the [README](../README.md); for the metric definitions, see
[metrics.md](metrics.md).

## The question

**How accurately do language models predict the structural effect of their own
refactoring suggestions?**

Many tools show code to a model and print what it says. RefactorLens asks the
model to commit to a claim that can be checked, such as "this change lowers LCOM4
and leaves DCC unchanged", and then measures whether it was right. Two ideas make
that possible:

- **Metric-grounded prompting.** The numbers are computed before the model is
  asked. "This class has four disjoint groups of methods and touches eight other
  classes" can be checked; "this feels messy" cannot.
- **The verify loop.** Every suggestion carries a structured prediction. After the
  change, the metrics are measured again and two questions are answered: did the
  numbers move the right way, and was the prediction correct?

One rule sits above both: **no metric change counts unless the behaviour tests
pass.**

## Experiment 1

Three models, one deliberately badly designed fixture with 91 behaviour tests,
27 advice runs, 6 suggestions applied by hand. Full report:
[FINDINGS.md](../FINDINGS.md).

- 6 of 13 verifiable predictions were correct.
- Where a change removes something and nothing replaces it, the models were right
  every time (CC, WMC, PARAMS: 6 of 6). Where the value depends on what the change
  leaves behind — a delegating wrapper, a new dependency — they were wrong every
  time (NOM, LCOM4, DCC, LOC: 0 of 7).
- In one case a model predicted all four of its metrics correctly with a change
  that emptied the class. 42 of the 91 behaviour tests failed. Only the tests
  caught it.

Thirteen predictions are a small sample; the grouping was a hypothesis, and the
second experiment refuted part of it.

## Experiment 2

Two models, a layered fixture, 99 advice runs, 12 suggestions applied by hand.
Full report: [FINDINGS-2.md](../FINDINGS-2.md).

- 16 of 31 verifiable predictions were correct.
- **What decides predictability is not the metric but the residue.** DCC and LCOM4,
  which were 0 of 2 each in the first experiment, reached 56% and 45% here. A
  delegating wrapper left behind keeps NOM and LCOM4 where they were, and the
  models almost never predicted that.
- **Architectural context changes the advice.** Without it, 1 of 24 suggestions on
  a class with a layer violation mentions the problem; with it, 13 of 25 do.
- **Explaining how the metrics are computed did not help.** Accuracy moved from 50%
  to 53% while stated confidence rose from 0.76 to 0.83.
- **High confidence was misleading.** Between 0.6 and 0.8 the models were almost
  perfectly calibrated. Above 0.8, where most predictions sit, stated confidence was
  0.89 and actual accuracy 0.44.
- **Violations moved instead of closing.** Four suggestions claimed to restore a
  layer boundary. All four closed the violation on the target and opened the same
  one on the new class.

Both experiments were small, used fixtures written for this project, and had their
suggestions applied by the people who built the tool. The reports state these limits.
The raw data and scripts are in [experiments/](../experiments/README.md).

## LensBench

LensBench is the harness for repeating this at a larger scale. It runs every
target × condition × repeat of a suite as an `rlens loop` and measures prediction
accuracy, calibration, constraint compliance, metric gaming and accuracy per
refactoring kind — not refactoring success. Projects are copied into throwaway git
repositories and frozen by a content hash. Results carry suite, project and prompt
hashes, and the report refuses to mix results that differ in any of them.

The hypotheses and their decision rules were written before any run
([lensbench-v1-onkayit.md](lensbench-v1-onkayit.md), in Turkish).

**There are no published results.** The first run was closed as a pilot before its
third primary model finished. A new run would start with a new pre-registration.
The commands are described under [`bench run`](commands.md#bench-run).

## The calibration corpus

The metric rules, default thresholds and smells were checked against 26 open-source
Python projects of different kinds: libraries, CLI tools, web applications and
machine-learning code. The inventory is in
[corpus.md](../experiments/hardening/corpus.md). Most of these measurement notes are
in Turkish; the tables are readable without it.

| Question | Report |
|---|---|
| Do the numbers match a hand count and other tools? | [metric-accuracy.md](../experiments/hardening/metric-accuracy.md) |
| Where should the default thresholds sit? | [thresholds.md](../experiments/hardening/thresholds.md) |
| Which metrics carry information on real code? | [coverage.md](../experiments/hardening/coverage.md) |
| Does `god_class` need a better gate? | [density-gate.md](../experiments/hardening/density-gate.md), [stateless-gate.md](../experiments/hardening/stateless-gate.md) |
| Do LCOM4 and `god_class` point at later bug fixes? | [defect-history.md](../experiments/hardening/defect-history.md) |
| Do Python-specific measures hold up? | [dynamic-opacity.md](../experiments/hardening/dynamic-opacity.md), [duck-coupling.md](../experiments/hardening/duck-coupling.md), [annotation-coverage.md](../experiments/hardening/annotation-coverage.md) |
| Does the tool survive unusual projects? | [robustness.md](../experiments/hardening/robustness.md) |

The answers that matter to a user are under
[Known limitations](metrics.md#known-limitations). The most important one: whether
LCOM4 and `god_class` point at files that later need bug fixes **could not be
validated**.

Every decision that changed the meaning of a metric is recorded with its reason,
cost and measured effect in
[v2-tanim-kararlari.md](v2-tanim-kararlari.md) (in Turkish).

## RefactorLens on itself

The repository declares its own layers in [rlens.yaml](../rlens.yaml). With the
default scheme, `rlens arch .` reports 12 violations. Ten are services or the CLI
calling the provider and cache modules directly: a classic layered design, not the
ports-and-adapters one the default scheme assumes. The other two are genuine: the
analysis layer calls the `import-linter` reader.

The full loop was also run once on this code, on an earlier version. `advise`
picked three functions (CC 33, 23 and 21). The model suggested extracting helpers in
each case, all nine verifiable predictions held, and the behaviour tests passed. But
the complexity moved rather than shrank: together with their new helpers the
functions went from CC 33 to 36, 23 to 26 and 21 to 26, and one new helper carried
CC 27, above the critical threshold. The target improved; the problem went next
door. One model, one run, three targets: an example, not a finding. Details:
[self-architecture.md](self-architecture.md) (in Turkish).

## The fixture

[examples/messy_project](../examples/messy_project) is a deliberately badly designed
sample project. Every metric is checked against hand-computed values on it; the
intentional smells are listed in
[SMELLS.md](../examples/messy_project/SMELLS.md) (in Turkish). Its 91 behaviour tests
decide whether a refactoring broke the code.
