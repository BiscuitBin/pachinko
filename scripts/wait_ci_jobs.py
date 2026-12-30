"""Wait for sibling CI jobs in the current GitHub Actions run attempt.

Polls `GET /repos/{repo}/actions/runs/{run_id}/attempts/{attempt}/jobs` until
every required sibling job completes with conclusion `success`, failing closed:
- `lint` and `image` must both be present, and every job entry in the attempt
  except `check` and `semver` must be `completed` with `success`.
- Every entry must have `run_attempt == current_attempt`; any other value,
  missing/invalid `total_count`, or truncated listing raises `ApiError` and
  retries until the deadline.
- Duplicate job names are never collapsed; every entry is judged individually.
- Any non-success conclusion (`failure`, `cancelled`, `skipped`, `timed_out`,
  `neutral`, `None`, or unknown) fails at once.
- Polls every 1 s for the first 45 s, then every 5 s until the deadline (360 s).
"""

from __future__ import annotations

import argparse
from collections.abc import Callable
import http.client
import json
import os
import sys
import time
from typing import Any
import urllib.error
import urllib.request

REQUIRED_JOBS = frozenset({"lint", "image"})
EXEMPT_JOBS = frozenset({"check", "semver"})
PER_PAGE = 100
MAX_PAGES = 50
FAST_WINDOW_SECONDS = 45.0
FAST_INTERVAL_SECONDS = 1.0
SLOW_INTERVAL_SECONDS = 5.0
DEFAULT_DEADLINE_SECONDS = 360.0
REQUEST_TIMEOUT_SECONDS = 15.0

Fetcher = Callable[[str], bytes]


class ApiError(RuntimeError):
    """Retryable GitHub API or response-decoding failure."""


def make_http_fetcher(token: str) -> Fetcher:
    """Build a standard-library HTTP fetcher authenticated with `token`."""
    headers = {
        "Accept": "application/vnd.github+json",
        "Authorization": f"Bearer {token}",
        "X-GitHub-Api-Version": "2022-11-28",
        "User-Agent": "pachinko-wait-ci-jobs",
    }

    def fetch(url: str) -> bytes:
        req = urllib.request.Request(url, headers=headers, method="GET")
        try:
            with urllib.request.urlopen(req, timeout=REQUEST_TIMEOUT_SECONDS) as resp:
                return resp.read()
        except (urllib.error.URLError, http.client.HTTPException, TimeoutError, OSError) as exc:
            raise ApiError(f"request failed for {url}: {exc}") from exc

    return fetch


def is_exact_int(value: object) -> bool:
    return type(value) is int


def fetch_attempt_jobs(
    api_url: str,
    repo: str,
    run_id: str,
    current_attempt: int,
    fetch: Fetcher,
) -> list[dict[str, Any]]:
    """Fetch every page of jobs for this run attempt; reject truncated listings."""
    base = api_url.rstrip("/")
    endpoint = f"{base}/repos/{repo}/actions/runs/{run_id}/attempts/{current_attempt}/jobs"
    all_jobs: list[dict[str, Any]] = []
    expected_total: int | None = None

    for page in range(1, MAX_PAGES + 1):
        url = f"{endpoint}?per_page={PER_PAGE}&page={page}"
        raw = fetch(url)
        try:
            payload = json.loads(raw.decode("utf-8"))
        except (UnicodeDecodeError, json.JSONDecodeError) as exc:
            raise ApiError(f"invalid JSON from {url}: {exc}") from exc
        if not isinstance(payload, dict) or not isinstance(payload.get("jobs"), list):
            raise ApiError(f"unexpected payload shape from {url}")

        total_count = payload.get("total_count")
        if not is_exact_int(total_count) or total_count < 0:
            raise ApiError(f"missing or invalid total_count from {url}: {total_count!r}")
        if expected_total is None or total_count > expected_total:
            expected_total = total_count

        page_jobs = payload["jobs"]
        for item in page_jobs:
            if (
                not isinstance(item, dict)
                or not isinstance(item.get("name"), str)
                or not isinstance(item.get("status"), str)
                or not is_exact_int(item.get("run_attempt"))
                or item["run_attempt"] != current_attempt
            ):
                raise ApiError(f"malformed or wrong-attempt job entry from {url}: {item!r}")
            all_jobs.append(item)

        if len(all_jobs) >= expected_total:
            return all_jobs
        if not page_jobs:
            raise ApiError(f"incomplete job listing: got {len(all_jobs)} of {expected_total}")

    raise ApiError(f"exceeded {MAX_PAGES} pages (got {len(all_jobs)} of {expected_total})")


def evaluate_jobs(
    jobs: list[dict[str, Any]],
    *,
    required: frozenset[str] = REQUIRED_JOBS,
    exempt: frozenset[str] = EXEMPT_JOBS,
) -> tuple[str, str]:
    """Return ('pass' | 'fail' | 'wait', message); judge every entry individually."""
    seen_names: set[str] = set()
    pending: list[str] = []

    for job in jobs:
        name = job["name"]
        if name in exempt:
            continue
        seen_names.add(name)
        status = job["status"]
        if status != "completed":
            pending.append(f"{name} ({status})")
            continue
        conclusion = job.get("conclusion")
        if conclusion != "success":
            return "fail", f"job '{name}' finished with conclusion {conclusion!r} (expected 'success')"

    missing = sorted(req for req in required if req not in seen_names)
    if missing:
        return "wait", f"missing required job(s): {', '.join(missing)}"
    if pending:
        return "wait", f"waiting for job(s): {', '.join(pending)}"

    summary = ", ".join(f"{name}=success" for name in sorted(seen_names))
    return "pass", f"all sibling jobs succeeded ({summary})"


def wait_for_jobs(
    *,
    api_url: str,
    repo: str,
    run_id: str,
    current_attempt: int,
    fetch: Fetcher,
    fast_window: float = FAST_WINDOW_SECONDS,
    fast_interval: float = FAST_INTERVAL_SECONDS,
    slow_interval: float = SLOW_INTERVAL_SECONDS,
    deadline: float = DEFAULT_DEADLINE_SECONDS,
    clock: Callable[[], float] = time.monotonic,
    sleep: Callable[[float], None] = time.sleep,
) -> tuple[bool, str]:
    """Poll until all sibling jobs succeed, one fails, or the deadline expires."""
    start_time = clock()
    end_time = start_time + deadline
    last_reason = "no poll completed"

    while True:
        try:
            jobs = fetch_attempt_jobs(api_url, repo, run_id, current_attempt, fetch)
            state, detail = evaluate_jobs(jobs)
        except ApiError as exc:
            state, detail = "wait", str(exc)

        if state == "pass":
            return True, detail
        if state == "fail":
            return False, detail

        last_reason = detail
        now = clock()
        remaining = end_time - now
        if remaining <= 0:
            return False, f"timed out after {deadline:.0f}s: {last_reason}"
        interval = fast_interval if (now - start_time) < fast_window else slow_interval
        sleep(min(interval, remaining))


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Wait for sibling CI jobs in this run attempt.")
    parser.add_argument("--deadline", type=float, default=DEFAULT_DEADLINE_SECONDS)
    args = parser.parse_args(argv)

    repo = os.environ.get("GITHUB_REPOSITORY", "")
    run_id = os.environ.get("GITHUB_RUN_ID", "")
    attempt_raw = os.environ.get("GITHUB_RUN_ATTEMPT", "")
    api_url = os.environ.get("GITHUB_API_URL", "https://api.github.com")
    token = os.environ.get("GH_TOKEN", "")

    if not repo or not run_id or not attempt_raw.isdigit() or not token:
        print(
            "::error::wait_ci_jobs: GITHUB_REPOSITORY, GITHUB_RUN_ID, numeric GITHUB_RUN_ATTEMPT, and GH_TOKEN are required",
            file=sys.stderr,
        )
        return 2

    ok, detail = wait_for_jobs(
        api_url=api_url,
        repo=repo,
        run_id=run_id,
        current_attempt=int(attempt_raw),
        fetch=make_http_fetcher(token),
        deadline=args.deadline,
    )
    if ok:
        print(f"wait-ci-jobs: {detail}")
        return 0
    print(f"::error::wait-ci-jobs: {detail}", file=sys.stderr)
    return 1


if __name__ == "__main__":
    raise SystemExit(main())
