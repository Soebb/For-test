import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
from subsceneapi import Archive


class SearchAndSaveTests(unittest.TestCase):
    def setUp(self):
        self.archive = Archive.__new__(Archive)
        self.archive.rows = [
            {"name": "Subscene V2/Subscene Files DB/blade-runner/blade-runner_persian-1.srt"},
            {"name": "Subscene V2/Subscene Files DB/blade-runner/blade-runner_persian-2.srt"},
            {"name": "Subscene V2/Subscene Files DB/blade-runner/blade-runner_english-3.srt"},
        ]

    def test_search(self):
        a = self.archive
        self.assertEqual(len(a.search("blade runner", language="fa")), 2)
        self.assertEqual(a.search("blade runner", exact=True, limit=1, offset=1), a.rows[1:2])
        self.assertEqual(a.search(subscene_id=2), a.rows[1:2])
        self.assertEqual(a.search(filename="blade-runner_english-3.srt"), a.rows[2:])
        self.assertTrue(a.search("bladeruner", fuzzy=True))
        with self.assertRaises(ValueError):
            a.search(exact=True, fuzzy=True)
        with self.assertRaises(ValueError):
            a.search(limit=-1)

    def test_save_collision(self):
        a = self.archive
        names = [r["name"] for r in a.rows[:2]]
        with tempfile.TemporaryDirectory() as d:
            old = Path(d) / "blade-runner_persian.srt"
            old.write_bytes(b"old")
            with patch.object(a, "extract_many", return_value={n: b"new" for n in names}) as extract:
                paths = a.save_many(a.rows[:2], d, max_total_bytes=123)
            extract.assert_called_once_with(names, max_total_bytes=123)
            self.assertEqual(old.read_bytes(), b"old")
            self.assertEqual(len(set(paths.values())), 2)
            self.assertTrue(all(p.read_bytes() == b"new" for p in paths.values()))

    def test_save_all(self):
        a = self.archive
        with patch.object(a, "save_many", return_value={"example": Path("subtitles/example")}) as save:
            result = a.save_all("blade runner", language="fa", output="subtitles/",
                                limit=1, max_total_bytes=123)
        save.assert_called_once_with(a.rows[:1], directory="subtitles/", max_total_bytes=123)
        self.assertEqual(result["example"], Path("subtitles/example"))

    def test_failed_extract_writes_nothing(self):
        with tempfile.TemporaryDirectory() as d:
            with patch.object(self.archive, "extract_many", side_effect=IOError("budget")):
                with self.assertRaises(IOError):
                    self.archive.save_many(self.archive.rows, d)
            self.assertEqual(list(Path(d).iterdir()), [])


if __name__ == "__main__":
    unittest.main()
