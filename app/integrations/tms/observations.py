"""Bounded, process-local observations. Never retain URLs, keys or bodies."""

from collections import deque
from time import monotonic


class RecentTraffic:
    def __init__(self) -> None:
        self._requests: deque[tuple[float, int]] = deque(maxlen=500)

    def record(self, status: int) -> None:
        self._requests.append((monotonic(), status))

    def snapshot(self) -> dict[str, int]:
        cutoff = monotonic() - 900
        while self._requests and self._requests[0][0] < cutoff:
            self._requests.popleft()
        codes = [code for _, code in self._requests]
        return {
            "requests": len(codes),
            "limited": codes.count(429),
            "failures": sum(code in (0, 408) or code >= 500 for code in codes),
        }


traffic = RecentTraffic()
