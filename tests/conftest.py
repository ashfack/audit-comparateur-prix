import json
from pathlib import Path

import pytest


@pytest.fixture
def raw():
    return json.loads((Path(__file__).parent / "fixtures/master.json").read_text())
