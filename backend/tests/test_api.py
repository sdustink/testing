from conftest import HEALTHY, RISKY


# ------------------------------------------------------------------ auth
def test_signup_login_logout_flow(client):
    body = {"fullName": "  Ayu Lestari ", "email": "Ayu@Example.com", "password": "correct-horse"}
    r = client.post("/api/auth/signup", json=body)
    assert r.status_code == 201
    assert r.json()["user"]["name"] == "Ayu Lestari"
    assert r.json()["user"]["email"] == "ayu@example.com"            # normalised
    assert "httponly" in r.headers["set-cookie"].lower()

    assert client.get("/api/auth/me").json()["user"]["email"] == "ayu@example.com"

    assert client.post("/api/auth/logout").status_code == 204
    assert client.get("/api/auth/me").status_code == 401

    r = client.post("/api/auth/login", json={"email": "AYU@example.com", "password": "correct-horse"})
    assert r.status_code == 200
    assert client.get("/api/auth/me").status_code == 200


def test_duplicate_email_rejected(client):
    body = {"fullName": "A", "email": "dup@example.com", "password": "password123"}
    assert client.post("/api/auth/signup", json=body).status_code == 201
    r = client.post("/api/auth/signup", json=body)
    assert r.status_code == 409 and "already exists" in r.json()["detail"]


def test_wrong_password_is_checked(client):
    client.post("/api/auth/signup", json={"fullName": "B", "email": "b@example.com", "password": "password123"})
    client.post("/api/auth/logout")
    r = client.post("/api/auth/login", json={"email": "b@example.com", "password": "WRONG-password"})
    assert r.status_code == 401
    unknown = client.post("/api/auth/login", json={"email": "nobody@example.com", "password": "whatever1"})
    assert unknown.status_code == 401
    assert unknown.json()["detail"] == r.json()["detail"]             # no account enumeration


def test_login_lockout_after_repeated_failures(client):
    client.post("/api/auth/signup", json={"fullName": "C", "email": "c@example.com", "password": "password123"})
    for _ in range(5):
        assert client.post("/api/auth/login", json={"email": "c@example.com", "password": "bad"}).status_code == 401
    assert client.post("/api/auth/login", json={"email": "c@example.com", "password": "password123"}).status_code == 429


def test_signup_validation(client):
    assert client.post("/api/auth/signup", json={"fullName": "D", "email": "not-an-email", "password": "password123"}).status_code == 422
    r = client.post("/api/auth/signup", json={"fullName": "D", "email": "d@example.com", "password": "short"})
    assert r.status_code == 422 and isinstance(r.json()["detail"], str)


def test_password_not_stored_in_plain_text(client):
    import sqlite3
    from app import config
    client.post("/api/auth/signup", json={"fullName": "E", "email": "e@example.com", "password": "plain-secret-1"})
    row = sqlite3.connect(config.DB_PATH).execute("SELECT password_hash FROM users WHERE email='e@example.com'").fetchone()
    assert row[0].startswith("scrypt$") and "plain-secret-1" not in row[0]


# ------------------------------------------------------------ predictions
def test_prediction_requires_login(client):
    assert client.post("/api/predictions", json=HEALTHY).status_code == 401
    assert client.get("/api/predictions").status_code == 401
    assert client.get("/api/dashboard").status_code == 401


def test_prediction_shape_and_sanity(logged_in):
    client, _ = logged_in
    low = client.post("/api/predictions", json=HEALTHY)
    high = client.post("/api/predictions", json=RISKY)
    assert low.status_code == 201 and high.status_code == 201
    low, high = low.json(), high.json()

    for key in ("id", "createdAt", "riskLevel", "riskScore", "confidence", "meaning", "riskLevels",
                "factorsRaising", "factorsLowering", "recommendations", "answersReadable", "disclaimer"):
        assert key in low
    assert low["riskLevel"] in ("Low", "Moderate", "High", "Very high")
    assert 0 <= low["riskScore"] <= 100 and 50 <= low["confidence"] <= 100

    # A healthy young adult must score clearly lower than an older high-risk profile
    assert low["riskScore"] < high["riskScore"]
    assert low["riskLevel"] == "Low"
    assert high["riskLevel"] in ("High", "Very high")

    raising = {f["feature"] for f in high["factorsRaising"]}
    assert raising & {"HighBP", "GenHlth", "BMI", "Age", "HighChol", "DiffWalk"}
    assert all(f["impact"] > 0 for f in high["factorsRaising"])
    assert all(f["impact"] < 0 for f in high["factorsLowering"])
    assert len(high["allFactors"]) == 21
    shown = {f["feature"] for f in high["factorsRaising"] + high["factorsLowering"]}
    assert not shown & {"Education", "Income"}                          # socioeconomic proxies hidden

    assert high["recommendations"][0]["id"] == "test"                   # blood test first for high risk
    assert 1 <= len(high["recommendations"]) <= 4


def test_validation_rejects_bad_input(logged_in):
    client, _ = logged_in
    for bad in ({**HEALTHY, "Age": 14}, {**HEALTHY, "BMI": 5}, {**HEALTHY, "HighBP": 2},
                {**HEALTHY, "MentHlth": 31}, {k: v for k, v in HEALTHY.items() if k != "Income"}):
        r = client.post("/api/predictions", json=bad)
        assert r.status_code == 422, bad
        assert isinstance(r.json()["detail"], str)


def test_history_dashboard_and_isolation(client_factory):
    a, b = client_factory(), client_factory()
    a.post("/api/auth/signup", json={"fullName": "A", "email": "hist-a@example.com", "password": "password123"})
    b.post("/api/auth/signup", json={"fullName": "B", "email": "hist-b@example.com", "password": "password123"})

    assert a.get("/api/predictions/latest").status_code == 404
    assert a.get("/api/dashboard").json() == {"hasResult": False, "total": 0, "latest": None, "trend": [], "changeSincePrevious": None}

    first = a.post("/api/predictions", json=RISKY).json()
    second = a.post("/api/predictions", json=HEALTHY).json()

    hist = a.get("/api/predictions").json()
    assert hist["total"] == 2 and [i["id"] for i in hist["items"]] == [second["id"], first["id"]]   # newest first

    assert a.get("/api/predictions/latest").json()["id"] == second["id"]
    dash = a.get("/api/dashboard").json()
    assert dash["hasResult"] and dash["total"] == 2
    assert [t["id"] for t in dash["trend"]] == [first["id"], second["id"]]                      # oldest -> newest
    assert dash["changeSincePrevious"] < 0                                                       # got healthier

    # user B must not see or delete user A's data
    assert b.get("/api/predictions").json()["total"] == 0
    assert b.get(f"/api/predictions/{first['id']}").status_code == 404
    assert b.delete(f"/api/predictions/{first['id']}").status_code == 404

    assert a.get(f"/api/predictions/{first['id']}").json()["answers"]["Age"] == RISKY["Age"]
    assert a.delete(f"/api/predictions/{first['id']}").status_code == 204
    assert a.get("/api/predictions").json()["total"] == 1


# ------------------------------------------------------------------- meta
def test_public_endpoints_and_frontend(client):
    assert client.get("/api/health").json() == {"status": "ok", "modelLoaded": True}
    info = client.get("/api/model/info").json()
    assert info["testMetrics"]["f1_macro"] > 0.4 and len(info["featureImportance"]) == 21
    assert client.get("/", follow_redirects=False).status_code in (302, 307)
    assert client.get("/login.html").status_code == 200
    assert client.get("/api/health").headers["cache-control"] == "no-store"


# ------------------------------------------------------------------ regression
def test_db_connection_can_cross_threads(tmp_path, monkeypatch):
    """FastAPI may run get_db and the endpoint on different threads (this used to cause random 500s)."""
    import threading
    from app import config, db
    monkeypatch.setattr(config, "DB_PATH", tmp_path / "t.db")
    conn = db.connect()
    errors = []
    t = threading.Thread(target=lambda: errors.append(None) if conn.execute("SELECT 1").fetchone() else None)
    try:
        t.start(); t.join()
    finally:
        conn.close()
    assert errors == [None]
