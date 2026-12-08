"""Nonblocking CPU and memory samples for the local Monitor."""

import time

import psutil


class ProcessMetrics:
    def __init__(self):
        self.samples = {}

    def sample(self, pid, started):
        if not pid:
            return "-", "-"
        try:
            process = psutil.Process(pid)
            identity = (pid, started, process.create_time())
            with process.oneshot():
                times = process.cpu_times()
                cpu_seconds = times.user + times.system
                memory = process.memory_info().rss
        except psutil.Error:
            return "-", "-"

        now = time.monotonic()
        previous = self.samples.get(identity)
        self.samples[identity] = (now, cpu_seconds)
        cpu = "-"
        if previous and now > previous[0]:
            cpu = f"{max(0, (cpu_seconds - previous[1]) / (now - previous[0])):.1%}"
        return cpu, f"{memory / (1024 * 1024):.1f} MB"
