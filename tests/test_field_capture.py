import asyncio
import json
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "custom_components/magicscoop"))
from field_capture import FieldCapture, snapshot


class CaptureTests(unittest.IsolatedAsyncioTestCase):
    def test_redaction(self):
        fields, _ = snapshot({"DNO": 34567, "Token": "raw", "email": "test",
                              "SETTINGS": {"IR": 1, "unknown": "private", "other": 123456},
                              "DC": 55, "Flags": [False, 0]})
        self.assertEqual(fields, {"DC": ["int", 55], "SETTINGS.IR": ["int", 1],
                                  "SETTINGS.unknown": ["str"], "SETTINGS.other": ["int"],
                                  "Flags[0]": ["bool", False], "Flags[1]": ["int", 0]})

    async def test_sessions(self):
        with TemporaryDirectory() as root:
            directory = Path(root) / ".magicscoop-capture"
            self.assertIsNone(FieldCapture.open(root))
            directory.mkdir()
            (directory / "armed").touch()
            capture = FieldCapture.open(root)
            self.assertEqual(capture.deadline, FieldCapture.open(root).deadline)
            cmd = "MS_GET_DIAGNOSE"
            capture.observe(self, [55, 66], 55, "LOGIN", {"DC": 11})
            capture.observe(self, [55, 66], 77, cmd, {"DC": 12})
            for unit, value in [(55, 4), (66, 5), (55, 7)]:
                capture.observe(self, [55, 66], unit, cmd, {"Other": value})
            capture.deadline = 0
            capture.observe(self, [55, 66], 55, cmd, {})
            await self.task
            rows = [json.loads(line) for line in capture.path.read_text().splitlines()]
            self.assertEqual([r["unit"] for r in rows], [1, 2, 1])
            self.assertEqual([r["changed"] for r in rows], [[], [], ["Other"]])

    def async_create_task(self, coro):
        self.task = asyncio.create_task(coro)

    async_add_executor_job = staticmethod(asyncio.to_thread)
