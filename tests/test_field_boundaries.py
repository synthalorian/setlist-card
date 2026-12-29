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


class FieldBoundaryTest(unittest.TestCase):
    def run_songs(self, songs):
        env = dict(os.environ, PYTHONIOENCODING="utf-8")
        with tempfile.TemporaryDirectory() as tmpdir:
            path = Path(tmpdir) / "songs.json"
            path.write_bytes(json.dumps(songs, ensure_ascii=False).encode("utf-8"))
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

    def test_indices_zero_padded_in_input_order_through_ninety_nine(self):
        songs = [make_song(title=f"Track {100 - i:03d}") for i in range(99)]
        output = self.run_songs(songs)
        self.assertTrue(output.endswith("\n"))
        self.assertFalse(output.endswith("\n\n"))

        lines = output.split("\n")
        self.assertEqual(len(lines), 3 * 99)
        for offset, title_number in enumerate(range(100, 1, -1)):
            number = offset + 1
            line1 = lines[3 * offset]
            self.assertEqual(
                line1,
                f"{number:02d} "
                + f"Track {title_number:03d}"
                + (" " * 23)
                + "G    "
                + " 120"
                + " "
                + (" " * 27),
            )
            self.assertEqual(len(line1), 72)
            self.assertEqual(lines[3 * offset + 1], "  ")
            self.assertEqual(lines[3 * offset + 2], "")

    def test_title_and_key_exact_width_and_one_char_overflow(self):
        cases = [
            ("T" * 31, "T" * 31 + " ", "K" * 4, "K" * 4 + " "),
            ("T" * 32, "T" * 32, "K" * 5, "K" * 5),
            ("T" * 33, "T" * 32, "K" * 6, "K" * 5),
        ]
        songs = [make_song(title=title, key=key) for title, _, key, _ in cases]
        expected_lines = []
        for index, (_, title_field, _, key_field) in enumerate(cases, start=1):
            line1 = f"{index:02d} " + title_field + key_field + " 120 " + (" " * 27)
            self.assertEqual(len(line1), 72)
            expected_lines.extend([line1, "  ", ""])
        expected = "\n".join(expected_lines)
        self.assertEqual(self.run_songs(songs), expected)

    def test_bpm_right_alignment_and_nonzero_capo_width(self):
        cases = [
            (7, "   7", 0, " " * 27),
            (42, "  42", 3, "capo 3" + (" " * 21)),
            (1234, "1234", 12, "capo 12" + (" " * 20)),
        ]
        songs = [
            make_song(title="Song", bpm=bpm, capo=capo)
            for bpm, _, capo, _ in cases
        ]
        blocks = []
        for index, (_, bpm_field, _, capo_field) in enumerate(cases, start=1):
            line1 = (
                f"{index:02d} "
                + "Song"
                + (" " * 28)
                + "G    "
                + bpm_field
                + " "
                + capo_field
            )
            self.assertEqual(len(line1), 72)
            blocks.append(line1 + "\n  ")
        self.assertEqual(self.run_songs(songs), "\n\n".join(blocks) + "\n")

    def test_notes_truncation_boundary_and_empty_notes_between_songs(self):
        notes_values = ["a" * 69, "b" * 70, "c" * 71, "", "tail"]
        expected_line2s = [
            "  " + "a" * 69,
            "  " + "b" * 70,
            "  " + "c" * 70,
            "  ",
            "  tail",
        ]
        songs = [make_song(notes=notes) for notes in notes_values]
        blocks = []
        for index, line2 in enumerate(expected_line2s, start=1):
            line1 = (
                f"{index:02d} "
                + "City Nights"
                + (" " * 21)
                + "G    "
                + " 120 "
                + (" " * 27)
            )
            self.assertEqual(len(line1), 72)
            self.assertLessEqual(len(line2), 72)
            blocks.append(line1 + "\n" + line2)

        output = self.run_songs(songs)
        self.assertEqual(output, "\n\n".join(blocks) + "\n")
        lines = output.split("\n")
        self.assertEqual(len(lines), 3 * len(notes_values))
        for index, expected_line2 in enumerate(expected_line2s):
            self.assertEqual(lines[3 * index + 1], expected_line2)
            self.assertEqual(lines[3 * index + 2], "")

    def test_multibyte_text_truncated_by_characters_not_bytes(self):
        songs = [make_song(title="🎸" * 33, key="キ" * 6, capo=2, notes="é" * 71)]
        expected_line1 = (
            "01 "
            + ("🎸" * 32)
            + ("キ" * 5)
            + " 120 "
            + "capo 2"
            + (" " * 21)
        )
        expected = expected_line1 + "\n  " + ("é" * 70) + "\n"
        self.assertEqual(len(expected_line1), 72)
        self.assertEqual(len("  " + ("é" * 70)), 72)

        output = self.run_songs(songs)
        self.assertEqual(output, expected)
        self.assertEqual(output.encode("utf-8").decode("utf-8"), expected)
        self.assertGreater(len(output.encode("utf-8")), len(output))


if __name__ == "__main__":
    unittest.main()
