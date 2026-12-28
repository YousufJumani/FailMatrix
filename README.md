# FailMatrix

[![PyPI](https://img.shields.io/pypi/v/failmatrix.svg)](https://pypi.org/project/failmatrix/)
[![CI](https://github.com/Mohit-25-tech/FailMatrix/actions/workflows/ci.yml/badge.svg)](https://github.com/Mohit-25-tech/FailMatrix/actions/workflows/ci.yml)
[![Python 3.11+](https://img.shields.io/badge/python-3.11%2B-blue)](https://github.com/Mohit-25-tech/FailMatrix/blob/main/pyproject.toml)
[![Apache 2.0](https://img.shields.io/badge/license-Apache--2.0-blue)](LICENSE)

FailMatrix is a local-first Python CLI for diagnosing GitHub pull request CI failures. It collects GitHub Actions evidence, groups repeated failures, and uses comparable base-branch jobs to explain which failures may be new, pre-existing, or flaky.

Use it to turn scattered failed checks into a report with source links and explicit evidence limits. Exact, supported fingerprints can group across workflows; baseline verdicts require comparable jobs at the exact base revision. Analysis is deterministic and GitHub access is read-only.

Version **0.1.1** is the upcoming patch for the public beta. It supports GitHub.com and GitHub Actions on Python 3.11 or later.

## Quick start

Once `0.1.1` is available on PyPI:

```sh
uv tool install failmatrix==0.1.1
failmatrix --version
failmatrix ingest https://github.com/OWNER/REPO/pull/123
failmatrix ingest --format markdown https://github.com/OWNER/REPO/pull/123 > report.md
```

Replace `OWNER/REPO/pull/123` with a real GitHub pull request. For authenticated log access, set `GH_TOKEN` or sign in with `gh auth login` first. A public PR can still have inaccessible logs.

From a local checkout, with Python 3.11 or later and [uv](https://docs.astral.sh/uv/):

```sh
uv sync --locked
uv run --locked failmatrix --help
uv run --locked failmatrix version
```

To try the release candidate from a local wheel:

```sh
uv build
uv tool install ./dist/failmatrix-0.1.1-py3-none-any.whl
failmatrix version
failmatrix --version
failmatrix ingest https://github.com/OWNER/REPO/pull/123
```

## Collect GitHub Actions evidence

A checked-in [synthetic end-to-end fixture](tests/test_end_to_end.py) verifies a report with four failed checks, two supported groups, and both a suspected regression and an observed pre-existing failure. Its terminal and Markdown reports include `Failed checks observed: 4`, the two verdicts, source links, and next steps. Run `uv run --locked pytest tests/test_end_to_end.py` to reproduce this example without GitHub access. Real results depend on available logs and comparable baseline runs.

Selected lines from that verified Markdown report (synthetic repository and commits):

```text
# FailMatrix CI report
Collected 2 runs, 2 attempts, 4 jobs.
Failed checks observed: 4 job attempts across 2 failed workflows.
Logs downloaded: 4
Failure grouping: 4 occurrences, 2 unique supported failures, 0 ungrouped.
Attribution: observed pre-existing failure
Attribution: suspected PR regression
```

```sh
uv run --locked failmatrix ingest https://github.com/OWNER/REPO/pull/123
uv run --locked failmatrix ingest https://github.com/OWNER/REPO/actions/runs/456
uv run --locked failmatrix ingest --json https://github.com/OWNER/REPO/actions/runs/456 > evidence.json
uv run --locked failmatrix ingest --format markdown https://github.com/OWNER/REPO/pull/123 > report.md
```

To inspect one specific attempt of a run instead of every available attempt, append `/attempts/N` to the run URL. Replace `456` with the run ID from the Actions run URL and `2` with the attempt number you want, and request Markdown output with `--format markdown`:

```sh
uv run --locked failmatrix ingest --format markdown https://github.com/OWNER/REPO/actions/runs/456/attempts/2 > report.md
```

Use the attempt URL when you already know which try you care about — for example, to look only at the failed first attempt after a rerun passed, or only at the rerun itself, without collecting the other attempts of the same run. Supply the pull request URL instead when the question is whether a failure is new or pre-existing on that PR: PR ingestion collects the runs associated with the PR head and merge SHA and compares against comparable base-branch jobs, which a single run or attempt URL does not set up.

FailMatrix uses `GH_TOKEN`, then `GITHUB_TOKEN`, then the active `gh` login for github.com. Without credentials it tries anonymous access. Use `--anonymous` to bypass local credentials for public metadata. GitHub can require authentication for job logs even when the repository is public. For a fine-grained token, grant read access to Actions and Pull requests on the target repository.

PR ingestion searches the base repository for runs associated with the current head and available merge SHA, including runs GitHub omits from the PR list on fork workflows. GitHub may omit associations or runs created for other commits. Run URLs collect available attempts, and an `/attempts/N` suffix selects one attempt. Incomplete runs return the evidence available at collection time. Listings stop at ten pages per query and indicate when a limit may have hidden results.

The default terminal report shows failed checks, grouped failures, verdicts, source links, evidence excerpts, and suggested next steps. Use `--format markdown` for a portable report, or `--format json` (also `--json`) for structured output. Both JSON options may be used together, but `--json` cannot be combined with an explicit `--format terminal` or `--format markdown`. JSON retains the existing evidence fields, includes sanitized downloaded logs, and adds a summary. Counts are limited to collected evidence, and reports flag incomplete analysis.

PR collection is capped at 300 HTTP requests, including retries. Collection and baseline reads share a 180-second network deadline and stop starting requests after GitHub API rate limiting. FailMatrix reports collected evidence when it can, and identifies incomplete results. Metadata responses are capped at 8 MiB, and log downloads at 1 MiB per job and 10 MiB total. For an oversized job response with one identified failed step, FailMatrix tries the GitHub step log within the same byte limits. JSON identifies step-only evidence. Interrupted downloads retain complete lines where available. Workflows marked `action_required` without jobs are surfaced separately from failed checks.

The summary shows a category for each ingested failed job with enough log evidence. JSON includes the chosen error, detected test identifiers, exception type, stack trace, step context, and a deterministic fingerprint where available. Categories cover test, build, dependency, network, resource, timeout, lint, typecheck, configuration, permission, repository policy, performance, and unknown errors. Signs of a failure must appear in the log. A job with only an exit-code wrapper, missing logs, or unsupported content has no category or fingerprint. A partial log can yield a classification from complete lines, with its partial status preserved.

Fingerprints ignore common presentation and runner differences such as ANSI colors, timestamps, runner checkout roots, and stack trace line offsets. Test identifiers, meaningful error text, and stack locations distinguish failures. The parser uses local rules, so logs from unfamiliar tools may have little classifiable evidence.

Grouping requires an exact fingerprint match backed by complete log evidence and a qualified test identifier or source location. PR groups can span workflows, attempts, platforms, and Python versions at the current head or merge SHA. Standalone workflow groups stay within the requested run and its confirmed head SHA. Unknown errors, partial or missing logs, generic messages, and unverified revisions remain separate, with reasons in JSON.

The CLI displays group IDs and counts. JSON includes every occurrence's workflow, run, attempt, job, source links, and a bounded excerpt. Each job attempt counts once. The unique failure count includes supported groups with one or more occurrences. Ungrouped occurrences have a separate count.

For each supported group, FailMatrix looks for push runs on the PR's base branch at the exact base SHA. It checks the workflow file, job name, runner labels, and step execution before comparing results. Baseline jobs must have completed before the PR job began. JSON retains comparison reasons, run and attempt links, and available matching or differing baseline evidence.

- **Suspected PR regression** means each affected execution has comparable passing baseline evidence, with no conflicting or incomplete candidate evidence.
- **Observed pre-existing failure** means a comparable baseline job had the same normalized failure fingerprint.
- **Possible flaky behavior** means a comparable later PR attempt passed, or the same baseline run had both a passing and matching failed attempt for the same execution.
- **Inconclusive** means the evidence did not support another verdict. Missing runs, changed workflow files, skipped steps, and inaccessible logs do not count as passes. Ungrouped failures are not attributed.

Baseline discovery is capped at 30 runs across three pages, three attempts per run, 80 HTTP requests, and 4 MiB of log data per invocation, with a 1 MiB cap per log. For fork PR runs without GitHub PR refs, a complete checkout record can establish the execution revision when GitHub confirms the merge commit's exact base and head parents. Metadata and log classifications are cached within the invocation. No reruns are triggered. Fine-grained tokens also need Contents read access for revision verification.

FailMatrix redacts the active GitHub credential and recognizable secrets from metadata and logs before using them, and removes terminal control sequences. GitHub authorization stays on the GitHub API host, including when a log download redirects to supported storage. Redaction is pattern-based. Review reports before sharing them, since private repository details and unrecognized secrets can appear in CI data.

See the [0.1.1 changelog](CHANGELOG.md), [roadmap](docs/ROADMAP.md), [release validation](docs/RELEASE_VALIDATION.md), and [contribution guide](CONTRIBUTING.md). FailMatrix uses the [Apache 2.0 license](LICENSE).

Historical [PyTorch and pandas case studies](docs/CASE_STUDIES.md) show repeated-failure grouping and the limits of a targeted baseline verdict. They include source links and reproduction commands; fresh results depend on current GitHub evidence access.

Full authenticated runs can hit network limits or encounter unavailable logs. A partial report covers only collected evidence. See the [release procedure](docs/RELEASING.md) for publisher configuration.
