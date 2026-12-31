"""The build number is written in several places; the player and the launcher must always see the same one."""
import re
from pathlib import Path

import pytest

from app.core.config import APP_VERSION

SOURCE = Path(__file__).resolve().parents[2]


@pytest.mark.parametrize(
    "path",
    [
        "frontend/src/config/version.ts",
        "launcher.py",
        "installer/prometheus_app.py",
        "installer/prometheus_v11_dev.iss",
        "BUILD_INSTALLER.bat",
        "../README.md",
    ],
)
def test_every_part_names_the_same_version(path):
    found = re.findall(r"(?<![\d.])1\.\d+\.\d+(?:-[a-z]+(?:\.\d+)?)?(?!\.?\d)", (SOURCE / path).read_text(encoding="utf-8"))
    assert found
    assert set(found) == {APP_VERSION}
