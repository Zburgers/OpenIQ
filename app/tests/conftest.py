from pathlib import Path
from tempfile import TemporaryDirectory

import pytest

from openiq_app.config import PRIVATE


@pytest.fixture(scope="session")
def private_temp():
    root = PRIVATE / "test-tmp"
    root.mkdir(mode=0o700, parents=True, exist_ok=True)
    with TemporaryDirectory(prefix="openiq-", dir=root) as directory:
        yield Path(directory)
