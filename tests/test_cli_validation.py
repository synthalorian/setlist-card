import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

SCRIPT = Path(__file__).resolve().parents[1] / "setlist-card"
USAGE = b"usage: setlist-card songs.json\n"
VALID_SONG = {
    "title": "City Nights",
    "key": "G",
    "bpm": 120,
    "capo": 2,
    "notes": "hold the chorus",
}
EXPECTED_VALID_OUTPUT = (
    "01 "
    + "City Nights"
    + (" " * 21)
    + "G    "
    + " 120 "
    + "capo 2"
    + (" " * 21)
    + "\n  hold the chorus\n"
).encode("utf-8")


class CliValidationTest(unittest.TestCase):
    def run_cli(self, args, cwd=None):
        env = dict(os.environ, PYTHONIOENCODING="utf-8")
        return subprocess.run(
            [sys.executable, str(SCRIPT), *[str(arg) for arg in args]],
            cwd=cwd,
            env=env,
            check=False,
            capture_output=True,
            timeout=15,
        )

    def write_json(self, directory, name, payload):
        path = Path(directory) / name
        path.write_bytes(json.dumps(payload, ensure_ascii=False).encode("utf-8"))
        return path

    def assert_exit_two_no_stdout(self, result):
        self.assertEqual(result.returncode, 2, result.stderr)
        self.assertEqual(result.stdout, b"")

    def test_too_many_arguments_print_exact_usage(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            one = self.write_json(tmpdir, "one.json", [VALID_SONG])
            two = self.write_json(tmpdir, "two.json", [VALID_SONG])
            for args in ([one, two], ["--", one, two], [one, "--"]):
                with self.subTest(args=args):
                    result = self.run_cli(args)
                    self.assert_exit_two_no_stdout(result)
                    self.assertEqual(result.stderr, USAGE)

    def test_double_dash_allows_literal_double_dash_filename(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            self.write_json(tmpdir, "--", [VALID_SONG])
            result = self.run_cli(["--", "--"], cwd=tmpdir)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(result.stderr, b"")
        self.assertEqual(result.stdout, EXPECTED_VALID_OUTPUT)

    def test_file_path_with_spaces_works_with_absolute_and_relative_paths(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            path = self.write_json(tmpdir, "my setlist.json", [VALID_SONG])
            for args, cwd in (([path], None), (["my setlist.json"], tmpdir)):
                with self.subTest(args=args):
                    result = self.run_cli(args, cwd=cwd)
                    self.assertEqual(result.returncode, 0, result.stderr)
                    self.assertEqual(result.stderr, b"")
                    self.assertEqual(result.stdout, EXPECTED_VALID_OUTPUT)

    def test_top_level_non_list_json_values_report_exact_type_name(self):
        cases = [
            (None, "NoneType"),
            ("songs", "str"),
            (42, "int"),
            (3.5, "float"),
            (True, "bool"),
        ]
        with tempfile.TemporaryDirectory() as tmpdir:
            for payload, type_name in cases:
                with self.subTest(type_name=type_name):
                    path = self.write_json(tmpdir, f"top_{type_name}.json", payload)
                    result = self.run_cli([path])
                    self.assert_exit_two_no_stdout(result)
                    expected = (
                        f"setlist-card: expected a JSON list in {path}, got {type_name}\n"
                    ).encode("utf-8")
                    self.assertEqual(result.stderr, expected)

    def test_non_object_songs_report_one_based_index_without_partial_output(self):
        bad_values = [None, "City Nights", 7, ["not", "an", "object"]]
        with tempfile.TemporaryDirectory() as tmpdir:
            for position in (1, 3):
                for bad_value in bad_values:
                    with self.subTest(position=position, bad_value=bad_value):
                        songs = [dict(VALID_SONG), dict(VALID_SONG)]
                        songs.insert(position - 1, bad_value)
                        path = self.write_json(
                            tmpdir,
                            f"non_object_{position}.json",
                            songs,
                        )
                        result = self.run_cli([path])
                        self.assert_exit_two_no_stdout(result)
                        expected = f"setlist-card: song {position} is not an object\n".encode(
                            "utf-8"
                        )
                        self.assertEqual(result.stderr, expected)

    def test_each_required_key_missing_on_second_song_is_reported(self):
        for missing_key in ("title", "key", "bpm", "capo", "notes"):
            with self.subTest(missing_key=missing_key):
                incomplete = dict(VALID_SONG)
                del incomplete[missing_key]
                with tempfile.TemporaryDirectory() as tmpdir:
                    path = self.write_json(
                        tmpdir,
                        "missing.json",
                        [VALID_SONG, incomplete],
                    )
                    result = self.run_cli([path])
                self.assert_exit_two_no_stdout(result)
                expected = (
                    f"setlist-card: song 2 missing key '{missing_key}'\n"
                ).encode("utf-8")
                self.assertEqual(result.stderr, expected)

    def test_first_missing_key_follows_schema_order(self):
        cases = [
            ({}, "title"),
            ({"title": "A"}, "key"),
            ({"title": "A", "key": "G"}, "bpm"),
            ({"title": "A", "key": "G", "bpm": 120}, "capo"),
            ({"key": "G", "bpm": 120, "capo": 0}, "title"),
        ]
        with tempfile.TemporaryDirectory() as tmpdir:
            for index, (partial_song, expected_key) in enumerate(cases):
                with self.subTest(expected_key=expected_key, partial=partial_song):
                    path = self.write_json(
                        tmpdir,
                        f"partial_{index}.json",
                        [partial_song],
                    )
                    result = self.run_cli([path])
                    self.assert_exit_two_no_stdout(result)
                    expected = (
                        f"setlist-card: song 1 missing key '{expected_key}'\n"
                    ).encode("utf-8")
                    self.assertEqual(result.stderr, expected)

    def test_empty_whitespace_and_trailing_data_json_fail_cleanly(self):
        payloads = {
            "empty.json": b"",
            "whitespace.json": b" \n\t ",
            "trailing.json": b"[]\n[]\n",
        }
        with tempfile.TemporaryDirectory() as tmpdir:
            for name, raw in payloads.items():
                with self.subTest(name=name):
                    path = Path(tmpdir) / name
                    path.write_bytes(raw)
                    result = self.run_cli([path])
                    self.assert_exit_two_no_stdout(result)
                    prefix = f"setlist-card: invalid JSON in {path}: ".encode("utf-8")
                    self.assertTrue(result.stderr.startswith(prefix), result.stderr)
                    self.assertTrue(result.stderr.endswith(b"\n"), result.stderr)
                    self.assertEqual(result.stderr.count(b"\n"), 1, result.stderr)
                    self.assertNotIn(b"Traceback", result.stderr)


if __name__ == "__main__":
    unittest.main()
