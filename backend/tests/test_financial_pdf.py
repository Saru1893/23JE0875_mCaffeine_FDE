"""Financial validation + PDF extraction tests using the four sample PDFs."""
import os

import pytest

from conftest import SAMPLES_DIR, make_po


def _sample(name):
    with open(os.path.join(SAMPLES_DIR, name), "rb") as f:
        return f.read()


# ---------- Financial validation ----------

def test_line_math_mismatch_blocks_submit(client, auth):
    items = [{
        "sku": "X-1", "description": "Bad", "quantity": "10",
        "unit_price": "100.00", "line_total": "900.00",  # 10*100 != 900
    }]
    r = make_po(client, auth["creator1"], po_number="PO-V1", document_total="900.00",
                line_items=items)
    assert r.status_code == 201
    r = client.post(f"/purchase-orders/{r.json()['id']}/submit", headers=auth["creator1"])
    assert r.status_code == 422
    assert any("line_total" in i["field"] for i in r.json()["detail"]["issues"])


def test_po_total_mismatch_blocks_submit(client, auth):
    items = [{
        "sku": "X-1", "description": "Ok", "quantity": "10",
        "unit_price": "100.00", "line_total": "1000.00",
    }]
    r = make_po(client, auth["creator1"], po_number="PO-V2", document_total="5000.00",
                line_items=items)
    r = client.post(f"/purchase-orders/{r.json()['id']}/submit", headers=auth["creator1"])
    assert r.status_code == 422
    assert any(i["field"] == "document_total" for i in r.json()["detail"]["issues"])


def test_no_line_items_warns_but_shows_message(client, auth):
    r = make_po(client, auth["creator1"], po_number="PO-V3", document_total="100.00",
                line_items=[])
    po = r.json()
    assert any(i["message"] == "Line items not checked" for i in po["validation"])


def test_positive_qty_price_required(client, auth):
    items = [{
        "sku": "X-1", "description": "Bad", "quantity": "0",
        "unit_price": "100.00", "line_total": "0.00",
    }]
    r = make_po(client, auth["creator1"], po_number="PO-V4", document_total="0.01",
                line_items=items)
    # schema rejects non-positive quantity at creation
    assert r.status_code == 422


# ---------- PDF extraction ----------

def test_sample1_digital_extracts_all(client, auth):
    r = client.post("/purchase-orders/upload", headers=auth["creator1"],
                    files={"file": ("sample_1_digital.pdf", _sample("sample_1_digital.pdf"),
                                    "application/pdf")})
    assert r.status_code == 201, r.text
    j = r.json()
    assert j["readable"] is True
    assert j["extraction_method"] == "text_layer"
    ex = j["extracted"]
    assert ex["po_number"] == "PO-2026-001"
    assert ex["po_date"] == "2026-11-15"
    assert ex["vendor_name"] == "ABC Industries"
    assert ex["document_total"] == "254200.00"
    assert len(ex["line_items"]) == 5
    # wrapped description joined
    descs = " ".join(li["description"] for li in ex["line_items"])
    assert "Walnut Shell" in descs
    assert j["pdf_storage_path"].startswith("local:")


def test_sample2_mismatch_total(client, auth):
    r = client.post("/purchase-orders/upload", headers=auth["creator1"],
                    files={"file": ("sample_2_mismatch.pdf", _sample("sample_2_mismatch.pdf"),
                                    "application/pdf")})
    j = r.json()
    assert j["readable"] is True
    ex = j["extracted"]
    assert ex["po_number"] == "PO-2026-003"
    assert ex["po_date"] == "2026-11-20"  # 20.11.2026
    assert ex["document_total"] == "142500.00"
    # lines sum to 124500 -> totals_match False once PO is created
    items = [{
        "sku": li["sku"], "description": li["description"],
        "quantity": li["quantity"], "unit_price": li["unit_price"],
        "line_total": li["line_total"],
    } for li in ex["line_items"]]
    r2 = make_po(client, auth["creator1"], po_number=ex["po_number"],
                 document_total=ex["document_total"], line_items=items,
                 vendor=ex["vendor_name"] or "V")
    # PO-2026-003 may already exist from sample1? no—sample1 is PO-2026-001. ok.
    if r2.status_code == 409:
        pytest.skip("PO-2026-003 already exists in this test DB")
    po = r2.json()
    assert po["totals_match"] is False
    r3 = client.post(f"/purchase-orders/{po['id']}/submit", headers=auth["creator1"])
    assert r3.status_code == 422  # mismatch blocks submit


def test_sample3_duplicate_po_number(client, auth):
    # Upload sample1 then sample3 (same PO number) — creating second PO must 409
    up1 = client.post("/purchase-orders/upload", headers=auth["creator1"],
                      files={"file": ("s1.pdf", _sample("sample_1_digital.pdf"), "application/pdf")})
    ex1 = up1.json()["extracted"]
    items1 = [{
        "sku": li["sku"], "description": li["description"], "quantity": li["quantity"],
        "unit_price": li["unit_price"], "line_total": li["line_total"],
    } for li in ex1["line_items"]]
    r1 = make_po(client, auth["creator1"], po_number=ex1["po_number"],
                 document_total=ex1["document_total"], line_items=items1,
                 vendor=ex1["vendor_name"] or "V")
    assert r1.status_code == 201
    up3 = client.post("/purchase-orders/upload", headers=auth["creator1"],
                      files={"file": ("s3.pdf", _sample("sample_3_resent.pdf"), "application/pdf")})
    ex3 = up3.json()["extracted"]
    assert ex3["po_number"] == ex1["po_number"]
    items3 = [{
        "sku": li["sku"], "description": li["description"], "quantity": li["quantity"],
        "unit_price": li["unit_price"], "line_total": li["line_total"],
    } for li in ex3["line_items"]]
    r3 = make_po(client, auth["creator1"], po_number=ex3["po_number"],
                 document_total=ex3["document_total"], line_items=items3,
                 vendor=ex3["vendor_name"] or "V")
    assert r3.status_code == 409
    assert "already exists" in r3.json()["detail"]


def test_sample4_garbled_unreadable(client, auth):
    r = client.post("/purchase-orders/upload", headers=auth["creator1"],
                    files={"file": ("sample_4_garbled.pdf", _sample("sample_4_garbled.pdf"),
                                    "application/pdf")})
    assert r.status_code == 201
    j = r.json()
    assert j["readable"] is False
    assert j["extraction_method"] == "manual"
    assert j["message"]  # clear message shown to user
    assert j["extracted"]["po_number"] is None  # no garbage in the form
