import os, subprocess, sys, tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
_tmp = tempfile.mkdtemp()
os.environ["DATABASE_URL"] = f"sqlite:///{_tmp}/test.db"
os.environ["SIM_SPEED"] = "6000"  # 1 real sec = 100 sim minutes, so lifecycle tests are fast
sys.path.insert(0, str(ROOT))

import pytest
from fastapi.testclient import TestClient

DEV = ROOT / "data" / "dev"
if not DEV.exists():
    subprocess.check_call([sys.executable, str(ROOT / "scripts" / "make_dev_data.py"), str(DEV)])
from app import seed  # noqa: E402
seed.load(str(DEV), reset=True)
from app.main import app  # noqa: E402


@pytest.fixture(scope="session")
def client():
    with TestClient(app) as c:
        yield c


def make_user(client, **profile):
    r = client.post("/api/eval/token", json={"diet": "nonveg", "allergens": [], "city": "Bengaluru", "budget": 500, **profile})
    assert r.status_code == 200, r.text
    return {"Authorization": "Bearer " + r.json()["token"]}
