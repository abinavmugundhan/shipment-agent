from __future__ import annotations

from collections import defaultdict, deque
from statistics import mean
from threading import Lock


class MetricsRegistry:
    def __init__(self) -> None:
        self._lock = Lock()
        self._counters: dict[str, float] = defaultdict(float)
        self._gauges: dict[str, float] = defaultdict(float)
        self._histograms: dict[str, deque[float]] = defaultdict(lambda: deque(maxlen=200))

    def increment(self, name: str, amount: float = 1.0) -> None:
        with self._lock:
            self._counters[name] += amount

    def set_gauge(self, name: str, value: float) -> None:
        with self._lock:
            self._gauges[name] = value

    def observe(self, name: str, value: float) -> None:
        with self._lock:
            self._histograms[name].append(value)

    def snapshot(self) -> dict:
        with self._lock:
            return {
                "counters": dict(self._counters),
                "gauges": dict(self._gauges),
                "histograms": {
                    name: {
                        "count": len(values),
                        "avg": round(mean(values), 4) if values else 0.0,
                        "max": round(max(values), 4) if values else 0.0,
                    }
                    for name, values in self._histograms.items()
                },
            }

    def render_prometheus(self) -> str:
        snapshot = self.snapshot()
        lines: list[str] = []
        for name, value in snapshot["counters"].items():
            lines.append(f"# TYPE {name} counter")
            lines.append(f"{name} {value}")
        for name, value in snapshot["gauges"].items():
            lines.append(f"# TYPE {name} gauge")
            lines.append(f"{name} {value}")
        for name, payload in snapshot["histograms"].items():
            lines.append(f"# TYPE {name}_avg gauge")
            lines.append(f"{name}_avg {payload['avg']}")
            lines.append(f"# TYPE {name}_max gauge")
            lines.append(f"{name}_max {payload['max']}")
            lines.append(f"# TYPE {name}_count counter")
            lines.append(f"{name}_count {payload['count']}")
        return "\n".join(lines) + ("\n" if lines else "")


metrics = MetricsRegistry()
