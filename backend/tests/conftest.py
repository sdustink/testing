import os
import sys
import tempfile
from pathlib import Path

# Point the app at a throw-away database BEFORE the app is imported.
_tmp = tempfile.mkdtemp()
os.environ["NODIABETO_DB_PATH"] = str(Path(_tmp) / "test.db")
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import pytest
from fastapi.testclient import TestClient

from app.main import app


@pytest.fixture(scope="session")
def client_factory():
    with TestClient(app) as first:   # runs startup once (loads the model)
        def make():
            return TestClient(app)
        yield make


@pytest.fixture()
def client(client_factory):
    return client_factory()


HEALTHY = dict(HighBP=0, HighChol=0, CholCheck=1, BMI=22.0, Smoker=0, Stroke=0, HeartDiseaseorAttack=0,
               PhysActivity=1, Fruits=1, Veggies=1, HvyAlcoholConsump=0, AnyHealthcare=1, NoDocbcCost=0,
               GenHlth=1, MentHlth=0, PhysHlth=0, DiffWalk=0, Sex=0, Age=2, Education=6, Income=8)

RISKY = dict(HighBP=1, HighChol=1, CholCheck=1, BMI=38.0, Smoker=1, Stroke=0, HeartDiseaseorAttack=1,
             PhysActivity=0, Fruits=0, Veggies=0, HvyAlcoholConsump=0, AnyHealthcare=1, NoDocbcCost=1,
             GenHlth=4, MentHlth=10, PhysHlth=20, DiffWalk=1, Sex=1, Age=11, Education=3, Income=3)


@pytest.fixture()
def logged_in(client):
    import uuid
    email = f"{uuid.uuid4().hex[:8]}@example.com"
    r = client.post("/api/auth/signup", json={"fullName": "Test User", "email": email, "password": "supersecret1"})
    assert r.status_code == 201
    return client, email
