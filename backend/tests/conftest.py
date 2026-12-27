import os
import shutil
import sys
import tempfile
from pathlib import Path

import pytest

BACKEND_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(BACKEND_ROOT))

# Configure an isolated temporary SQLite DB BEFORE importing app modules
_TMP_DIR = Path(tempfile.mkdtemp(prefix="firstgear_test_"))
_TEST_DB_PATH = _TMP_DIR / "test_firstgear.db"
os.environ["DATABASE_URL"] = f"sqlite:///{_TEST_DB_PATH.as_posix()}"
os.environ["UPLOAD_DIR"] = str(_TMP_DIR / "uploads")

from app.core.config import get_settings

get_settings.cache_clear()

from app.core.database import Base, engine
from scripts.seed import seed_all


@pytest.fixture(scope="session", autouse=True)
def setup_test_database():
    Base.metadata.create_all(bind=engine)
    seed_all()
    yield
    engine.dispose()
    shutil.rmtree(_TMP_DIR, ignore_errors=True)
