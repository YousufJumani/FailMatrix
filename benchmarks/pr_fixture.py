"""Development-only synthetic HTTP and CLI fixtures for tests and benchmarks."""

import os
from unittest.mock import patch

import httpx
from typer.testing import CliRunner

from failmatrix.cli import app

PR_URL = "https://github.com/example/project/pull/42"
ROOT = "/repos/example/project"
HEAD, BASE, MERGE = ("1" * 40, "2" * 40, "3" * 40)
TOKEN = "ghp_synthetic_example_not_a_credential"
LOG_SECRET = "synthetic-password-value"


def _run(run_id, sha, workflow, event):
    return {
        "id": run_id,
        "head_sha": sha,
        "head_branch": "main" if event == "push" else "feature",
        "event": event,
        "status": "completed",
        "conclusion": "failure",
        "run_attempt": 1,
        "workflow_id": workflow,
        "name": f"Workflow {workflow}",
        "path": f".github/workflows/workflow-{workflow}.yml",
        "pull_requests": []
        if event == "push"
        else [
            {
                "number": 42,
                "head": {"sha": HEAD},
                "base": {"sha": BASE},
            }
        ],
    }


def _job(run_id, index):
    baseline = run_id >= 20
    status = "success" if baseline and index % 2 == 0 else "failure"
    return {
        "id": run_id * 1000 + index,
        "name": f"tests (case {index}, Python 3.11)",
        "labels": ["ubuntu-latest"],
        "status": "completed",
        "conclusion": status,
        "started_at": "2026-01-01T08:00:00Z" if baseline else "2026-01-01T12:00:00Z",
        "completed_at": "2026-01-01T09:00:00Z" if baseline else "2026-01-01T13:00:00Z",
        "steps": [{"number": 1, "name": "Run tests", "conclusion": status}],
    }


def run_case(jobs_per_workflow=2, output_format="json"):
    """Run the CLI in process with synthetic HTTP responses."""
    requests = 0

    def handler(request):
        nonlocal requests
        requests += 1
        assert request.method == "GET"
        path = request.url.path
        if request.url.host == "release-fixtures.blob.core.windows.net":
            assert "authorization" not in request.headers
            assert "cookie" not in request.headers
            index = int(path.rsplit("/", 1)[-1])
            case = "checkout" if index % 2 == 0 else "export"
            log = (
                "\x1b[32m##[group]Run pytest\x1b[0m\n"
                f"FAILED tests/test_cart.py::test_{case} - "
                "AssertionError: expected value\n"
                f"Authorization: Bearer {TOKEN}\nPASSWORD={LOG_SECRET}\n"
            )
            return httpx.Response(200, text=log)

        assert request.url.host == "api.github.com"
        assert request.headers["authorization"] == f"Bearer {TOKEN}"
        if path == f"{ROOT}/pulls/42":
            return httpx.Response(
                200,
                json={
                    "number": 42,
                    "head": {"sha": HEAD},
                    "base": {"sha": BASE, "ref": "main"},
                    "merge_commit_sha": MERGE,
                },
            )
        if path == f"{ROOT}/actions/runs":
            sha = request.url.params["head_sha"]
            if sha == BASE:
                assert request.url.params["branch"] == "main"
                items = [_run(20, BASE, 1, "push"), _run(21, BASE, 2, "push")]
            elif sha == HEAD:
                items = [
                    _run(10, HEAD, 1, "pull_request"),
                    _run(11, HEAD, 2, "pull_request"),
                ]
            else:
                assert sha == MERGE
                items = []
            return httpx.Response(
                200, json={"workflow_runs": items, "total_count": len(items)}
            )
        if path.startswith(f"{ROOT}/contents/"):
            assert request.url.params["ref"] in {BASE, MERGE}
            return httpx.Response(200, json={"type": "file", "sha": "a" * 40})
        if path.endswith("/attempts/1/jobs"):
            run_id = int(path.split("/")[-4])
            jobs = [_job(run_id, index) for index in range(jobs_per_workflow)]
            return httpx.Response(200, json={"jobs": jobs, "total_count": len(jobs)})
        if path.endswith("/logs"):
            job_id = int(path.split("/")[-2])
            return httpx.Response(
                302,
                headers={
                    "Location": f"https://release-fixtures.blob.core.windows.net/{job_id}?sig=fixture"
                },
            )
        raise AssertionError(f"Unexpected fixture path: {path}")

    transport = httpx.MockTransport(handler)
    client = httpx.Client(transport=transport)
    with (
        patch("failmatrix.cli.httpx.Client", return_value=client),
        patch.dict(os.environ, {"GH_TOKEN": TOKEN}),
    ):
        result = CliRunner().invoke(app, ["ingest", "--format", output_format, PR_URL])
    if result.exception is not None:
        raise result.exception
    assert result.exit_code == 0
    assert TOKEN not in result.output
    assert LOG_SECRET not in result.output
    assert "sig=fixture" not in result.output
    assert "\x1b" not in result.output
    return result.stdout, requests
