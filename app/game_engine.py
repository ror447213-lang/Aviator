import math
import secrets
import time

ROUND_DURATION_SECONDS = 12
RESET_DELAY_SECONDS = 3


class AviatorEngine:
    def __init__(self):
        self.round_id = 1
        self.round_start = time.time()
        self.crash_multiplier = self._generate_crash_multiplier()
        self.crashed_at = None

    def _generate_crash_multiplier(self) -> float:
        # Heavy-tail style randomization similar to crash games.
        r = max(1e-9, secrets.SystemRandom().random())
        value = 0.99 / (1 - r)
        return round(min(max(value, 1.05), 50.0), 2)

    def _elapsed(self) -> float:
        return max(0.0, time.time() - self.round_start)

    def current_multiplier(self) -> float:
        # Exponential growth curve for smoother animation feel.
        elapsed = self._elapsed()
        return round(1 + (math.exp(elapsed / 6) - 1), 2)

    def _begin_next_round(self):
        self.round_id += 1
        self.round_start = time.time()
        self.crash_multiplier = self._generate_crash_multiplier()
        self.crashed_at = None

    def get_state(self) -> dict:
        multiplier = self.current_multiplier()
        if self.crashed_at is None and multiplier >= self.crash_multiplier:
            self.crashed_at = time.time()
            multiplier = self.crash_multiplier

        if self.crashed_at is not None:
            wait_left = RESET_DELAY_SECONDS - (time.time() - self.crashed_at)
            if wait_left <= 0:
                self._begin_next_round()
                multiplier = self.current_multiplier()
                return {
                    "round_id": self.round_id,
                    "multiplier": multiplier,
                    "crashed": False,
                    "crash_point": None,
                    "next_round_in": 0,
                }
            return {
                "round_id": self.round_id,
                "multiplier": self.crash_multiplier,
                "crashed": True,
                "crash_point": self.crash_multiplier,
                "next_round_in": round(wait_left, 2),
            }

        return {
            "round_id": self.round_id,
            "multiplier": multiplier,
            "crashed": False,
            "crash_point": None,
            "next_round_in": 0,
        }
