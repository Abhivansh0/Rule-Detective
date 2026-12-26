import time

class GlobalBudget:

    def __init__(self):
        self.max_calls = 600
        self.calls_used = 0

        self.start_time = time.monotonic()
        self.max_duration = 30 * 60

    def can_call_llm(self):
        calls_available = self.calls_used < self.max_calls

        elapsed = time.monotonic() - self.start_time
        time_available = elapsed < self.max_duration

        return calls_available and time_available

    def record_call(self):
        if not self.can_call_llm():
            raise RuntimeError("Global budget exhausted")

        self.calls_used += 1

    def remaining_calls(self):
        return self.max_calls - self.calls_used

    def remaining_time(self):
        elapsed = time.monotonic() - self.start_time
        return max(0, self.max_duration - elapsed)