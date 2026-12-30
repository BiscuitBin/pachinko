"""Unit tests for `scripts/wait_ci_jobs.py` (no real sleeping or network)."""

from __future__ import annotations

import http.client
import json
from pathlib import Path
import sys
import unittest
from unittest import mock
import urllib.error
import urllib.request

REPO_ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO_ROOT / "scripts"))

import wait_ci_jobs  # noqa: E402


class FakeClock:
    def __init__(self) -> None:
        self.now = 0.0
        self.sleeps: list[float] = []

    def clock(self) -> float:
        return self.now

    def sleep(self, seconds: float) -> None:
        self.sleeps.append(seconds)
        self.now += seconds


_DEFAULT = object()
_OMIT = object()


def encode_payload(jobs: list[dict[str, object]], *, total_count: object = _DEFAULT) -> bytes:
    body: dict[str, object] = {"jobs": jobs}
    if total_count is _DEFAULT:
        body["total_count"] = len(jobs)
    elif total_count is not _OMIT:
        body["total_count"] = total_count
    return json.dumps(body).encode("utf-8")


def job(name: str, status: str = "completed", conclusion: object = "success", *, attempt: object = 1) -> dict[str, object]:
    return {"name": name, "status": status, "conclusion": conclusion, "run_attempt": attempt}


def parse_workflow_jobs(workflow_text: str) -> dict[str, dict[str, bool]]:
    """Parse top-level jobs under `jobs:` and note whether each declares `needs:`."""
    jobs: dict[str, dict[str, bool]] = {}
    in_jobs = False
    current: str | None = None
    for line in workflow_text.splitlines():
        if line.startswith("jobs:"):
            in_jobs = True
            continue
        if not in_jobs:
            continue
        if line and not line[0].isspace() and not line.startswith("#"):
            break
        if line.startswith("  ") and not line.startswith("   ") and line.rstrip().endswith(":"):
            name = line.strip()[:-1]
            if name and not name.startswith("#"):
                current = name
                jobs[current] = {"has_needs": False}
                continue
        if current is not None and line.startswith("    needs:"):
            jobs[current]["has_needs"] = True
    return jobs


class WaitCiJobsTests(unittest.TestCase):
    def _wait(self, fetcher, *, attempt: int = 1, deadline: float = 10.0) -> tuple[bool, str, FakeClock]:
        fake = FakeClock()
        ok, detail = wait_ci_jobs.wait_for_jobs(
            api_url="https://api.github.test",
            repo="BiscuitBin/pachinko",
            run_id="42",
            current_attempt=attempt,
            fetch=fetcher,
            deadline=deadline,
            clock=fake.clock,
            sleep=fake.sleep,
        )
        return ok, detail, fake

    def test_uses_attempt_endpoint_and_ignores_check_and_semver(self) -> None:
        seen_urls: list[str] = []
        responses = [
            encode_payload([
                job("check", status="in_progress", conclusion=None, attempt=2),
                job("semver", status="completed", conclusion="failure", attempt=2),
                job("lint", status="in_progress", conclusion=None, attempt=2),
                job("image", status="completed", conclusion="success", attempt=2),
            ]),
            encode_payload([
                job("check", status="in_progress", conclusion=None, attempt=2),
                job("semver", status="completed", conclusion="failure", attempt=2),
                job("lint", status="completed", conclusion="success", attempt=2),
                job("image", status="completed", conclusion="success", attempt=2),
            ]),
        ]

        def fetcher(url: str) -> bytes:
            seen_urls.append(url)
            return responses[min(len(seen_urls) - 1, len(responses) - 1)]

        ok, detail, clock = self._wait(fetcher, attempt=2)
        self.assertTrue(ok, detail)
        self.assertEqual(
            seen_urls,
            [
                "https://api.github.test/repos/BiscuitBin/pachinko/actions/runs/42/attempts/2/jobs?per_page=100&page=1",
                "https://api.github.test/repos/BiscuitBin/pachinko/actions/runs/42/attempts/2/jobs?per_page=100&page=1",
            ],
        )
        self.assertEqual(clock.sleeps, [1.0])
        self.assertIn("image=success", detail)
        self.assertIn("lint=success", detail)

    def test_wrong_run_attempt_retries_and_fails_at_deadline(self) -> None:
        for bad_attempt in (1, 3, None, "2", True):
            with self.subTest(bad_attempt=bad_attempt):
                def fetcher(_url: str, att: object = bad_attempt) -> bytes:
                    return encode_payload([
                        job("lint", attempt=2),
                        job("image", attempt=att),
                    ])

                ok, detail, clock = self._wait(fetcher, attempt=2, deadline=2.0)
                self.assertFalse(ok)
                self.assertEqual(clock.sleeps, [1.0, 1.0])
                self.assertIn("timed out", detail)

    def test_new_unknown_gate_job_is_required_automatically(self) -> None:
        def fetcher(_url: str) -> bytes:
            return encode_payload([
                job("check", status="in_progress", conclusion=None),
                job("lint"),
                job("image"),
                job("new-gate", conclusion="failure"),
            ])

        ok, detail, clock = self._wait(fetcher)
        self.assertFalse(ok)
        self.assertEqual(clock.sleeps, [])
        self.assertIn("new-gate", detail)

    def test_every_non_success_conclusion_fails_at_once(self) -> None:
        for conclusion in ("failure", "cancelled", "skipped", "timed_out", "neutral", None, "mystery"):
            with self.subTest(conclusion=conclusion):
                def fetcher(_url: str, bad: object = conclusion) -> bytes:
                    return encode_payload([
                        job("check", status="in_progress", conclusion=None),
                        job("lint", conclusion=bad),
                        job("image", status="in_progress", conclusion=None),
                    ])

                ok, detail, clock = self._wait(fetcher)
                self.assertFalse(ok)
                self.assertEqual(clock.sleeps, [], f"expected immediate failure for {conclusion!r}")
                self.assertIn("lint", detail)

    def test_duplicate_job_names_are_judged_individually(self) -> None:
        def dup_fail(_url: str) -> bytes:
            return encode_payload([
                job("lint", conclusion="success"),
                job("lint", conclusion="failure"),
                job("image"),
            ])

        ok, detail, clock = self._wait(dup_fail)
        self.assertFalse(ok)
        self.assertEqual(clock.sleeps, [])
        self.assertIn("lint", detail)

        def dup_pending(_url: str) -> bytes:
            return encode_payload([
                job("lint", conclusion="success"),
                job("lint", status="in_progress", conclusion=None),
                job("image"),
            ])

        ok2, detail2, clock2 = self._wait(dup_pending, deadline=2.0)
        self.assertFalse(ok2)
        self.assertEqual(clock2.sleeps, [1.0, 1.0])
        self.assertIn("waiting for job(s)", detail2)

    def test_missing_required_job_retries_and_fails_at_deadline(self) -> None:
        all_req = ("lint", "image")
        for missing in all_req:
            with self.subTest(missing=missing):
                present = [job(n) for n in all_req if n != missing]

                def fetcher(_url: str, items: list[dict[str, object]] = present) -> bytes:
                    return encode_payload([job("check", status="in_progress", conclusion=None), *items])

                ok, detail, clock = self._wait(fetcher, deadline=2.0)
                self.assertFalse(ok)
                self.assertEqual(clock.sleeps, [1.0, 1.0])
                self.assertIn(missing, detail)

    def test_missing_or_invalid_total_count_and_truncated_listing_retry_then_fail(self) -> None:
        for bad_total in (_OMIT, "2", None, -1, True):
            with self.subTest(bad_total=bad_total):
                def fetcher(_url: str, total: object = bad_total) -> bytes:
                    return encode_payload([job("lint"), job("image")], total_count=total)

                ok, detail, clock = self._wait(fetcher, deadline=2.0)
                self.assertFalse(ok)
                self.assertEqual(clock.sleeps, [1.0, 1.0])
                self.assertIn("total_count", detail)

        def truncated(url: str) -> bytes:
            if url.endswith("&page=1"):
                return encode_payload([job("lint"), job("image")], total_count=3)
            return encode_payload([], total_count=3)

        ok2, detail2, clock2 = self._wait(truncated, deadline=2.0)
        self.assertFalse(ok2)
        self.assertEqual(clock2.sleeps, [1.0, 1.0])
        self.assertIn("incomplete job listing", detail2)

    def test_api_error_and_bad_json_retry_then_succeed_or_timeout(self) -> None:
        seq: list[object] = [
            wait_ci_jobs.ApiError("HTTP 404"),
            b"not-json",
            b'{"wrong": 1}',
            encode_payload([job("lint"), job("image")]),
        ]
        idx = 0

        def flaky(_url: str) -> bytes:
            nonlocal idx
            item = seq[idx]
            idx += 1
            if isinstance(item, Exception):
                raise item
            return item

        ok, detail, clock = self._wait(flaky, deadline=10.0)
        self.assertTrue(ok, detail)
        self.assertEqual(clock.sleeps, [1.0, 1.0, 1.0])

        ok2, detail2, clock2 = self._wait(lambda _url: b"{bad", deadline=2.0)
        self.assertFalse(ok2)
        self.assertEqual(clock2.sleeps, [1.0, 1.0])
        self.assertIn("invalid JSON", detail2)

    def test_pagination_does_not_hide_jobs_on_later_pages(self) -> None:
        def fetcher(url: str) -> bytes:
            if url.endswith("&page=1"):
                return encode_payload([job("lint")], total_count=3)
            if url.endswith("&page=2"):
                return encode_payload([job("image"), job("hidden-on-page-2", conclusion="failure")], total_count=3)
            raise AssertionError(f"unexpected URL: {url}")

        ok, detail, clock = self._wait(fetcher)
        self.assertFalse(ok)
        self.assertEqual(clock.sleeps, [])
        self.assertIn("hidden-on-page-2", detail)

    def test_polls_every_1s_for_45s_then_every_5s(self) -> None:
        def pending(_url: str) -> bytes:
            return encode_payload([
                job("lint", status="in_progress", conclusion=None),
                job("image"),
            ])

        ok, detail, clock = self._wait(pending, deadline=60.0)
        self.assertFalse(ok)
        self.assertIn("timed out after 60s", detail)
        self.assertEqual(clock.sleeps, [1.0] * 45 + [5.0] * 3)

    def test_ci_workflow_jobs_match_waiter_lists_and_have_no_needs(self) -> None:
        ci_text = (REPO_ROOT / ".github" / "workflows" / "ci.yml").read_text(encoding="utf-8")
        jobs = parse_workflow_jobs(ci_text)

        self.assertTrue(wait_ci_jobs.REQUIRED_JOBS.isdisjoint(wait_ci_jobs.EXEMPT_JOBS))
        self.assertEqual(
            set(jobs),
            wait_ci_jobs.REQUIRED_JOBS | wait_ci_jobs.EXEMPT_JOBS,
            "every job in ci.yml must be in REQUIRED_JOBS or EXEMPT_JOBS",
        )
        gate_jobs = wait_ci_jobs.REQUIRED_JOBS | {"check"}
        for name in sorted(gate_jobs):
            self.assertFalse(
                jobs[name]["has_needs"],
                f"gate job '{name}' must not declare `needs` (waiter could miss unscheduled jobs)",
            )

        sample = "jobs:\n  lint:\n    needs: [image]\n    runs-on: ubuntu-latest\n  extra:\n    runs-on: ubuntu-latest\n"
        parsed = parse_workflow_jobs(sample)
        self.assertEqual(set(parsed), {"lint", "extra"})
        self.assertTrue(parsed["lint"]["has_needs"])
        self.assertFalse(parsed["extra"]["has_needs"])

    def test_http_fetcher_wraps_incomplete_read_and_transport_errors(self) -> None:
        fetcher = wait_ci_jobs.make_http_fetcher("test-token")

        class FakeResponse:
            def __init__(self, body: bytes | Exception) -> None:
                self._body = body

            def __enter__(self) -> FakeResponse:
                return self

            def __exit__(self, *_exc: object) -> None:
                return None

            def read(self) -> bytes:
                if isinstance(self._body, Exception):
                    raise self._body
                return self._body

        # Happy path passes auth headers and returns response bytes.
        seen_req: list[tuple[urllib.request.Request, float]] = []

        def ok_urlopen(req: urllib.request.Request, *, timeout: float) -> FakeResponse:
            seen_req.append((req, timeout))
            return FakeResponse(b'{"total_count": 0, "jobs": []}')

        with mock.patch("urllib.request.urlopen", side_effect=ok_urlopen):
            data = fetcher("https://api.github.test/jobs")
        self.assertEqual(data, b'{"total_count": 0, "jobs": []}')
        req_obj, timeout_val = seen_req[0]
        self.assertEqual(req_obj.get_header("Authorization"), "Bearer test-token")
        self.assertEqual(timeout_val, wait_ci_jobs.REQUEST_TIMEOUT_SECONDS)

        # IncompleteRead during resp.read() raises ApiError and retries cleanly in wait_for_jobs.
        responses = [
            FakeResponse(http.client.IncompleteRead(b"partial")),
            FakeResponse(encode_payload([job("lint"), job("image")])),
        ]
        with mock.patch("urllib.request.urlopen", side_effect=responses):
            ok, detail, clock = self._wait(fetcher, deadline=10.0)
        self.assertTrue(ok, detail)
        self.assertEqual(clock.sleeps, [1.0])

        # Other HTTPException / URLError / TimeoutError / OSError failures become ApiError.
        for exc in (
            http.client.IncompleteRead(b""),
            http.client.RemoteDisconnected("closed"),
            urllib.error.URLError("dns failure"),
            TimeoutError("timed out"),
            OSError("connection reset"),
        ):
            with self.subTest(exc=type(exc).__name__):
                with mock.patch("urllib.request.urlopen", side_effect=exc):
                    with self.assertRaises(wait_ci_jobs.ApiError):
                        fetcher("https://api.github.test/jobs")


if __name__ == "__main__":
    unittest.main()
