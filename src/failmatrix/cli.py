"""Command-line entry point for FailMatrix."""

import json
from importlib.metadata import version as package_version
from typing import Annotated

import httpx
import typer

from failmatrix.attribution import attribute_failures
from failmatrix.github import GitHubClient, GitHubError, github_token, parse_target
from failmatrix.grouping import group_failures
from failmatrix.reporting import build_report, render_text
from failmatrix.security import Redactor

app = typer.Typer(
    help="Collect GitHub Actions evidence for pull request CI diagnostics.",
    no_args_is_help=True,
    add_completion=False,
    pretty_exceptions_show_locals=False,
)


def _version_flag(enabled: bool) -> None:
    if enabled:
        version()
        raise typer.Exit()


@app.callback()
def main(
    show_version: Annotated[
        bool, typer.Option("--version", is_eager=True, callback=_version_flag)
    ] = False,
) -> None:
    """Expose FailMatrix commands as a command group."""


@app.command()
def version() -> None:
    """Show the installed FailMatrix version."""
    typer.echo(f"failmatrix {package_version('failmatrix')}")


@app.command()
def ingest(
    url: Annotated[
        str, typer.Argument(help="GitHub pull request or Actions workflow run URL.")
    ],
    json_output: Annotated[
        bool,
        typer.Option(
            "--json",
            help="Write the report as JSON (alias for --format json).",
        ),
    ] = False,
    anonymous: Annotated[
        bool,
        typer.Option(
            "--anonymous", help="Ignore local credentials for public API reads."
        ),
    ] = False,
    report_format: Annotated[
        str | None,
        typer.Option(
            "--format", help="Report format: terminal (default), markdown, or json."
        ),
    ] = None,
) -> None:
    """Collect workflow metadata and failed job logs without changing GitHub."""
    if report_format is not None and report_format not in {
        "terminal",
        "markdown",
        "json",
    }:
        typer.echo(
            "Error: report format must be terminal, markdown, or json.", err=True
        )
        raise typer.Exit(1)
    if json_output and report_format is not None and report_format != "json":
        typer.echo(f"Error: --json conflicts with --format {report_format}.", err=True)
        raise typer.Exit(1)
    report_format = "json" if json_output else (report_format or "terminal")
    redactor = Redactor()
    try:
        target = parse_target(url)
        token = None if anonymous else github_token()
        redactor = Redactor(token)
        with httpx.Client(timeout=10) as http:
            github = GitHubClient(http, token)
            evidence = github.collect(target)
            grouping, classifications = group_failures(evidence)
            attribution = attribute_failures(evidence, grouping, github)
    except GitHubError as error:
        typer.echo(f"Error: {redactor.text(str(error))}", err=True)
        raise typer.Exit(1) from None

    report = build_report(evidence, grouping, classifications, attribution, redactor)
    if report_format == "json":
        typer.echo(json.dumps(report, ensure_ascii=True))
        return
    typer.echo(render_text(report, markdown=report_format == "markdown"))
    if report_format == "terminal":
        for note in report["notes"]:
            typer.echo(" ".join(note.split()), err=True)
