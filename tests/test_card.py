import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / "setlist-card"
FIXTURE = Path(__file__).resolve().parent / "fixtures" / "two_songs.json"

# Columns are 1-based, as in SPEC.md. Spaces are written out so the card
# text cannot lose its padding.
SONG1_LINE1 = (
    "01 "
    "Neon Mercy on the Late Train Hom"
    "F#m7a"
    "  98 "
    + (" " * 27)
)
SONG1_LINE2 = (
    "  count the pickup then hold the chorus through the last turnaround and "
)
SONG2_LINE1 = (
    "02 "
    "City Nights"
    + (" " * 21)
    + "G    "
    " 120 "
    "capo 2"
    + (" " * 21)
)
SONG2_LINE2 = "  "

EXPECTED = (
    SONG1_LINE1
    + "\n"
    + SONG1_LINE2
    + "\n\n"
    + SONG2_LINE1
    + "\n"
    + SONG2_LINE2
    + "\n"
)


class SetlistCardTest(unittest.TestCase):
    def test_two_song_fixture_exact_text(self):
        self.assertEqual(len(SONG1_LINE1), 72)
        self.assertEqual(len(SONG2_LINE1), 72)
        self.assertLessEqual(len(SONG1_LINE2), 72)
        self.assertEqual(SONG2_LINE2, "  ")
        self.assertTrue(SONG1_LINE1[45:].strip() == "")
        self.assertTrue(SONG2_LINE1[45:].startswith("capo 2"))
        self.assertNotIn("Tonight", SONG1_LINE1)

        result = subprocess.run(
            [sys.executable, str(SCRIPT), str(FIXTURE)],
            check=False,
            capture_output=True,
            text=True,
            encoding="utf-8",
        )
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(result.stdout, EXPECTED)
        self.assertTrue(result.stdout.endswith("\n"))
        self.assertFalse(result.stdout.endswith("\n\n"))

    def _run(self, songs):
        """Write songs to a temp JSON file and run the script on it."""
        with tempfile.NamedTemporaryFile(
            "w", suffix=".json", encoding="utf-8", delete=False
        ) as handle:
            json.dump(songs, handle)
            path = handle.name
        try:
            return subprocess.run(
                [sys.executable, str(SCRIPT), path],
                check=False,
                capture_output=True,
                text=True,
                encoding="utf-8",
            )
        finally:
            os.unlink(path)

    def test_empty_array_renders_empty_string(self):
        result = self._run([])
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(result.stdout, "")

    def test_single_song_two_lines_no_blank_lines(self):
        song = {"title": "City Nights", "key": "G", "bpm": 120, "capo": 0, "notes": ""}
        result = self._run([song])
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(len(result.stdout.splitlines()), 2)
        self.assertNotIn("\n\n", result.stdout)
        self.assertTrue(result.stdout.endswith("\n"))
        self.assertFalse(result.stdout.endswith("\n\n"))

    def test_null_notes_renders_two_spaces(self):
        song = {"title": "City Nights", "key": "G", "bpm": 120, "capo": 0, "notes": None}
        result = self._run([song])
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(result.stdout.splitlines()[1], "  ")

    def test_bpm_truncated_to_four_characters(self):
        song = {"title": "City Nights", "key": "G", "bpm": 12345, "capo": 0, "notes": ""}
        result = self._run([song])
        self.assertEqual(result.returncode, 0, result.stderr)
        line1 = result.stdout.splitlines()[0]
        self.assertEqual(len(line1), 72)
        self.assertEqual(line1[40:44], "1234")

    def test_first_lines_seventy_two_for_varied_titles(self):
        songs = [
            {"title": "A", "key": "G", "bpm": 120, "capo": 0, "notes": ""},
            {"title": "B" * 32, "key": "G", "bpm": 120, "capo": 0, "notes": ""},
            {"title": "C" * 40, "key": "G", "bpm": 120, "capo": 0, "notes": ""},
        ]
        result = self._run(songs)
        self.assertEqual(result.returncode, 0, result.stderr)
        blocks = result.stdout.split("\n\n")
        self.assertEqual(len(blocks), 3)
        for block in blocks:
            self.assertEqual(len(block.splitlines()[0]), 72)

    def test_embedded_line_breaks_stay_on_two_card_lines(self):
        song = {
            "title": "City\nNights\r\nLive",
            "key": "G\n7",
            "bpm": 120,
            "capo": 0,
            "notes": "verse 1\r\nverse 2\u2028tag",
        }
        result = self._run([song])
        self.assertEqual(result.returncode, 0, result.stderr)
        line1 = (
            "01 "
            "City Nights Live"
            + (" " * 16)
            + "G 7  "
            " 120 "
            + (" " * 27)
        )
        self.assertEqual(len(line1), 72)
        self.assertEqual(result.stdout, line1 + "\n  verse 1 verse 2 tag\n")

    def test_utf8_output_not_limited_by_stdout_encoding(self):
        song = {"title": "Café ☕", "key": "G", "bpm": 120, "capo": 0, "notes": "déjà vu"}
        with tempfile.TemporaryDirectory() as tmpdir:
            path = Path(tmpdir) / "utf8.json"
            path.write_text(json.dumps([song], ensure_ascii=False), encoding="utf-8")
            env = dict(os.environ, PYTHONIOENCODING="ascii")
            result = subprocess.run(
                [sys.executable, str(SCRIPT), str(path)],
                check=False,
                capture_output=True,
                env=env,
            )
        expected = (
            "01 "
            + "Café ☕".ljust(32)
            + "G".ljust(5)
            + " 120 "
            + (" " * 27)
            + "\n  déjà vu\n"
        )
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(result.stdout.decode("utf-8"), expected)

    def test_unpaired_surrogate_escape_does_not_crash_output(self):
        song = {"title": "Bad\uD800Title", "key": "G", "bpm": 120, "capo": 0, "notes": ""}
        result = self._run([song])
        expected_line1 = (
            "01 " + "Bad?Title".ljust(32) + "G".ljust(5) + " 120 " + (" " * 27)
        )
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(result.stdout, expected_line1 + "\n  \n")

    def test_double_dash_allows_dash_prefixed_filename(self):
        song = {"title": "City Nights", "key": "G", "bpm": 120, "capo": 0, "notes": ""}
        with tempfile.TemporaryDirectory() as tmpdir:
            name = "-songs.json"
            Path(tmpdir, name).write_text(json.dumps([song]), encoding="utf-8")
            result = subprocess.run(
                [sys.executable, str(SCRIPT), "--", name],
                cwd=tmpdir,
                check=False,
                capture_output=True,
                text=True,
                encoding="utf-8",
            )
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(len(result.stdout.splitlines()), 2)
        self.assertTrue(result.stdout.startswith("01 City Nights"))

    def test_bare_double_dash_prints_usage_exit_two(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            result = subprocess.run(
                [sys.executable, str(SCRIPT), "--"],
                cwd=tmpdir,
                check=False,
                capture_output=True,
                text=True,
                encoding="utf-8",
            )
        self.assertEqual(result.returncode, 2)
        self.assertEqual(result.stdout, "")
        self.assertIn("usage", result.stderr)

    def test_no_args_usage_to_stderr_exit_two(self):
        result = subprocess.run(
            [sys.executable, str(SCRIPT)],
            check=False,
            capture_output=True,
            text=True,
            encoding="utf-8",
        )
        self.assertEqual(result.returncode, 2)
        self.assertIn("usage", result.stderr)
        self.assertEqual(result.stdout, "")


class BadInputTest(unittest.TestCase):
    def _run(self, path):
        return subprocess.run(
            [sys.executable, str(SCRIPT), str(path)],
            check=False,
            capture_output=True,
            text=True,
            encoding="utf-8",
        )

    def _assert_bad_input(self, path, *must_contain):
        result = self._run(path)
        self.assertEqual(result.returncode, 2, result.stderr)
        self.assertEqual(result.stdout, "")
        self.assertTrue(result.stderr.startswith("setlist-card: "), result.stderr)
        for fragment in must_contain:
            self.assertIn(fragment, result.stderr, result.stderr)

    def test_missing_file(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            path = Path(tmpdir) / "missing.json"
            self._assert_bad_input(path, str(path))

    def test_invalid_json(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            path = Path(tmpdir) / "broken.json"
            path.write_text("{ not valid json", encoding="utf-8")
            self._assert_bad_input(path, str(path))

    def test_top_level_object_not_list(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            path = Path(tmpdir) / "object.json"
            path.write_text(
                '{"title": "A", "key": "G", "bpm": 120, "capo": 0, "notes": ""}',
                encoding="utf-8",
            )
            self._assert_bad_input(path, str(path))

    def test_directory_instead_of_file(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            self._assert_bad_input(tmpdir, tmpdir)

    def test_invalid_utf8(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            path = Path(tmpdir) / "latin1.json"
            path.write_bytes(b'[{"title": "Caf\xe9"}]')
            self._assert_bad_input(path, str(path))

    @unittest.skipIf(os.name == "nt" or (hasattr(os, "geteuid") and os.geteuid() == 0),
                     "permission bits are not enforced here")
    def test_unreadable_file(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            path = Path(tmpdir) / "locked.json"
            path.write_text("[]", encoding="utf-8")
            path.chmod(0)
            self._assert_bad_input(path, str(path))

    def test_deeply_nested_json_exits_two_without_traceback(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            path = Path(tmpdir) / "deep.json"
            path.write_text("[" * 10000 + "]" * 10000, encoding="utf-8")
            self._assert_bad_input(path, "invalid JSON", str(path))

    @unittest.skipIf(
        not hasattr(sys, "get_int_max_str_digits")
        or sys.get_int_max_str_digits() == 0,
        "integer string conversion limit is unavailable or disabled",
    )
    def test_oversized_integer_literal_exits_two_without_traceback(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            path = Path(tmpdir) / "huge-int.json"
            digits = "9" * (sys.get_int_max_str_digits() + 10)
            path.write_text(
                '[{"title": "A", "key": "G", "bpm": ' + digits + ', "capo": 0, "notes": ""}]',
                encoding="utf-8",
            )
            self._assert_bad_input(path, "invalid JSON", str(path))

    def test_non_json_numeric_constants_rejected(self):
        for token in ("NaN", "Infinity", "-Infinity"):
            with self.subTest(token=token):
                with tempfile.TemporaryDirectory() as tmpdir:
                    path = Path(tmpdir) / "constant.json"
                    path.write_text(
                        '[{"title": "A", "key": "G", "bpm": ' + token + ', "capo": 0, "notes": ""}]',
                        encoding="utf-8",
                    )
                    self._assert_bad_input(path, "invalid JSON", str(path))

    def test_song_missing_bpm(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            path = Path(tmpdir) / "song.json"
            path.write_text('[{"title": "A", "key": "G", "capo": 0, "notes": ""}]', encoding="utf-8")
            self._assert_bad_input(path, "song 1", "bpm")


if __name__ == "__main__":
    unittest.main()
