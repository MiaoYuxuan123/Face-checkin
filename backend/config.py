"""Load local FRS settings while allowing environment overrides on ECS."""

import os
from configparser import ConfigParser
from pathlib import Path


DEFAULT_CONFIG = Path(__file__).resolve().parent.parent / "config.local.ini"


def load_frs_settings(path: Path = DEFAULT_CONFIG) -> dict:
    parser = ConfigParser(interpolation=None)
    parser.read(path, encoding="utf-8")

    def value(environment: str, option: str, default: str = "") -> str:
        return os.environ.get(environment) or parser.get("huaweicloud", option, fallback=default).strip()

    return {
        "ak": value("HUAWEICLOUD_SDK_AK", "ak"),
        "sk": value("HUAWEICLOUD_SDK_SK", "sk"),
        "region": value("FRS_REGION", "region", "cn-north-4"),
        "face_set": value("FRS_FACE_SET", "face_set", "class_checkin"),
        "match_threshold": float(value("FRS_MATCH_THRESHOLD", "match_threshold", "0.93")),
        "match_min_gap": float(value("FRS_MATCH_MIN_GAP", "match_min_gap", "0.03")),
    }
