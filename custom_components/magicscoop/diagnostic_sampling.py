"""Bounded sampling for raw diagnostic signals, independent of status polling."""
from time import monotonic

FIELDS = ("HOME_S", "STOP_S", "COVER_S", "PIR_S")


def reading(payload, key, age):
    value = payload.get(key)
    if age <= 240 and type(value) is int and value in (0, 1):
        return value
    return None


class Sampling:
    def __init__(self):
        self.active_since = {}
        self.last_status = {}
        self.last_diag = {}
        self.blocked_until = 0
        self.last_request = {}
        self.faults = set()

    def update(self, unit, payload):
        now = monotonic()
        self.last_status[unit] = now
        fault = payload.get("DeviceSubStatus") in (5, 6, 7, 8)
        if fault:
            self.faults.add(unit)
        else:
            self.faults.discard(unit)
        if fault or payload.get("DeviceStatus") in (4, 7, 8, 9, 10):
            self.active_since.setdefault(unit, now)
        else:
            self.active_since.pop(unit, None)

    def due(self):
        now = monotonic()
        if now < self.blocked_until:
            return None
        for unit in sorted(self.active_since, key=lambda u: self.last_request.get(u, 0)):
            if now - self.last_status[unit] > 65 or now - self.active_since[unit] >= 600:
                continue
            last = max(self.last_request.get(unit, -100), self.last_diag.get(unit, -100))
            if now - last >= (5 if unit in self.faults else 10):
                self.last_request[unit] = now
                return unit
        return None
