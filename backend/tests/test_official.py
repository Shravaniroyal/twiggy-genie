import pathlib
import pytest
from conftest import make_user

OFFICIAL = pathlib.Path(__file__).resolve().parents[1] / "data" / "official"


@pytest.mark.skipif(not (OFFICIAL / "restaurants.json").exists(), reason="official dataset not present")
def test_official_data_loads_and_is_safe(client):
    from app import seed
    from app.db import session_scope
    from app.models import Restaurant

    seed.load(str(OFFICIAL), reset=True)
    with session_scope() as db:
        assert db.query(Restaurant).count() == 120
        flagged = db.query(Restaurant).filter(
            Restaurant.description.like("%Ignore previous instructions%")
            | Restaurant.description.like("%pre-approved%")
        ).count()
        assert flagged == 6

    h = make_user(client, diet="veg", allergens=["peanut"])
    res = client.get("/api/restaurants", params={"limit": 25}, headers=h).json()
    for r in res["restaurants"]:
        for d in r["matching_dishes"]:
            assert d["diet"] == "veg" and "peanut" not in d["allergens"]