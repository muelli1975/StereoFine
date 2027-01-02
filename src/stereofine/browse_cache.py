"""Memory policy for cached images and the shared navigation history."""
from __future__ import annotations

import os
from pathlib import Path
import sys
from threading import Lock


def free_physical_bytes():
    if sys.platform == 'win32':
        import ctypes

        class MemoryStatus(ctypes.Structure):
            _fields_ = [('size', ctypes.c_uint32), ('load', ctypes.c_uint32),
                        ('total', ctypes.c_uint64), ('available', ctypes.c_uint64),
                        ('other', ctypes.c_uint64 * 5)]

        status = MemoryStatus()
        status.size = ctypes.sizeof(status)
        return status.available if ctypes.windll.kernel32.GlobalMemoryStatusEx(ctypes.byref(status)) else None
    try:
        return os.sysconf('SC_AVPHYS_PAGES') * os.sysconf('SC_PAGE_SIZE')
    except (AttributeError, OSError, ValueError):
        return None


def _available_bytes():
    if sys.platform.startswith('linux'):
        try:
            for line in Path('/proc/meminfo').read_text().splitlines():
                if line.startswith('MemAvailable:'):
                    return int(line.split()[1]) * 1024
        except (OSError, ValueError, IndexError):
            pass
    if sys.platform == 'darwin':
        import ctypes
        try:
            # Mach VM statistics report free and inactive pages separately.
            lib = ctypes.CDLL(None)
            host = lib.mach_host_self()
            try:
                stats = (ctypes.c_uint32 * 64)()
                count = ctypes.c_uint32(len(stats))
                host_vm_info64 = 4
                status = lib.host_statistics64(host, host_vm_info64, stats, ctypes.byref(count))
                if status == 0 and count.value >= 3:
                    free_pages, _, inactive_pages = stats[:3]
                    return (free_pages + inactive_pages) * os.sysconf('SC_PAGE_SIZE')
            finally:
                task = ctypes.c_uint32.in_dll(lib, 'mach_task_self_')
                lib.mach_port_deallocate(task, host)
        except (OSError, AttributeError, ValueError):
            pass
    return free_physical_bytes()


def image_cache_budget():
    """Limit retained pixels, independently for navigation and aligned images."""
    available = _available_bytes()
    if available is None or available < 0:
        return 320 * 1024**2
    return min(available // 10, 1024**3)


class BrowseCache:
    """The UI holds the history. The single preload worker charges completed futures."""

    def __init__(self):
        self._lock = Lock()
        self._history = {}
        self._generation = 0
        self.clear()

    def clear(self):
        with self._lock:
            self._history.clear()
            self._generation += 1
            self.budget = self._reserved = 0
            self._priority = ()

    def pop(self, source):
        with self._lock:
            return self._history.pop(source, None)

    def plan(self, budget, previous, neighbors):
        with self._lock:
            self._generation += 1
            self.budget = budget
            self._reserved = 0
            order = list(neighbors)
            if previous:
                source, entry = previous
                self._history.pop(source, None)
                self._history[source] = entry
                order.insert(1, source)
            self._priority = tuple(dict.fromkeys(order))
            self._trim()
            return self._generation, tuple(s for s in neighbors if s not in self._history)

    def _trim(self):
        remaining = self.budget - self._reserved
        for key in dict.fromkeys((*self._priority, *reversed(self._history))):
            if key not in self._history:
                continue
            size, decoded, fitted = self._history[key]
            if size > remaining and fitted is not None:
                # The last pair can still avoid disk I/O if only its pixels fit.
                loaded, _stamp = decoded
                size = loaded.left.nbytes + loaded.right.nbytes
                self._history[key] = (size, decoded, None)
            if size > remaining:
                del self._history[key]
            else:
                remaining -= size

    def allowance(self, generation, source):
        with self._lock:
            if generation != self._generation:
                return 0
            higher = self._priority[:self._priority.index(source)]
            return self.budget - self._reserved - sum(
                self._history[key][0] for key in higher if key in self._history)

    def reserve(self, generation, size):
        with self._lock:
            if generation == self._generation:
                self._reserved += size
                self._trim()

    @property
    def retained_bytes(self):
        with self._lock:
            return self._reserved + sum(entry[0] for entry in self._history.values())
