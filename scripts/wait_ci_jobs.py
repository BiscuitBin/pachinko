"""Wait for sibling CI jobs in the current GitHub Actions run to succeed.

Polls the GitHub Actions jobs API (with pagination) about once a second until
every required sibling job completes with conclusion `success`, failing closed:
- `lint` and `image` must both be present, and every job in the run except
  `check` and `semver` must complete with conclusion `success`.
- Any other conclusion (`failure`, `cancelled`, `skipped`, `timed_out`,
  `neutral`, `None`, or unknown) for the current attempt fails at once.
- API errors, bad JSON, missing required jobs, or stale earlier-attempt
  failures are retried until the deadline (default 360 s), then fail.
- Uses `GET /repos/{repo}/actions/runs/{run_id}/jobs?filter=latest` so jobs
  that passed in an earlier attempt and were carried over by "Re-run failed
  jobs" remain visible as `success`.
"""

from __future__ import annotations

import argparse
from collections.abc import Callable
import json
import os
import re
import sys
import time
from typing import Any
import urllib.error
import urllib.request

REQUIRED_JOBS = frozenset({"lint", "image"})
EXEMPT_JOBS = frozenset({"check", "semver"})
PER_PAGE = 100
MAX_PAGES = 50
DEFAULT_INTERVAL_SECONDS = 1.0
DEFAULT_DEADLINE_SECONDS = 360.0
REQUEST_TIMEOUT_SECONDS = 15.0
NEXT_LINK_RE = re.compile(r'<([^>]+)>\s*;\s*rel="next"')

# Fetcher takes a URL and returns (raw_body_bytes, next_link_header_or_none).
Fetcher = Callable[[str], tuple[bytes, str | None]]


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

    def fetch(url: str) -> tuple[bytes, str | None]:
        req = urllib.request.Request(url, headers=headers, method="GET")
        try:
            with urllib.request.urlopen(req, timeout=REQUEST_TIMEOUT_SECONDS) as resp:
                body = resp.read()
                link = resp.headers.get("Link")
                return body, link
        except (urllib.error.URLError, TimeoutError, OSError) as exc:
            raise ApiError(f"request failed for {url}: {exc}") from exc

    return fetch


def parse_next_link(link_header: str | None) -> str | None:
    if not link_header:
        return None
    match = NEXT_LINK_RE.search(link_header)
    return match.group(1) if match else None


def fetch_all_jobs(api_url: str, repo: str, run_id: str, fetch: Fetcher) -> list[dict[str, Any]]:
    """Fetch every page of latest jobs for a workflow run."""
    base = api_url.rstrip("/")
    page = 1
    url: str | None = f"{base}/repos/{repo}/actions/runs/{run_id}/jobs?filter=latest&per_page={PER_PAGE}&page={page}"
    all_jobs: list[dict[str, Any]] = []
    seen_urls: set[str] = set()

    for _ in range(MAX_PAGES):
        if url is None or url in seen_urls:
            break
        seen_urls.add(url)
        raw, link = fetch(url)
        try:
            payload = json.loads(raw.decode("utf-8"))
        except (UnicodeDecodeError, json.JSONDecodeError) as exc:
            raise ApiError(f"invalid JSON from {url}: {exc}") from exc
        if not isinstance(payload, dict) or not isinstance(payload.get("jobs"), list):
            raise ApiError(f"unexpected payload shape from {url}")

        page_jobs = payload["jobs"]
        for item in page_jobs:
            if not isinstance(item, dict) or not isinstance(item.get("name"), str) or not isinstance(item.get("status"), str):
                raise ApiError(f"malformed job entry from {url}")
            all_jobs.append(item)

        next_url = parse_next_link(link)
        if next_url is not None:
            url = next_url
            continue

        total_count = payload.get("total_count")
        if isinstance(total_count, int) and len(all_jobs) < total_count and len(page_jobs) > 0:
            page += 1
            url = f"{base}/repos/{repo}/actions/runs/{run_id}/jobs?filter=latest&per_page={PER_PAGE}&page={page}"
            continue
        break
    else:
        raise ApiError(f"exceeded {MAX_PAGES} pages of jobs")

    return all_jobs


def select_latest_by_name(jobs: list[dict[str, Any]]) -> dict[str, dict[str, Any]]:
    """Index jobs by name, preferring the newest attempt/id on duplicates."""
    by_name: dict[str, dict[str, Any]] = {}
    for job in jobs:
        name = job["name"]
        prev = by_name.get(name)
        if prev is None:
            by_name[name] = job
            continue
        prev_key = (prev.get("run_attempt") or 0, prev.get("id") or 0)
        curr_key = (job.get("run_attempt") or 0, job.get("id") or 0)
        if curr_key > prev_key:
            by_name[name] = job
        elif curr_key == prev_key and job.get("conclusion") != "success":
            # Fail closed on colliding duplicate records in the same attempt.
            by_name[name] = job
    return by_name


def evaluate_jobs(
    jobs: list[dict[str, Any]],
    *,
    current_attempt: int,
    required: frozenset[str] = REQUIRED_JOBS,
    exempt: frozenset[str] = EXEMPT_JOBS,
) -> tuple[str, str]:
    """Return ('pass' | 'fail' | 'wait', message) for one poll snapshot."""
    by_name = select_latest_by_name(jobs)
    gated = {name: job for name, job in by_name.items() if name not in exempt}

    # Check completed failures first so a known failure exits immediately even
    # if another job is still running or missing.
    stale: list[str] = []
    pending: list[str] = []
    for name in sorted(gated):
        job = gated[name]
        status = job["status"]
        conclusion = job.get("conclusion")
        attempt = job.get("run_attempt")
        is_earlier = isinstance(attempt, int) and attempt < current_attempt

        if status != "completed":
            pending.append(f"{name} ({status})")
            continue

        if conclusion == "success":
            continue

        if is_earlier:
            # On "Re-run failed jobs", an earlier attempt's failed job may appear
            # briefly before the new attempt's queued job propagates. Retry until
            # the new attempt appears or fail closed at the deadline.
            stale.append(f"{name} (attempt {attempt} conclusion={conclusion!r})")
            continue

        return "fail", f"job '{name}' finished with conclusion {conclusion!r} (expected 'success')"

    missing = sorted(req for req in required if req not in gated)
    if missing:
        return "wait", f"missing required job(s): {', '.join(missing)}"
    if stale:
        return "wait", f"waiting for re-run job(s) to replace earlier attempt: {', '.join(stale)}"
    if pending:
        return "wait", f"waiting for job(s): {', '.join(pending)}"

    summary = ", ".join(f"{name}=success" for name in sorted(gated))
    return "pass", f"all sibling jobs succeeded ({summary})"


def wait_for_jobs(
    *,
    api_url: str,
    repo: str,
    run_id: str,
    current_attempt: int,
    fetch: Fetcher,
    interval: float = DEFAULT_INTERVAL_SECONDS,
    deadline: float = DEFAULT_DEADLINE_SECONDS,
    clock: Callable[[], float] = time.monotonic,
    sleep: Callable[[float], None] = time.sleep,
) -> tuple[bool, str]:
    """Poll until all sibling jobs succeed, one fails, or deadline expires."""
    end_time = clock() + deadline
    last_reason = "no poll completed"

    while True:
        try:
            jobs = fetch_all_jobs(api_url, repo, run_id, fetch)
            state, detail = evaluate_jobs(jobs, current_attempt=current_attempt)
        except ApiError as exc:
            state, detail = "wait", str(exc)

        if state == "pass":
            return True, detail
        if state == "fail":
            return False, detail

        last_reason = detail
        remaining = end_time - clock()
        if remaining <= 0:
            return False, f"timed out after {deadline:.0f}s: {last_reason}"
        sleep(min(interval, remaining))


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Wait for sibling CI jobs in this workflow run.")
    parser.add_argument("--interval", type=float, default=DEFAULT_INTERVAL_SECONDS)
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
        interval=args.interval,
        deadline=args.deadline,
    )
    if ok:
        print(f"wait-ci-jobs: {detail}")
        return 0
    print(f"::error::wait-ci-jobs: {detail}", file=sys.stderr)
    return 1


if __name__ == "__main__":
    raise SystemExit(main())
