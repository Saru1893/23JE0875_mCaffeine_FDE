import os
import sys
import tempfile

# Must be set BEFORE importing the app (config reads env at import time)
_TEST_DB = os.path.join(tempfile.mkdtemp(), "test.db")
os.environ["DATABASE_URL"] = f"sqlite:///{_TEST_DB}"
os.environ["JWT_SECRET"] = "test-secret-key"
os.environ["STORAGE_LOCAL_DIR"] = os.path.join(tempfile.mkdtemp(), "storage")
os.environ["SEED_USER_PASSWORD"] = "TestPass123!"

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "backend"))

import pytest  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402

from app.database import Base, SessionLocal, engine  # noqa: E402
from app.main import app  # noqa: E402
from app.models import User  # noqa: E402
from app.utils.security import hash_password  # noqa: E402

SAMPLES_DIR = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
PASSWORD = "TestPass123!"


@pytest.fixture(scope="session", autouse=True)
def _create_tables():
    Base.metadata.create_all(bind=engine)
    yield


@pytest.fixture(scope="session")
def client():
    with TestClient(app) as c:
        yield c


@pytest.fixture(scope="session")
def users(client):
    db = SessionLocal()
    try:
        pw = hash_password(PASSWORD)
        specs = [
            ("creator1", "c1@pep.test", "CREATOR"),
            ("creator2", "c2@pep.test", "CREATOR"),
            ("approver1", "a1@pep.test", "APPROVER"),
            ("lead1", "l1@pep.test", "CREATOR,APPROVER"),
        ]
        for u, e, r in specs:
            if not db.query(User).filter(User.username == u).first():
                db.add(User(username=u, email=e, password_hash=pw, roles=r))
        db.commit()
    finally:
        db.close()
    return specs


def login(client, username):
    r = client.post("/auth/login", json={"username": username, "password": PASSWORD})
    assert r.status_code == 200, r.text
    return {"Authorization": f"Bearer {r.json()['access_token']}"}


@pytest.fixture()
def auth(users, client):
    return {
        "creator1": login(client, "creator1"),
        "creator2": login(client, "creator2"),
        "approver1": login(client, "approver1"),
        "lead1": login(client, "lead1"),
    }


def make_po(client, headers, po_number="PO-T-001", document_total="1000.00",
            line_items=None, vendor="Test Vendor"):
    if line_items is None:
        line_items = [{
            "sku": "SKU-1", "description": "Item", "quantity": "10",
            "unit_price": "100.00", "line_total": "1000.00",
        }]
    payload = {
        "po_number": po_number, "po_date": "2026-11-15",
        "vendor_name": vendor, "document_total": document_total,
        "line_items": line_items,
    }
    return client.post("/purchase-orders", json=payload, headers=headers)
