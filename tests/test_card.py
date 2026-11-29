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


if __name__ == "__main__":
    unittest.main()
