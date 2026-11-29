import io
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from arboreal_gh.cli import main, parse_root
from arboreal_gh.tree import EdgeRoot


class CliTests(unittest.TestCase):
    def test_parse_roots(self):
        self.assertEqual(parse_root('"leaf"'), "leaf")
        self.assertEqual(parse_root("3"), 3)
        self.assertEqual(
            parse_root('{"edge":[0,1],"offset":"2/3"}'),
            EdgeRoot(0, 1, "2/3"),
        )

    def test_unrooted_json_output(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            point_path = root / "point.json"
            interval_path = root / "interval.json"
            point_path.write_text(
                json.dumps({"vertices": [0], "edges": []}), encoding="utf-8"
            )
            interval_path.write_text(
                json.dumps({"edges": [[0, 1, "5"]]}), encoding="utf-8"
            )
            output = io.StringIO()
            with patch("sys.stdout", output):
                code = main([str(point_path), str(interval_path), "--json"])
            self.assertEqual(code, 0)
            result = json.loads(output.getvalue())
            self.assertEqual(result["distance"], "5/2")
            self.assertEqual(result["mode"], "unrooted")


if __name__ == "__main__":
    unittest.main()
