from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from app.config import Settings
from app.main import create_app

FIXTURES = Path(__file__).resolve().parents[3] / "fixtures"


@pytest.fixture
def client(tmp_path):
    settings = Settings(data_dir=tmp_path / "data", max_sessions_per_minute=1000)
    with TestClient(create_app(settings)) as c:
        c.data_dir = tmp_path / "data"
        yield c
