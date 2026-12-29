import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

SCRIPT = Path(__file__).resolve().parents[1] / "setlist-card"


def make_song(title="City Nights", key="G", bpm=120, capo=0, notes=""):
    return {"title": title, "key": key, "bpm": bpm, "capo": capo, "notes": notes}


class LineBreakAndWhitespaceTest(unittest.TestCase):
    def run_songs(self, songs):
        env = dict(os.environ, PYTHONIOENCODING="utf-8")
        with tempfile.TemporaryDirectory() as tmpdir:
            path = Path(tmpdir) / "songs.json"
            path.write_bytes(json.dumps(songs).encode("utf-8"))
            result = subprocess.run(
                [sys.executable, str(SCRIPT), str(path)],
                env=env,
                check=False,
                capture_output=True,
                timeout=15,
            )
        self.assertEqual(result.returncode, 0, result.stderr.decode("utf-8"))
        self.assertEqual(result.stderr, b"")
        return result.stdout.decode("utf-8")

    def test_all_line_separators_in_notes_become_one_space(self):
        line1 = (
            "01 "
            + "City Nights"
            + (" " * 21)
            + "G    "
            + " 120 "
            + (" " * 27)
        )
        separators = [
            "\n",
            "\r",
            "\r\n",
            "\v",
            "\f",
            "\x1c",
            "\x1d",
            "\x1e",
            "\x85",
            "\u2028",
            "\u2029",
        ]
        for separator in separators:
            with self.subTest(separator=ascii(separator)):
                notes = "verse" + separator + "chorus" + separator + "tag"
                output = self.run_songs([make_song(notes=notes)])
                self.assertEqual(output, line1 + "\n  verse chorus tag\n")
                self.assertEqual(output.splitlines(), [line1, "  verse chorus tag"])

    def test_line_separators_in_title_and_key_stay_inside_fixed_columns(self):
        song = make_song(
            title="A\rB\x1cC\u2029D",
            key="G\x85m",
            bpm=64,
            capo=5,
            notes="v\vf\fw\x1dv\x1ew",
        )
        line1 = (
            "01 "
            + "A B C D"
            + (" " * 25)
            + "G m  "
            + "  64 "
            + "capo 5"
            + (" " * 21)
        )
        self.assertEqual(len(line1), 72)
        output = self.run_songs([song])
        self.assertEqual(output, line1 + "\n  v f w v w\n")
        self.assertEqual(output.splitlines(), [line1, "  v f w v w"])

    def test_crlf_is_collapsed_before_width_truncation(self):
        first = make_song(title="a" * 30 + "\r\nX", notes="n")
        second = make_song(title="Second", notes="b" * 68 + "\r\n" + "tail")
        line1_a = (
            "01 "
            + ("a" * 30)
            + " X"
            + "G    "
            + " 120 "
            + (" " * 27)
        )
        line1_b = (
            "02 "
            + "Second"
            + (" " * 26)
            + "G    "
            + " 120 "
            + (" " * 27)
        )
        line2_a = "  n"
        line2_b = "  " + ("b" * 68) + " t"
        self.assertEqual(len(line1_a), 72)
        self.assertEqual(len(line1_b), 72)
        self.assertEqual(len(line2_b), 72)

        output = self.run_songs([first, second])
        expected_lines = [line1_a, line2_a, "", line1_b, line2_b]
        self.assertEqual(
            output,
            "\n".join(expected_lines) + "\n",
        )
        self.assertEqual(output.splitlines(), expected_lines)
        self.assertEqual(line1_a[34], "X")

    def test_non_line_break_whitespace_is_preserved_exactly(self):
        notes_one = "  lead   mid\tTab  "
        line1_a = (
            "01 "
            + "A  B"
            + (" " * 28)
            + "F#  m"
            + " 101 "
            + (" " * 27)
        )
        line2_a = "  " + notes_one
        line1_b = (
            "02 "
            + "Plain"
            + (" " * 27)
            + "C    "
            + "  88 "
            + "capo 1"
            + (" " * 21)
        )
        self.assertEqual(len(line1_a), 72)
        self.assertEqual(len(line1_b), 72)
        self.assertLessEqual(len(line2_a), 72)

        songs = [
            make_song(title="A  B", key="F#  m", bpm=101, notes=notes_one),
            make_song(title="Plain", key="C", bpm=88, capo=1, notes=""),
        ]
        output = self.run_songs(songs)
        self.assertEqual(
            output,
            line1_a + "\n" + line2_a + "\n\n" + line1_b + "\n  \n",
        )
        self.assertEqual(
            output.split("\n"),
            [line1_a, line2_a, "", line1_b, "  ", ""],
        )


if __name__ == "__main__":
    unittest.main()
