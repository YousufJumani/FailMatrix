"""End-to-end CLI report tests with synthetic HTTP responses."""

import json
import os
from unittest.mock import patch

import httpx
from typer.testing import CliRunner

from benchmarks.pr_fixture import HEAD, ROOT, TOKEN, _job, _run, run_case
from failmatrix.cli import app


def rerun_report(latest_conclusion, suffix=""):
    run_path = f"{ROOT}/actions/runs/10"
    first = _run(10, HEAD, 1, "push")
    responses = {
        run_path: {**first, "run_attempt": 2, "conclusion": latest_conclusion},
        f"{run_path}/attempts/1": first,
        f"{run_path}/attempts/1/jobs": {"jobs": [_job(10, 0)]},
        f"{run_path}/attempts/2/jobs": {"jobs": []},
    }

    def handler(request):
        if request.url.path == f"{ROOT}/actions/jobs/10000/logs":
            return httpx.Response(200, content=b"FAILED test_cart.py - AssertionError")
        return httpx.Response(200, json=responses[request.url.path])

    url = "https://github.com/example/project/actions/runs/10" + suffix
    client = httpx.Client(transport=httpx.MockTransport(handler))
    with (
        patch("failmatrix.cli.httpx.Client", return_value=client),
        patch.dict(os.environ, {"GH_TOKEN": TOKEN}),
    ):
        result = CliRunner().invoke(app, ["ingest", "--json", url])
    assert result.exit_code == 0
    return json.loads(result.stdout)


def test_direct_failed_attempt_keeps_latest_passing_run_result():
    report = rerun_report("success", "/attempts/1")
    assert [a["number"] for a in report["runs"][0]["attempts"]] == [1]
    assert report["summary"]["failed_attempt_count"] == 1
    assert report["summary"]["failed_run_count"] == 0
    assert report["summary"]["failed_runs_without_checks"] == 0


def test_earlier_failed_checks_do_not_cover_a_rerun_without_jobs():
    summary = rerun_report("startup_failure")["summary"]
    assert summary["failed_check_count"] == 1
    assert summary["failed_attempt_count"] == 2
    assert summary["failed_run_count"] == 1
    assert summary["failed_runs_without_checks"] == 1
    assert summary["workflow_failures_without_jobs"][0]["attempt"] == 2
    assert summary["analysis_status"] == "incomplete"


def test_direct_link_cannot_supply_checks_for_a_later_failed_attempt():
    summary = rerun_report("failure", "/attempts/1")["summary"]
    assert summary["failed_attempt_count"] == 1
    assert summary["failed_runs_without_checks"] == 1
    assert summary["workflow_failures_without_jobs"] == []
    assert summary["analysis_status"] == "incomplete"


def test_pr_ingestion_to_structured_attribution_report():
    output, requests = run_case()
    payload = json.loads(output)
    assert requests == 24
    assert payload["summary"]["failed_check_count"] == 4
    assert payload["summary"]["log_status_counts"] == {"downloaded": 4}
    groups = payload["grouping"]["groups"]
    assert {group["category"] for group in groups} == {"test"}
    assert len(groups) == 2
    assert all(group["occurrence_count"] == 2 for group in groups)
    verdicts = {item["verdict"]: item for item in payload["attribution"]["verdicts"]}
    assert verdicts.keys() == {
        "suspected PR regression",
        "observed pre-existing failure",
    }
    ref = verdicts["observed pre-existing failure"]["baselines"][0]
    assert ref["excerpt"] == "AssertionError: expected value"
    assert ref["url"].startswith("https://github.com/example/project/actions/runs/")
    assert "[redacted]" in payload["runs"][0]["attempts"][0]["jobs"][0]["log"]


def test_pr_ingestion_to_markdown_and_terminal_reports():
    terminal, _ = run_case(output_format="terminal")
    markdown, _ = run_case(output_format="markdown")
    for output in (terminal, markdown):
        assert "Failed checks observed: 4" in output
        assert "observed pre-existing failure" in output
        assert "suspected PR regression" in output
        assert "Next step" in output
    assert markdown.startswith("# FailMatrix CI report")
    assert "[Baseline](https://github.com/example/project/actions/runs/" in markdown
