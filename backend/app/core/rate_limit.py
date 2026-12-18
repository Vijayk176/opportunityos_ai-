"""Login throttling: slows down password guessing (brute force).

After MAX_FAILURES wrong passwords for the same email from the same IP address within WINDOW_SECONDS, further
login attempts for that pair are refused with HTTP 429 until the oldest failure is older than the window.
A successful login clears the counter.

Kept in memory (no Redis, no paid service). Limits: the counter resets when the API restarts, and with several
API processes each process counts separately. That is acceptable for this single-process local project and is
documented in docs/12.
"""
import threading
import time
from collections import deque

MAX_FAILURES = 5
WINDOW_SECONDS = 15 * 60


class LoginThrottle:
    def __init__(self, max_failures: int = MAX_FAILURES, window_seconds: int = WINDOW_SECONDS) -> None:
        self.max_failures = max_failures
        self.window = window_seconds
        self._failures: dict[tuple[str, str], deque[float]] = {}
        self._lock = threading.Lock()  # FastAPI runs sync endpoints in a thread pool

    def _recent(self, key: tuple[str, str], now: float) -> deque[float]:
        q = self._failures.setdefault(key, deque())
        while q and now - q[0] >= self.window:
            q.popleft()
        return q

    def retry_after(self, email: str, ip: str) -> int:
        """Seconds until this email+IP may try again (0 = allowed now)."""
        key, now = (email.strip().lower(), ip), time.monotonic()
        with self._lock:
            q = self._recent(key, now)
            if len(q) < self.max_failures:
                return 0
            return max(1, int(self.window - (now - q[0])) + 1)

    def record_failure(self, email: str, ip: str) -> None:
        key, now = (email.strip().lower(), ip), time.monotonic()
        with self._lock:
            self._recent(key, now).append(now)

    def reset(self, email: str | None = None, ip: str | None = None) -> None:
        with self._lock:
            if email is None:
                self._failures.clear()
            else:
                self._failures.pop((email.strip().lower(), ip or ""), None)


login_throttle = LoginThrottle()
