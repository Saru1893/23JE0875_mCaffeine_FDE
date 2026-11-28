"""Role-based authorization and workflow tests."""
import pytest

from conftest import make_po


def _create(client, headers, po_number):
    r = make_po(client, headers, po_number=po_number)
    assert r.status_code == 201, r.text
    return r.json()


# ---------- Authorization ----------

def test_creator_sees_only_own_pos(client, auth):
    _create(client, auth["creator1"], "PO-A1")
    _create(client, auth["creator2"], "PO-A2")
    r1 = client.get("/purchase-orders", headers=auth["creator1"])
    nums1 = {p["po_number"] for p in r1.json()}
    assert "PO-A1" in nums1 and "PO-A2" not in nums1
    r2 = client.get("/purchase-orders", headers=auth["creator2"])
    nums2 = {p["po_number"] for p in r2.json()}
    assert "PO-A2" in nums2 and "PO-A1" not in nums2


def test_creator_cannot_open_other_creators_po(client, auth):
    po = _create(client, auth["creator1"], "PO-B1")
    r = client.get(f"/purchase-orders/{po['id']}", headers=auth["creator2"])
    assert r.status_code in (403, 404)  # we chose 404


def test_creator_cannot_approve(client, auth):
    po = _create(client, auth["creator1"], "PO-B2")
    client.post(f"/purchase-orders/{po['id']}/submit", headers=auth["creator1"])
    r = client.post(f"/purchase-orders/{po['id']}/approve", headers=auth["creator1"], json={})
    assert r.status_code == 403


def test_approver_cannot_approve_own_po(client, auth):
    # lead1 has both roles; create + submit own PO, then try to approve it
    po = _create(client, auth["lead1"], "PO-B3")
    client.post(f"/purchase-orders/{po['id']}/submit", headers=auth["lead1"])
    r = client.post(f"/purchase-orders/{po['id']}/approve", headers=auth["lead1"], json={})
    assert r.status_code == 403


def test_approver_cannot_reject_own_po(client, auth):
    po = _create(client, auth["lead1"], "PO-B4")
    client.post(f"/purchase-orders/{po['id']}/submit", headers=auth["lead1"])
    r = client.post(f"/purchase-orders/{po['id']}/reject", headers=auth["lead1"],
                    json={"reason": "nope"})
    assert r.status_code == 403


def test_approver_sees_submitted_from_all_creators(client, auth):
    po = _create(client, auth["creator1"], "PO-B5")
    client.post(f"/purchase-orders/{po['id']}/submit", headers=auth["creator1"])
    r = client.get("/purchase-orders", headers=auth["approver1"])
    assert any(p["po_number"] == "PO-B5" for p in r.json())


def test_approver_cannot_edit(client, auth):
    po = _create(client, auth["creator1"], "PO-B6")
    r = client.put(f"/purchase-orders/{po['id']}", headers=auth["approver1"],
                   json={"vendor_name": "Hacked"})
    assert r.status_code == 403


# ---------- Workflow ----------

def test_full_approve_flow(client, auth):
    po = _create(client, auth["creator1"], "PO-C1")
    assert po["status"] == "DRAFT"
    r = client.post(f"/purchase-orders/{po['id']}/submit", headers=auth["creator1"])
    assert r.json()["status"] == "SUBMITTED"
    r = client.post(f"/purchase-orders/{po['id']}/approve", headers=auth["approver1"], json={})
    assert r.json()["status"] == "APPROVED"


def test_reject_requires_reason(client, auth):
    po = _create(client, auth["creator1"], "PO-C2")
    client.post(f"/purchase-orders/{po['id']}/submit", headers=auth["creator1"])
    r = client.post(f"/purchase-orders/{po['id']}/reject", headers=auth["approver1"], json={})
    assert r.status_code == 422
    r = client.post(f"/purchase-orders/{po['id']}/reject", headers=auth["approver1"],
                    json={"reason": "   "})
    assert r.status_code == 422


def test_reject_with_reason_and_resubmit(client, auth):
    po = _create(client, auth["creator1"], "PO-C3")
    client.post(f"/purchase-orders/{po['id']}/submit", headers=auth["creator1"])
    r = client.post(f"/purchase-orders/{po['id']}/reject", headers=auth["approver1"],
                    json={"reason": "Wrong vendor"})
    assert r.json()["status"] == "REJECTED"
    # edit rejected PO
    r = client.put(f"/purchase-orders/{po['id']}", headers=auth["creator1"],
                   json={"vendor_name": "Fixed Vendor"})
    assert r.status_code == 200
    # resubmit same PO (no new PO created)
    r = client.post(f"/purchase-orders/{po['id']}/submit", headers=auth["creator1"])
    assert r.json()["status"] == "SUBMITTED"
    hist = client.get(f"/purchase-orders/{po['id']}/history", headers=auth["creator1"]).json()
    actions = [h["action"] for h in hist]
    assert "RESUBMITTED" in actions and "REJECTED" in actions


def test_submitted_po_locked(client, auth):
    po = _create(client, auth["creator1"], "PO-C4")
    client.post(f"/purchase-orders/{po['id']}/submit", headers=auth["creator1"])
    r = client.put(f"/purchase-orders/{po['id']}", headers=auth["creator1"],
                   json={"vendor_name": "X"})
    assert r.status_code == 409


def test_approved_po_immutable(client, auth):
    po = _create(client, auth["creator1"], "PO-C5")
    client.post(f"/purchase-orders/{po['id']}/submit", headers=auth["creator1"])
    client.post(f"/purchase-orders/{po['id']}/approve", headers=auth["approver1"], json={})
    r = client.put(f"/purchase-orders/{po['id']}", headers=auth["creator1"],
                   json={"vendor_name": "X"})
    assert r.status_code == 409
    r = client.post(f"/purchase-orders/{po['id']}/reject", headers=auth["approver1"],
                    json={"reason": "late"})
    assert r.status_code == 409


def test_double_approve_fails(client, auth):
    po = _create(client, auth["creator1"], "PO-C6")
    client.post(f"/purchase-orders/{po['id']}/submit", headers=auth["creator1"])
    client.post(f"/purchase-orders/{po['id']}/approve", headers=auth["approver1"], json={})
    r = client.post(f"/purchase-orders/{po['id']}/approve", headers=auth["approver1"], json={})
    assert r.status_code == 409


def test_approve_draft_fails(client, auth):
    po = _create(client, auth["creator1"], "PO-C7")
    r = client.post(f"/purchase-orders/{po['id']}/approve", headers=auth["approver1"], json={})
    assert r.status_code == 409


def test_duplicate_po_number_rejected(client, auth):
    _create(client, auth["creator1"], "PO-DUP")
    r = make_po(client, auth["creator2"], po_number="PO-DUP")
    assert r.status_code == 409
    assert "already exists" in r.json()["detail"]


def test_history_append_only_visible(client, auth):
    po = _create(client, auth["creator1"], "PO-C8")
    client.post(f"/purchase-orders/{po['id']}/submit", headers=auth["creator1"])
    client.post(f"/purchase-orders/{po['id']}/approve", headers=auth["approver1"], json={})
    hist = client.get(f"/purchase-orders/{po['id']}/history", headers=auth["creator1"]).json()
    assert [h["action"] for h in hist] == ["CREATED", "SUBMITTED", "APPROVED"]
    # no update/delete endpoints exist
    assert client.put(f"/purchase-orders/{po['id']}/history/1",
                      headers=auth["creator1"], json={}).status_code in (404, 405)
    assert client.delete(f"/purchase-orders/{po['id']}/history/1",
                         headers=auth["creator1"]).status_code in (404, 405)
