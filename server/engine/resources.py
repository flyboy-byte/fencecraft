"""Admission and recovery headroom for the sandbox worker."""
from dataclasses import dataclass
from pathlib import Path
import shutil
import time

MIB = 1024 * 1024
SAMPLE_S = 5
RECOVERY_S = 15
HARD_RESERVE_MIB = 32
CGROUP_ROOT = Path("/sys/fs/cgroup")


@dataclass(frozen=True)
class Capacity:
    free_mib: int
    available_mib: int | None
    cgroup_mib: int | None
    high_mib: int | None
    cgroup_headroom_mib: int | None = None


def counter(path: Path) -> int | None:
    try:
        return int(path.read_text().strip())
    except (OSError, ValueError):
        return None  # "max" or unsupported on this host


def cgroup_memory(group: str, root: Path = CGROUP_ROOT) -> tuple[int | None, int | None, int | None]:
    """Report leaf usage and the tightest headroom across its cgroup v2 ancestors."""
    leaf = root / group.lstrip("/")
    leaf_current = leaf_high = None
    limits = []
    for directory in (leaf, *leaf.parents):
        current = counter(directory / "memory.current")
        high = counter(directory / "memory.high") if current is not None else None
        if directory == leaf:
            leaf_current, leaf_high = current, high
        if current is not None:
            hard = counter(directory / "memory.max")
            if high is not None:
                limits.append(high - current)
            if hard is not None:
                limits.append(hard - current - HARD_RESERVE_MIB * MIB)
        if directory == root:
            break

    def mib(value):
        return value // MIB if value is not None else None

    # Preserve the sign: a positive sub-MiB margin is still above the threshold.
    headroom = min(limits, default=None)
    if headroom is not None and 0 < headroom < MIB:
        headroom = MIB
    return mib(leaf_current), mib(leaf_high), mib(headroom)


def sample(path: Path) -> Capacity:
    # The run directory may not exist until the first sandbox starts.
    while not path.exists():
        path = path.parent
    free = shutil.disk_usage(path).free // MIB
    available = current = high = headroom = None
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
        current, high, headroom = cgroup_memory(group)
    except (OSError, StopIteration):
        pass
    return Capacity(free, available, current, high, headroom)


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
                  or (r.cgroup_headroom_mib is not None and r.cgroup_headroom_mib <= 0)):
                pressure = "low_memory"
        if pressure:
            self.reason = pressure
            self.resume_after = now + RECOVERY_S
        elif now >= self.resume_after:
            self.reason = None
        return self.reason
