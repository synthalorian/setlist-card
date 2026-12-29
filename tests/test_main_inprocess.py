import contextlib
import importlib.machinery
import importlib.util
import io
import json
import tempfile
import unittest
from pathlib import Path

SCRIPT = Path(__file__).resolve().parents[1] / "setlist-card"


def load_card_module():
    loader = importlib.machinery.SourceFileLoader("setlist_card_inprocess", str(SCRIPT))
    spec = importlib.util.spec_from_loader(loader.name, loader)
    module = importlib.util.module_from_spec(spec)
    loader.exec_module(module)
    return module


CARD = load_card_module()


class MainInProcessTest(unittest.TestCase):
    def call_main(self, argv):
        stdout = io.StringIO()
        stderr = io.StringIO()
        with contextlib.redirect_stdout(stdout), contextlib.redirect_stderr(stderr):
            result = CARD.main(argv)
        return result, stdout.getvalue(), stderr.getvalue()

    def test_explicit_argv_stringio_stream_handles_utf8_and_surrogates(self):
        cases = [
            (
                {"title": "Café ☕", "key": "G", "bpm": 120, "capo": 0, "notes": "déjà vu 🎹"},
                "01 "
                + "Café ☕"
                + (" " * 26)
                + "G    "
                + " 120 "
                + (" " * 27)
                + "\n  déjà vu 🎹\n",
            ),
            (
                {"title": "Bad\uD800Title", "key": "A", "bpm": 99, "capo": 4, "notes": "ok\uDC00!"},
                "01 "
                + "Bad?Title"
                + (" " * 23)
                + "A    "
                + "  99 "
                + "capo 4"
                + (" " * 21)
                + "\n  ok?!\n",
            ),
        ]
        with tempfile.TemporaryDirectory() as tmpdir:
            for index, (song, expected) in enumerate(cases):
                with self.subTest(index=index):
                    path = Path(tmpdir) / f"song_{index}.json"
                    path.write_bytes(json.dumps([song]).encode("utf-8"))
                    rc, out, err = self.call_main(["--", str(path)])
                    self.assertIs(type(rc), int)
                    self.assertEqual(rc, 0)
                    self.assertEqual(err, "")
                    self.assertEqual(out, expected)

    def test_input_errors_return_two_without_raising_system_exit(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            root = Path(tmpdir)
            missing = root / "missing.json"
            broken = root / "broken.json"
            broken.write_bytes(b"[{")
            scalar = root / "scalar.json"
            scalar.write_bytes(b"123")

            rc, out, err = self.call_main([str(missing)])
            self.assertIs(type(rc), int)
            self.assertEqual(rc, 2)
            self.assertEqual(out, "")
            self.assertEqual(err, f"setlist-card: file not found: {missing}\n")

            for path in (broken, scalar):
                with self.subTest(path=path.name):
                    rc, out, err = self.call_main([str(path)])
                    self.assertIs(type(rc), int)
                    self.assertEqual(rc, 2)
                    self.assertEqual(out, "")
                    self.assertTrue(err.startswith("setlist-card: "), err)
                    self.assertTrue(err.endswith("\n"), err)
                    self.assertNotIn("Traceback", err)

    def test_usage_errors_return_two_with_exact_message(self):
        for argv in ([], ["one.json", "two.json"], ["--"], ["--", "a.json", "b.json"]):
            with self.subTest(argv=argv):
                rc, out, err = self.call_main(argv)
                self.assertIs(type(rc), int)
                self.assertEqual(rc, 2)
                self.assertEqual(out, "")
                self.assertEqual(err, "usage: setlist-card songs.json\n")


if __name__ == "__main__":
    unittest.main()
