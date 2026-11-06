import copy
from pathlib import Path

import pytest
import yaml

ROOT = Path(__file__).resolve().parent.parent


@pytest.fixture
def req():
    with open(ROOT / "intake" / "requirements.yaml", encoding="utf-8") as f:
        return copy.deepcopy(yaml.safe_load(f))
