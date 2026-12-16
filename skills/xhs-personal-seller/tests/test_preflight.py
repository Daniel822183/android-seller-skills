"""Exercise the public CLI with isolated, synthetic fixtures."""

import json
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
import unittest

SCRIPT = Path(__file__).resolve().parents[1] / "scripts" / "preflight.py"
# Only the signature and distinct content matter to the checker.
SIGNATURE = b"\x89PNG\r\n\x1a\n"


def invoke(*args):
    return subprocess.run(
        [sys.executable, "-B", str(SCRIPT), *args],
        capture_output=True, text=True, encoding="utf-8", timeout=10,
    )


class PreflightTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.template = json.loads(invoke("--example").stdout)

    def setUp(self):
        temporary = TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.root = Path(temporary.name)
        self.listing = self.root / "listing.json"
        self.public = self.root / "public"
        self.public.mkdir()
        self.data = self.template.copy()
        for index, name in enumerate(self.data["images"]):
            (self.public / name).write_bytes(SIGNATURE + bytes([index]))

    def check(self, code, **changes):
        self.listing.write_text(
            json.dumps(dict(self.data, **changes), ensure_ascii=False), encoding="utf-8"
        )
        result = invoke(self.listing)
        self.assertEqual(result.returncode, code, result.stderr)
        return result.stdout + result.stderr

    def test_example_and_physical(self):
        self.check(0)
        self.check(0, title="字" * 20, price="0.01", delivery="physical", ai_generated=True)

    def test_unlimited_digital_quantity(self):
        self.check(0, delivery="digital", quantity="unlimited")
        self.check(0, delivery="digital", quantity=1)
        self.check(1, delivery="physical", quantity="unlimited")
        self.check(1, delivery="digital", quantity="Unlimited")

    def test_bad_fields(self):
        for field, values in {
            "title": ["字" * 21, "", "分\n行", None],
            "description": [False, "   "],
            "price": ["0", "0.00", "-1", "1.111", 6.9, "NaN", "1e2"],
            "quantity": [0, -1, True, "10", 1.5],
            "ai_generated": ["false"],
            "delivery": ["unknown"],
            "images": [[], [None], ["../01.png"], ["01.png", "01.png"]],
        }.items():
            for value in values:
                with self.subTest(field=field, value=value):
                    self.check(1, **{field: value})

    def test_sensitive_content_is_not_echoed(self):
        for value in ("https://example.invalid/demo", "提 取 码", "密\u200b码",
                      "微信号", "demo@example.invalid", "ｈｔｔｐｓ：／／示例"):
            output = self.check(1, description=value + "演示内容")
            self.assertNotIn("演示内容", output)
        self.assertNotIn("演示内容", self.check(1, private_field="演示内容"))

    def test_image_counts(self):
        for path in self.public.iterdir():
            path.unlink()
        names = []
        for i in range(10):
            names.append(f"preview-{i}.png")
            (self.public / names[-1]).write_bytes(SIGNATURE + bytes([i]))
            if len(names) in (1, 9, 10):
                self.check(1 if len(names) == 10 else 0, images=names)

    def test_extra_payload(self):
        (self.public / "paid.zip").write_bytes(b"private file")
        self.check(1)

    def test_missing_renamed_and_duplicate_images(self):
        first, second = (self.public / name for name in self.data["images"])
        first.unlink()
        self.check(1)
        first.write_bytes(b"not a png")
        self.check(1)
        first.write_bytes(second.read_bytes())
        self.check(1)

    def test_symlink(self):
        first = self.public / self.data["images"][0]
        hidden = self.root / "private.png"
        first.rename(hidden)
        try:
            first.symlink_to(hidden)
        except OSError:
            self.skipTest("Symlinks unavailable")
        self.check(1)

    def test_invalid_json_or_missing_file(self):
        self.assertEqual(invoke(self.listing).returncode, 2)
        for text in ('{"title":1,"title":2}', '{"title":'):
            self.listing.write_text(text, encoding="utf-8")
            self.assertEqual(invoke(self.listing).returncode, 2)


if __name__ == "__main__":
    unittest.main()
