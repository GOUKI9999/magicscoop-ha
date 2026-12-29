"""Opt-in, local, time-limited field observations. No MQTT client access."""
from __future__ import annotations

import json
import logging
import math
import os
from pathlib import Path
import re
import secrets
import time

_LOGGER = logging.getLogger(__name__)
COMMANDS = {"MS_CURRENT_STATUS", "MS_GET_DIAGNOSE", "MS_GET_SETTINGS"}
MEASUREMENTS = {"DeviceStatus", "DeviceSubStatus", "LitterVolume", "ElapsedTime",
                "CleanTimes", "RSSI", "DC", "TOF_P", "ROTATE_A", "ROTATE_S"}
PRIVATE = re.compile(
    r"dno|serial|password|passwd|pwd|token|secret|account|email|phone|user|"
    r"ssid|macaddr|address|credential|auth|cookie|key|name|uuid|imei|"
    r"^(sn|id|mac|ip|cid|tid|uid|pin|code)$|(_id|_sn)$", re.I
)
LIMIT = 32 * 1024 * 1024
DURATION = 48 * 3600


def snapshot(payload):
    """Keep field paths; never write arbitrary strings or large unknown numbers."""
    fields = {}
    comparisons = {}

    def visit(value, path, depth):
        if len(fields) >= 256 or depth > 6:
            return
        if isinstance(value, dict):
            for key, child in list(value.items())[:128]:
                if (isinstance(key, str) and re.fullmatch(r"[A-Za-z_][A-Za-z_0-9]{0,47}", key)
                        and not PRIVATE.search(key) and not re.search(r"\d{5}", key)):
                    visit(child, f"{path}.{key}" if path else key, depth + 1)
        elif isinstance(value, list):
            for index, child in enumerate(value[:16]):
                visit(child, f"{path}[{index}]", depth + 1)
        else:
            kind = type(value).__name__
            comparisons[path] = (kind, hash(value))
            if type(value) is bool or (type(value) in (int, float)
                    and (value in (0, 1) or (path in MEASUREMENTS
                         and abs(value) <= 10**7 and math.isfinite(value)))):
                fields[path] = [kind, value]
            else:
                fields[path] = [kind]

    visit(payload, "", 0)
    return fields, comparisons


class FieldCapture:
    def __init__(self, directory, deadline):
        self.path = directory / ("fields-" + secrets.token_hex(8) + ".jsonl")
        self.deadline = deadline
        self.previous = {}
        self.pending = []
        self.busy = False
        self.size = 0

    @classmethod
    def open(cls, config):
        """Called off the event loop. Never renew the deadline on restart."""
        directory = Path(config) / ".magicscoop-capture"
        if not (directory / "armed").is_file():
            return None
        start = directory / "started"
        try:
            start.touch(mode=0o600, exist_ok=False)
        except FileExistsError:
            pass
        deadline = start.stat().st_mtime + DURATION
        return cls(directory, deadline) if time.time() < deadline else None

    def observe(self, hass, devices, dno, command, payload):
        now = time.time()
        if now >= self.deadline or command not in COMMANDS or dno not in devices:
            return
        if len(self.pending) >= 128:
            self.stop()
            return
        unit = sorted(devices).index(dno) + 1
        fields, current = snapshot(payload)
        key = (unit, command)
        old = self.previous.get(key, {})
        self.previous[key] = current
        row = dict(ts=now, unit=unit, cmd=command, fields=fields,
                   changed=sorted(k for k in current if k in old and current[k] != old[k]),
                   removed=sorted(old.keys() - current.keys()))
        line = (json.dumps(row, separators=(",", ":")) + "\n").encode()
        self.size += len(line)
        if self.size > LIMIT:
            self.stop()
            return
        self.pending.append(line)
        if not self.busy:
            self.busy = True
            hass.async_create_task(self.flush(hass))

    def stop(self):
        self.deadline = 0
        _LOGGER.warning("MagicScoop field capture stopped: limit or capture error")

    def append(self, batch):
        flags = os.O_APPEND | os.O_CREAT | os.O_WRONLY | getattr(os, "O_NOFOLLOW", 0)
        fd = os.open(self.path, flags, 0o600)
        with os.fdopen(fd, "ab") as output:
            output.writelines(batch)

    async def flush(self, hass):
        try:
            while self.pending:
                batch, self.pending = self.pending, []
                await hass.async_add_executor_job(self.append, batch)
        except Exception:
            self.stop()
        finally:
            self.busy = False
