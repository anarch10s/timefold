import json
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
import unittest

from timefold import utc_timestamp


CLI = Path(__file__).with_name("timefold.py")
HEADER = "timestamp,source,event\n"


def run_cli(*paths):
    return subprocess.run([sys.executable, str(CLI), *map(str, paths)], capture_output=True, text=True)


class TimefoldTests(unittest.TestCase):
    def test_offset_rolls_into_previous_day(self):
        self.assertEqual(
            utc_timestamp("2026-04-01T00:30:00.000000002+02:00"),
            "2026-03-31T22:30:00.000000002Z",
        )

    def test_negative_offset_rolls_into_next_year(self):
        self.assertEqual(
            utc_timestamp("2025-12-31T23:45:00-01:00"),
            "2026-01-01T00:45:00.000000000Z",
        )

    def test_invalid_timestamps(self):
        for stamp in (
            "2026-11-02T07:13:04",
            "2026-11-02T07:13:04-00:00",
            "2026-11-02T07:13:04+01:60",
            "2026-02-30T07:13:04Z",
            "2026-11-02T07:13:60Z",
            "2026-11-02T07:13:04.1234567890Z",
            "0001-01-01T00:00:00+01:00",
        ):
            with self.subTest(stamp=stamp), self.assertRaises(ValueError):
                utc_timestamp(stamp)

    def test_cli_sorts_and_preserves_input_lines(self):
        with TemporaryDirectory() as temp:
            a, b = (Path(temp) / name for name in ("a.csv", "b.csv"))
            a.write_text(
                HEADER + '2026-01-01T00:00:00.000000001Z,alpha,"first\nline"\n'
                "2026-01-01T00:00:00.000000001Z,alpha,second\n",
                encoding="utf-8",
            )
            b.write_text(
                HEADER + "2025-12-31T23:00:00.000000001-01:00,bravo,tie\n"
                "2026-01-01T00:00:00Z,bravo,earliest\n",
                encoding="utf-8-sig",
            )
            result = run_cli(b, a)
            self.assertEqual(result.returncode, 0, result.stderr)
            self.assertEqual(result.stdout, run_cli(a, b).stdout)
            records = [json.loads(line) for line in result.stdout.splitlines()]
            self.assertEqual([(r["file"], r["line"]) for r in records], [
                ("b.csv", 3), ("a.csv", 2), ("a.csv", 4), ("b.csv", 2),
            ])
            self.assertEqual(records[1]["event"], "first\nline")
            self.assertEqual(records[3]["original_timestamp"], "2025-12-31T23:00:00.000000001-01:00")

    def test_bad_row_produces_no_partial_jsonl(self):
        with TemporaryDirectory() as temp:
            file = Path(temp) / "bad.csv"
            for row in (
                "2026-01-01T00:00:01,src,no offset\n",
                "2026-01-01T00:00:01Z,src\n",
                "2026-01-01T00:00:01Z,,empty source\n",
                '2026-01-01T00:00:01Z,src,"unfinished\n',
            ):
                with self.subTest(row=row):
                    file.write_text(HEADER + "2026-01-01T00:00:00Z,src,valid\n" + row, encoding="utf-8")
                    result = run_cli(file)
                    self.assertEqual(result.returncode, 1)
                    self.assertEqual(result.stdout, "")
                    self.assertIn("bad.csv:3:", result.stderr)

    def test_duplicate_basenames_are_rejected(self):
        with TemporaryDirectory() as temp:
            left = Path(temp) / "events.csv"
            right = Path(temp) / "second" / "events.csv"
            right.parent.mkdir()
            for file in (left, right):
                file.write_text(HEADER, encoding="utf-8")
            result = run_cli(left, right)
            self.assertEqual(result.returncode, 1)
            self.assertEqual(result.stdout, "")
            self.assertIn("duplicate input basename", result.stderr)

    def test_header_only_is_valid(self):
        with TemporaryDirectory() as temp:
            file = Path(temp) / "empty.csv"
            file.write_text(HEADER, encoding="utf-8")
            result = run_cli(file)
            self.assertEqual((result.returncode, result.stdout), (0, ""))


if __name__ == "__main__":
    unittest.main()
