"""Unit tests for `scripts/wait_ci_jobs.py` (no real sleeping or network)."""

from __future__ import annotations

import json
from pathlib import Path
import sys
import unittest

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


def encode_payload(jobs: list[dict[str, object]], *, total_count: int | None = None) -> bytes:
    body = {
        "total_count": len(jobs) if total_count is None else total_count,
        "jobs": jobs,
    }
    return json.dumps(body).encode("utf-8")


def job(name: str, status: str = "completed", conclusion: object = "success", *, attempt: int = 1, job_id: int = 1) -> dict[str, object]:
    return {"id": job_id, "name": name, "status": status, "conclusion": conclusion, "run_attempt": attempt}


class WaitCiJobsTests(unittest.TestCase):
    def _wait(self, fetcher, *, attempt: int = 1, deadline: float = 10.0, interval: float = 1.0) -> tuple[bool, str, FakeClock]:
        fake = FakeClock()
        ok, detail = wait_ci_jobs.wait_for_jobs(
            api_url="https://api.github.test",
            repo="BiscuitBin/pachinko",
            run_id="42",
            current_attempt=attempt,
            fetch=fetcher,
            interval=interval,
            deadline=deadline,
            clock=fake.clock,
            sleep=fake.sleep,
        )
        return ok, detail, fake

    def test_succeeds_after_polling_and_ignores_check_and_semver(self) -> None:
        responses = [
            encode_payload([
                job("check", status="in_progress", conclusion=None),
                job("semver", status="completed", conclusion="failure"),
                job("lint", status="in_progress", conclusion=None),
                job("image", status="completed", conclusion="success"),
            ]),
            encode_payload([
                job("check", status="in_progress", conclusion=None),
                job("semver", status="completed", conclusion="failure"),
                job("lint", status="completed", conclusion="success"),
                job("image", status="completed", conclusion="success"),
            ]),
        ]
        calls = 0

        def fetcher(_url: str) -> tuple[bytes, str | None]:
            nonlocal calls
            body = responses[min(calls, len(responses) - 1)]
            calls += 1
            return body, None

        ok, detail, clock = self._wait(fetcher)
        self.assertTrue(ok, detail)
        self.assertEqual(calls, 2)
        self.assertEqual(clock.sleeps, [1.0])
        self.assertIn("image=success", detail)
        self.assertIn("lint=success", detail)

    def test_new_unknown_gate_job_is_required_automatically(self) -> None:
        def fetcher(_url: str) -> tuple[bytes, str | None]:
            return encode_payload([
                job("check", status="in_progress", conclusion=None),
                job("lint"),
                job("image"),
                job("new-gate", status="completed", conclusion="failure"),
            ]), None

        ok, detail, clock = self._wait(fetcher)
        self.assertFalse(ok)
        self.assertEqual(clock.sleeps, [])
        self.assertIn("new-gate", detail)

    def test_every_non_success_conclusion_fails_at_once(self) -> None:
        for conclusion in ("failure", "cancelled", "skipped", "timed_out", "neutral", None, "mystery"):
            with self.subTest(conclusion=conclusion):
                def fetcher(_url: str, bad: object = conclusion) -> tuple[bytes, str | None]:
                    return encode_payload([
                        job("check", status="in_progress", conclusion=None),
                        job("lint", status="completed", conclusion=bad),
                        job("image", status="in_progress", conclusion=None),
                    ]), None

                ok, detail, clock = self._wait(fetcher)
                self.assertFalse(ok)
                self.assertEqual(clock.sleeps, [], f"expected immediate failure for {conclusion!r}")
                self.assertIn("lint", detail)

    def test_missing_required_job_retries_and_fails_at_deadline(self) -> None:
        for present in ("lint", "image"):
            missing = "image" if present == "lint" else "lint"
            with self.subTest(missing=missing):
                def fetcher(_url: str, keep: str = present) -> tuple[bytes, str | None]:
                    return encode_payload([job("check", status="in_progress", conclusion=None), job(keep)]), None

                ok, detail, clock = self._wait(fetcher, deadline=3.0)
                self.assertFalse(ok)
                self.assertEqual(len(clock.sleeps), 3)
                self.assertIn("timed out", detail)
                self.assertIn(missing, detail)

    def test_api_error_and_bad_json_retry_then_succeed_or_timeout(self) -> None:
        seq: list[object] = [
            wait_ci_jobs.ApiError("HTTP 502"),
            b"not-json",
            b'{"wrong": 1}',
            encode_payload([job("lint"), job("image")]),
        ]
        idx = 0

        def flaky_then_ok(_url: str) -> tuple[bytes, str | None]:
            nonlocal idx
            item = seq[idx]
            idx += 1
            if isinstance(item, Exception):
                raise item
            return item, None

        ok, detail, clock = self._wait(flaky_then_ok, deadline=10.0)
        self.assertTrue(ok, detail)
        self.assertEqual(clock.sleeps, [1.0, 1.0, 1.0])

        def always_bad(_url: str) -> tuple[bytes, str | None]:
            return b"{bad", None

        ok2, detail2, clock2 = self._wait(always_bad, deadline=2.0)
        self.assertFalse(ok2)
        self.assertEqual(len(clock2.sleeps), 2)
        self.assertIn("invalid JSON", detail2)

    def test_pagination_does_not_hide_jobs_on_later_pages(self) -> None:
        page1_url = "https://api.github.test/repos/BiscuitBin/pachinko/actions/runs/42/jobs?filter=latest&per_page=100&page=1"
        page2_url = "https://api.github.test/repos/BiscuitBin/pachinko/actions/runs/42/jobs?filter=latest&per_page=100&page=2"

        def fetcher(url: str) -> tuple[bytes, str | None]:
            if url == page1_url:
                return (
                    encode_payload([job("check", status="in_progress", conclusion=None), job("lint")], total_count=4),
                    f'<{page2_url}>; rel="next"',
                )
            if url == page2_url:
                return (
                    encode_payload([job("image"), job("hidden-on-page-2", conclusion="failure")], total_count=4),
                    None,
                )
            raise AssertionError(f"unexpected URL: {url}")

        ok, detail, clock = self._wait(fetcher)
        self.assertFalse(ok)
        self.assertEqual(clock.sleeps, [])
        self.assertIn("hidden-on-page-2", detail)

        # Also test pagination driven by total_count when Link header is absent.
        def fetcher_no_link(url: str) -> tuple[bytes, str | None]:
            if url == page1_url:
                return encode_payload([job("lint")], total_count=2), None
            if url == page2_url:
                return encode_payload([job("image")], total_count=2), None
            raise AssertionError(f"unexpected URL: {url}")

        ok2, detail2, _ = self._wait(fetcher_no_link)
        self.assertTrue(ok2, detail2)

    def test_rerun_failed_jobs_accepts_carried_over_success_and_waits_on_stale_failure(self) -> None:
        # Attempt 2: image carried over as success from attempt 1; lint briefly still shows
        # attempt 1's failure before attempt 2's lint completes with success.
        polls = [
            encode_payload([
                job("check", status="in_progress", conclusion=None, attempt=2),
                job("image", status="completed", conclusion="success", attempt=1),
                job("lint", status="completed", conclusion="failure", attempt=1),
            ]),
            encode_payload([
                job("check", status="in_progress", conclusion=None, attempt=2),
                job("image", status="completed", conclusion="success", attempt=1),
                job("lint", status="completed", conclusion="success", attempt=2),
            ]),
        ]
        idx = 0

        def fetcher(_url: str) -> tuple[bytes, str | None]:
            nonlocal idx
            body = polls[min(idx, len(polls) - 1)]
            idx += 1
            return body, None

        ok, detail, clock = self._wait(fetcher, attempt=2, deadline=5.0)
        self.assertTrue(ok, detail)
        self.assertEqual(clock.sleeps, [1.0])

        # If attempt 1's failure never gets replaced by attempt 2, it must fail closed at deadline.
        def stuck_stale(_url: str) -> tuple[bytes, str | None]:
            return polls[0], None

        ok2, detail2, _ = self._wait(stuck_stale, attempt=2, deadline=2.0)
        self.assertFalse(ok2)
        self.assertIn("timed out", detail2)
        self.assertIn("attempt 1", detail2)


if __name__ == "__main__":
    unittest.main()
