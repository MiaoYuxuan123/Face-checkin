"""Local config fallback and deployment environment precedence."""

import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from backend.config import load_frs_settings


class ConfigTest(unittest.TestCase):
    def test_reads_local_ini_and_environment_overrides_it(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "config.local.ini"
            path.write_text("[huaweicloud]\nak = local-ak\nsk = local-sk\nregion = cn-north-4\nface_set = class_checkin\nmatch_threshold = 0.91\n", encoding="utf-8")
            with patch.dict(os.environ, {}, clear=True):
                settings = load_frs_settings(path)
                self.assertEqual(settings["ak"], "local-ak")
                self.assertEqual(settings["sk"], "local-sk")
                self.assertEqual(settings["match_threshold"], 0.91)
                os.environ["HUAWEICLOUD_SDK_AK"] = "environment-ak"
                self.assertEqual(load_frs_settings(path)["ak"], "environment-ak")


if __name__ == "__main__":
    unittest.main()
