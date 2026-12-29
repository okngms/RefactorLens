# Metrics and smells

What RefactorLens measures, how each number is computed, and where it is known
to be wrong. The short version is in the
[README](../README.md#reading-the-output); how these definitions were tested is
in [research.md](research.md).

The metrics are inspired by the QMOOD family and classic complexity measures.
**Only a subset of QMOOD is implemented; this is not a complete QMOOD tool.**

Python is dynamically typed, so several object-oriented metrics can only be
computed by adaptation. Those adaptations are documented on this page.

## Shared rule: which methods count

All four class metrics operate on the same method set: methods defined directly
in the class body, excluding dunder methods. `@property`, `@staticmethod` and
`@classmethod` are included. Nested functions and nested classes are not.

`__init__` is excluded, and this matters most for LCOM4: a constructor touches
every attribute by definition, so counting it would merge every class into a
single component and make the metric useless. Classic LCOM4 excludes
constructors for the same reason.

## Class-level metrics

| Metric | What it counts | Adaptation |
|---|---|---|
| **NOM** | Methods in the class | Dunders excluded |
| **WMC** | Sum of cyclomatic complexity over those methods | Same method set as NOM, for consistency |
| **LCOM4** | Connected components in the method–attribute graph | See [Known limitations](#known-limitations) |
| **DCC** | Distinct project-internal classes referenced | Name-based resolution; see below |
| `annotation_coverage` | Share of the class's method parameters that carry a type annotation | Descriptive only: no threshold, no smell; `null` when there are no parameters |

**Attribute set (used by LCOM4 and `data_class`)** is the union of: class-level
assignments and annotations, `self.x = ...` in *any* method (not just
`__init__`), and names listed in `__slots__`. Names that are only ever read are
not attributes.

**DCC resolution is best-effort.** Python has no static type information, so a
name appearing in a class body is counted as a reference if it matches a class
defined anywhere in the project. String annotations (`"Order"`) and import
aliases from project modules (`from models import Order as O`) are resolved;
`Literal[...]` values are not references.

A class's own nested classes are part of the class, not dependencies, and are
not counted. Before scan schema 3 they were: Django's
`class Meta(BaseForm.Meta)` alone added a false dependency to hundreds of netbox
classes.

Measured by hand on 36 classes (152 references) from 12 open-source projects,
under schema 3: **97.4% precision and 96.1% recall**, with 31 of 36 classes
exactly right. The errors cluster in high-coupling classes, but none moved a
class across the `dcc` threshold. What goes wrong:

- **Name collisions count.** A third-party class, local variable or module
  with the same name as a project class is counted — `typing.Tuple` when the
  project defines `Tuple`, werkzeug's `Response` when the project defines its
  own.
- **Type aliases are not followed.** `Scheme = Union[APIKey, OAuth2]` used in
  an annotation contributes nothing.
- **Two project classes with the same name count once.**

Method, per-reference verdicts and the full breakdown:
[metric-accuracy.md](../experiments/hardening/metric-accuracy.md).

## Function-level metrics

### Complexity and nesting

Cyclomatic complexity counts `if`/`elif`, loops, `except` handlers, ternaries,
each additional `and`/`or` operand, comprehension clauses, and `match` cases.
`else`, `with`, and `try` itself add nothing — they do not branch execution.

Nesting depth treats `elif` chains as flat: a ten-branch `elif` is not ten
levels deep.

Nested function definitions are never entered. A function containing a closure
does not inherit the closure's complexity.

### Lines of code

LOC counts lines that contain code, from the `def` line to the last line. Blank
lines, comment-only lines and docstrings are not counted, and neither is
documentation embedded in the signature as `Annotated[T, Doc("...")]` (PEP 727,
used by FastAPI); decorators are excluded. A tool that reports "improved"
should not reward deleting a function's documentation, and physical line counts
do exactly that. Before scan schema 3 (rlens 2.1.0) LOC counted physical lines;
on the calibration corpus the median function is 15% shorter under the new
rule, and a quarter of `long_method` findings disappear because docstrings,
comments and blank lines were what carried them past 40 lines.

### Parameters and framework entry points

`too_many_params` is not reported for framework entry points: click/typer
commands, HTTP route handlers (`@app.get("/...")`, `@bp.route("/...")`), Django
and SQLAlchemy signal handlers, and pytest fixtures. Their parameters are the
command-line options or HTTP parameters the framework exposes, or a signature the
framework dictates; "reduce the parameter count" would mean changing that
interface. The parameter count itself is still measured and still coloured in the
terminal, where the row is marked (`cli.scan [cli]`); `advise` simply does not
treat it as a reason to pick the function. Recognition is deliberately narrow — a
Celery task's parameters are the author's own design and still count. On the
calibration corpus this affects 17 of 2,238 functions with five or more
parameters, but a single command can carry 29 of them.

### Descriptive measures

These values are in the JSON report of `scan` only. None of them has a threshold or a
smell.

**`annotation_coverage`.** Every function reports `annotation_coverage` (the
share of its parameters, counted exactly as for the parameter count, that carry
a type annotation; `null` when it has none) and `returns_annotated`. These are
descriptive: there is no threshold and no smell, because "fewer annotations is
worse" is not a claim the tool can support. Types kept in separate `.pyi` stub
files are not read, so a package typed that way (attrs) looks unannotated.
Measurement:
[annotation-coverage.md](../experiments/hardening/annotation-coverage.md).

**`cyclomatic_complexity_with_nested`** is the cyclomatic complexity of a
function together with every function nested inside it. `cyclomatic_complexity`
does not look inside nested functions, so a function that keeps its logic in
closures looks simple: one in yt-dlp scores 3 on its own and 126 with its
closures. The value is only in the JSON report; it has no threshold, because in
a sample of 12 such functions read by hand, half were not actually hard to
follow. `verify` and `diff` use it for one thing: when a function's complexity
drops but this value does not, the row says "complexity moved into nested
functions, not reduced".

**Module size.** Every module in the JSON report carries its size:
`function_count`, `class_count` and `total_complexity`. The first two count
what the report lists for that module, so methods are not in `function_count`.
`total_complexity` is one plus every decision point in the file, including
module-level code, special methods and nested functions. It is **not** the sum
of the functions' complexities: that sum grows by one whenever a helper is
extracted, this value does not. There is no threshold and no terminal column,
because large modules almost always already carry a function or class warning
(73 of 74 on the calibration corpus). `verify` and `diff` do not compare these
values: moving code to another file would look like an improvement here and a
regression there. [`hotspots`](commands.md#hotspots) multiplies `total_complexity` by the
number of recent changes to order files, also without a threshold.

**`dynamic_sites`** counts the places in a function where static analysis cannot
see the target: `getattr`/`setattr`/`delattr`/`hasattr` with a non-constant
name, `eval`/`exec`, dynamic imports, and forwarding the function's own
`**kwargs` to another call. Classes report `dynamic_attribute_hooks` when they
define `__getattr__`, `__getattribute__` or `__setattr__`. Again descriptive:
forwarding `**kwargs` is usually the right design, so there is no threshold.
Hand-checked on 30 sites, 27 were genuinely opaque; the three that were not
looped over a literal list written in the same function. Measurement:
[dynamic-opacity.md](../experiments/hardening/dynamic-opacity.md).

**`duck_coupling`** counts the distinct `(parameter, attribute)` pairs a function
touches on its arguments — `order.total`, `customer.notify()` — so it measures
how wide an interface the function expects from its collaborators without
resolving any types. It works for module-level functions, which DCC never
sees. Parameters that are reassigned inside the function are left out. Where
parameters are annotated with a project class, 90% of the attributes a function
touches are members of that class (median of 16 projects). Descriptive, no
threshold. Measurement:
[duck-coupling.md](../experiments/hardening/duck-coupling.md).

## Thresholds

A value at or above `warn` is coloured yellow in the terminal, and at or above
`critical` red. In a prompt sent by `advise` the same levels appear as `[WARN]`
and `[CRITICAL]`; the threshold number itself is never sent.

| Setting | Metric | warn | critical |
|---|---|---:|---:|
| `cyclomatic_complexity` | CC | 10 | 20 |
| `max_params` | PARAMS | 5 | |
| `max_nesting` | NESTING | 4 | |
| `lcom4` | LCOM4 | 5 | 10 |
| `dcc` | DCC | 7 | |
| `wmc` | WMC | 50 | |
| `nom` | NOM | 20 | |

The defaults are checked against a 26-project calibration corpus: in a typical
project each warning level flags at most about 7% of functions or classes, and
each critical level about 1%. A threshold is a cut-off in a measured
distribution, not a verdict on the code. Measurement:
[thresholds.md](../experiments/hardening/thresholds.md).

## Smells

A smell label names a pattern, usually one that needs more than one number.
Each label carries its evidence in the JSON report. `feature_envy_candidate` goes by
names alone, so `diff --fail-on new-violation` shows it but does not fail on it. The limits below are the
defaults; the `smells` and `thresholds` sections of `rlens.yaml` change them.

| Label | When |
|---|---|
| `god_class` | NOM ≥ 20, WMC ≥ 50 and LCOM4 ≥ 3 together; not for interfaces (at least half the methods are stubs). Read it as "large and possibly unfocused, take a closer look", not as "should be split" |
| `data_class` | NOM ≤ 5, WMC ≤ NOM + 2, and at least 70% of public methods are accessors: a single `return` of an attribute the class itself defines |
| `feature_envy_candidate` | a method touches one other object at least twice as often as its own class (and at least 3 times) |
| `long_method` | CC at or over its warning threshold and at least 40 lines of code |
| `too_many_params` | PARAMS at or over its warning threshold, except framework entry points (click/typer commands, route handlers, fixtures) |
| `layer_misfit` | the module breaks a layer rule and the class's DCC is over the limit for its layer |

`LV-*` layer violations are described under [`arch`](commands.md#arch).

## Known limitations

### No validated link to later bugs

Whether LCOM4 and `god_class` point at files that go on to need bug fixes
**could not be validated**. On 11 corpus projects with enough history, files
were measured at a commit one year back and their bug-fix commits in the
following year counted, comparing files of matched size. The method was fixed
in advance. For LCOM4 the result is undecided (5 projects with enough data,
concordance 0.522, 95% interval 0.495 to 0.549, where 0.5 is chance); for
`god_class` it is undecided as well (7 projects; flagged files had a bug-fix
rate 0.8 points above their size-matched pairs, interval −6.5 to +18.2).
Undecided is not the same as "no relation": both intervals include chance, so
neither a relation nor its absence was shown. A module's `total_complexity`
did separate them beyond size (8 projects, 0.572, interval 0.511 to 0.634),
but the effect is small, so it gets no threshold. Measurement:
[defect-history.md](../experiments/hardening/defect-history.md).

### LCOM4 and data classes

LCOM4 flags well-written data-holder classes as uncohesive. A class with one
accessor per field — `rename` touching `name`, `promote` touching `tier` — has
methods that share no state, so LCOM4 counts them as separate responsibilities.

This is a property of the metric, not a bug, and it is well documented in the
literature. RefactorLens reports the number as measured rather than
special-casing it away. When reading a report, treat a high LCOM4 on a small
class as a question rather than a verdict; **WMC and DCC separate genuinely
overloaded classes from plain data holders far more reliably.**

### LCOM4 and hub methods

The opposite failure also happens. LCOM4 treats a method call as a connection,
so a large class whose methods all call one shared helper (`self.add(...)`,
`self.fail(...)`, the visitor pattern) forms a single component and scores
LCOM4 = 1 — "perfectly cohesive" — however many unrelated responsibilities it
holds.

Because `god_class` requires `lcom4 >= 3`, such classes escape the smell. On
the hardening reference set, 36 of the 107 classes large enough to qualify
were filtered out by LCOM4, 34 of them only because of call edges; mypy's
217-method `TypeChecker` is one. When a class has very high NOM and WMC but no
`god_class` finding, check it by hand. Measurement:
[metric-accuracy.md §6](../experiments/hardening/metric-accuracy.md).

### `god_class` and stateless methods

LCOM4 counts every method that touches no attribute as its own component. On
the 26-project calibration corpus, 44 of the 96 classes that pass the
`god_class` metric gate are mostly made of such methods.

- **Interfaces are exempt.** A class whose method names are at least half
  stubs (`pass`, `...`, `return None`, `raise NotImplementedError`) has no
  behaviour to split and gets no `god_class`; the report's `stub_methods`
  field shows the count. This removed three classes on the corpus, among them
  mypy's `NodeVisitor` (83 stub methods).
- **Still flagged, possibly wrongly:** GraphQL types whose resolvers are
  `@staticmethod` (five saleor classes), and large visitor or message-catalogue
  classes whose methods only delegate to a shared helper.

Two replacement gates from the literature (Hitz–Montazeri LCOM3 and
Lanza–Marinescu TCC) and two stateful-method variants were measured, and a
blind sample of 32 large classes was labelled — by an LLM (Claude Sonnet 5),
not a person, so treat this as a first signal. By those labels most large
classes are one responsibility with many methods (a visitor, a DataFrame-like
API, a framework base class), and only about one in ten classes flagged
`god_class` clearly holds several unrelated responsibilities. No alternative
gate did measurably better, so the gate is unchanged; treat a `god_class`
finding as "large and possibly unfocused, take a closer look" rather than
"should be split". Measurement:
[density-gate.md](../experiments/hardening/density-gate.md),
[stateless-gate.md](../experiments/hardening/stateless-gate.md).

### Code outside functions and classes

Every metric works on a function or a class defined at the top of a module.
Script-style code written at module level (a training loop in `train.py`),
module-level calls (a CLI built with hundreds of `parser.add_argument(...)`),
and functions or classes defined under `if`/`try` (`if TYPE_CHECKING:`) leave
no trace in the report. On a 26-project corpus this is under 7% of logic lines
for 22 projects, 8-13% for pydantic and rich, 18% for httpie and 56% for
nanoGPT. Constant data tables are not counted as logic. Measurement:
[corpus.md](../experiments/hardening/corpus.md).

## Why DAM and CAM are not measured

Earlier versions reported two more QMOOD metrics. Scan schema 4 drops both,
because on a 26-project calibration corpus they said more about a project's
habits than about its classes:

- **DAM** (ratio of private attributes) follows the project's naming
  convention. In 7 of 19 projects with enough data it did not separate classes
  at all.
- **CAM** (parameter types shared between methods) needs type annotations. It
  carried information for about one class in six.

`annotation_coverage` stays. An `rlens.yaml` that still sets
`metrics.cam_min_annotation_coverage` or `smells.data_class.min_dam` is
rejected with a message that says so. Measurement:
[coverage.md](../experiments/hardening/coverage.md); decision: K19 in
[v2-tanim-kararlari.md](v2-tanim-kararlari.md).