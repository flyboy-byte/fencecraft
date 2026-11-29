"""Admission and recovery headroom for the sandbox worker."""
from dataclasses import dataclass
from pathlib import Path
import shutil
import time

MIB = 1024 * 1024
SAMPLE_S = 5
RECOVERY_S = 15


@dataclass(frozen=True)
class Capacity:
    free_mib: int
    available_mib: int | None
    cgroup_mib: int | None
    high_mib: int | None


def sample(path: Path) -> Capacity:
    # The run directory may not exist until the first sandbox starts.
    while not path.exists():
        path = path.parent
    free = shutil.disk_usage(path).free // MIB
    available = current = high = None
    try:
        for line in Path("/proc/meminfo").read_text().splitlines():
            if line.startswith("MemAvailable:"):
                available = int(line.split()[1]) // 1024
                break
    except (OSError, ValueError):
        pass
    try:
        group = next(line.split(":", 2)[2] for line in Path("/proc/self/cgroup").read_text().splitlines()
                     if line.startswith("0::"))
        root = Path("/sys/fs/cgroup") / group.lstrip("/")
        current = int((root / "memory.current").read_text()) // MIB
        limit = (root / "memory.high").read_text().strip()
        high = int(limit) // MIB if limit != "max" else None
    except (OSError, ValueError, StopIteration):
        pass
    return Capacity(free, available, current, high)


class ResourceBudget:
    def __init__(self, runs: Path, *, min_disk_mib: int = 1024, min_memory_mib: int = 256, probe=sample):
        self.runs = runs
        self.min_disk = min_disk_mib
        self.min_memory = min_memory_mib
        self.probe = probe
        self.next_sample = 0.0
        self.resume_after = 0.0
        self.reason = None
        self.reading = None

    def check(self, now: float | None = None) -> str | None:
        now = time.monotonic() if now is None else now
        if now < self.next_sample:
            return self.reason
        self.next_sample = now + SAMPLE_S
        try:
            r = self.reading = self.probe(self.runs)
        except OSError:
            pressure = "storage_unavailable"
        else:
            pressure = None
            if r.free_mib < self.min_disk:
                pressure = "low_disk"
            elif ((r.available_mib is not None and r.available_mib < self.min_memory)
                  or (r.high_mib is not None and r.cgroup_mib >= r.high_mib)):
                pressure = "low_memory"
        if pressure:
            self.reason = pressure
            self.resume_after = now + RECOVERY_S
        elif now >= self.resume_after:
            self.reason = None
        return self.reason
