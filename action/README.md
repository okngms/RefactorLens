# RefactorLens diff — GitHub Action

Compares a pull request with its base and comments with the result: metric
changes, new and resolved findings, detected refactorings (including
delegating wrappers left behind), and suspicious improvements. It can fail
the build on new findings only, so an existing codebase is not blocked by
the findings it already has. It calls no model and needs no API key.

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

This only comments. When the comments look right to your team, change `fail-on` to
`new-violation`: new findings then fail the build. How to get there, and how to match the
limits your linter already has:
[Starting with a team](https://github.com/okngms/RefactorLens/blob/main/docs/commands.md#starting-with-a-team).

| Input | Default | Meaning |
|---|---|---|
| `path` | `.` | Directory to scan on both sides |
| `base` | see below | Revision to compare against: a commit, tag or remote branch (`origin/main`) |
| `fail-on` | `none` | `none`, `regression` (a metric got worse) or `new-violation` |
| `comment` | `true` | Post the result as a PR comment (updates its own earlier one) |
| `version` | latest | refactorlens version to install |
| `python-version` | `3.12` | Python used to run RefactorLens |
| `github-token` | the job's token | Token used to post the comment |

**Ratchet.** With `fail-on: new-violation`, a finding fails the build only if
it is not accepted: by `.rlens-baseline.json` in `path` when that file exists,
otherwise by the base revision. Create or refresh the baseline with
`rlens baseline update` and commit it.

Two kinds of finding are shown but do not fail the build:

- `feature_envy_candidate`: a hint based on names alone, marked as a candidate.
- A finding that moved with its code. When a function, class or file is renamed or
  moved, the findings it already had are listed under "Findings moved with the code". If the
  match is not certain, they count as new. With a baseline file, run
  `rlens baseline update` in the same pull request.

The details are in
[docs/commands.md](https://github.com/okngms/RefactorLens/blob/main/docs/commands.md#diff).

**Base.** Without a `base` input, the pull request is compared with the commit
it is merged into: `actions/checkout` checks out GitHub's merge commit, and its
first parent is the base. If you check out the pull request's head instead, the
base is the merge base of the two branches. Either way, findings that the base
branch gained in the meantime are not blamed on the pull request. If the commit
is missing because the clone is shallow, the action says so; set
`fetch-depth: 0`.

**Comment.** Each `path` has one comment per pull request, and later runs update
it. The action recognises it by a hidden marker and by its author, so it never
edits a comment from a person or from another workflow. Findings with the same cause
share a line, and the heading counts both findings and lines. The same text goes to the
job summary. See [example-comment.md](example-comment.md) for real output.

**Pull requests from forks.** GitHub gives them a read-only token, so the comment
cannot be posted. The action logs a warning, the result is in the job summary,
and the gate works as usual. Nothing needs to be configured for this.

**Errors.** If RefactorLens cannot finish, for example because `rlens.yaml` is not
valid, the job fails even with `fail-on: none`. The comment and the job summary
then show the reason instead of a result.

## Versioning

Pin a release tag rather than a branch. The action lives in the
`action/` directory of the RefactorLens repository; GitHub Marketplace lists
only actions whose `action.yml` is at a repository root, so the Marketplace
listing needs either that or a separate repository.
