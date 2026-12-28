"""Benchmark reproducible PR-to-report cases without network or credentials."""

import argparse
import json
import platform
from statistics import median
from time import perf_counter

if __package__:
    from .pr_fixture import run_case
else:
    from pr_fixture import run_case

CASES = ((2, "json"), (2, "markdown"), (20, "json"), (20, "markdown"))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--iterations", type=int, default=9)
    args = parser.parse_args()
    if args.iterations < 1:
        parser.error("--iterations must be positive")

    print(
        f"Python {platform.python_version()}, "
        f"{platform.system()} {platform.machine()}, "
        f"{args.iterations} measured iterations per case, one warm-up"
    )
    for jobs, output_format in CASES:
        output, requests = run_case(jobs, output_format)
        if output_format == "json":
            report = json.loads(output)
            assert report["summary"]["failed_check_count"] == 2 * jobs
            assert len(report["attribution"]["verdicts"]) == 2
        else:
            assert f"Failed checks observed: {2 * jobs}" in output

        timings = []
        for _ in range(args.iterations):
            start = perf_counter()
            output, calls = run_case(jobs, output_format)
            timings.append((perf_counter() - start) * 1000)
            assert calls == requests
        print(
            f"{2 * jobs:2d} failed jobs | {output_format:8s} | "
            f"{requests:3d} HTTP requests | "
            f"{len(output.encode('utf-8')):6d} bytes | "
            f"median {median(timings):.1f} ms | "
            f"range {min(timings):.1f} to {max(timings):.1f} ms"
        )


if __name__ == "__main__":
    main()
