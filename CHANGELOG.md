# Changelog

## 0.1.1 (unreleased)

- Replace the checkout evidence regex with a linear parser for Git fetch options. Exact refspec and merge-parent verification are preserved.
- Clarify the next step for possible flaky failures and document collecting a single workflow attempt.
- Add cross-platform CI, CodeQL, dependency review, advisory Scorecard, and an optional maintainer-triggered Gemini review.

- Improve pytest diagnostics, same-run grouping, workflow-only outcomes, and baseline discovery.
- Retrieve oversized logs by failed step when available and retain partial evidence on transient errors.
- Add the `--version` flag alongside the existing version command.
- Reject conflicting explicit report-format options before reading credentials or collecting GitHub evidence.

## 0.1.0

First public beta.

- Added terminal, Markdown, and JSON diagnostic reports with coverage and next steps.
- Added centralized secret redaction, control-sequence sanitization, and stricter GitHub request and download limits.

- Attribute supported failure groups using comparable CI evidence at the exact base revision.

- Group exact, supported failure fingerprints within one PR revision and preserve job and workflow evidence for every occurrence.

- Added deterministic per-job log classification, extracted failure evidence, and normalized fingerprints to ingestion.

- Added read-only GitHub Actions ingestion from PR and workflow run URLs, including attempt and job metadata and bounded failed-job logs.
- Added installable CLI with help and version commands.
- Added local development checks, GitHub Actions CI, and project documentation.
