# PEP Brands FDE Technical Assignment — PO Management App

**Admission Number:** 23JE0875
**Full Name:** Sarath Pandranki

**Live Frontend URL:** https://23je0875mcaffeinefde.vercel.app
**Live Backend URL:** https://pep-po-api-8isb.onrender.com

## Test accounts

| Username   | Password        | Roles          |
|------------|-----------------|----------------|
| creator1   | ChangeMe123!    | Creator        |
| creator2   | ChangeMe123!    | Creator        |
| approver1  | ChangeMe123!    | Approver       |
| lead1      | ChangeMe123!    | Creator+Approver |

(Password is set by `SEED_USER_PASSWORD` when running `scripts/seed_users.py`.)

## What this is

A web app that replaces the email/spreadsheet purchase-order workflow:

- Login with username/email + password (bcrypt-hashed, JWT sessions).
- Role-based access: **Creators** raise and submit POs; **Approvers** approve/reject.
- Status flow `DRAFT → SUBMITTED → APPROVED` and `DRAFT → SUBMITTED → REJECTED → SUBMITTED`.
- Server-enforced rules: nobody approves their own PO, approvers can't edit, creators see only their own POs, rejection needs a reason, approved POs are immutable, duplicate PO numbers rejected by a DB unique constraint.
- Append-only action history on every PO.
- PDF upload with deterministic text-layer extraction (PyMuPDF) filling an editable review form; financial checks (qty×price=line total, lines sum=PO total, ±₹1) re-run on the server at submit time.
- Original PDFs stored in Supabase Storage (private bucket); a local-disk fallback exists for development only.

## Tech stack

- **Frontend:** React 18, TypeScript, Vite, Tailwind CSS, React Router, Axios.
- **Backend:** Python, FastAPI, SQLAlchemy, Pydantic, PyJWT, bcrypt, PyMuPDF.
- **Database:** PostgreSQL (Supabase/Neon) in production; SQLite only for local dev/tests.
- **Storage:** Supabase Storage (`po-pdfs` bucket).
- **Deploy:** Vercel (frontend), Render free tier (backend).

## Architecture

```
Browser (React SPA, Vercel)
   │  HTTPS + JWT bearer token
   ▼
FastAPI backend (Render)
   ├──► PostgreSQL (Supabase/Neon)  — users, POs, line items, action history
   └──► Supabase Storage            — original PO PDFs
```

### Request journey (Upload → response)

1. Creator picks a PDF on `/upload`; browser POSTs `multipart/form-data` to `POST /purchase-orders/upload` with the JWT in the `Authorization` header.
2. FastAPI validates type (`.pdf`) and size (≤5 MB), reads bytes, and `app/services/pdf_extractor.py` opens the PDF with PyMuPDF and pulls the text layer.
3. The extractor parses header fields (PO number, date, vendor, total) and line items (SKU, description, qty, unit price, line total) with regexes tolerant of label/date/money-format variants. Garbled text layers are detected via a printable-character ratio and yield `readable=false` — no garbage is put in the form.
4. The PDF bytes are stored via `app/services/storage.py` → Supabase Storage (or `./storage` in dev); the storage path is returned to the browser.
5. The review form (`/pos/new`) is pre-filled; the creator corrects anything and saves → `POST /purchase-orders` creates a DRAFT (PO number uniqueness checked + DB unique constraint).
6. On `POST /purchase-orders/{id}/submit`, the server re-runs all financial checks (`app/services/validation.py`), rejects duplicates, flips status to SUBMITTED and writes an action-history row — all in one transaction.
7. An approver (never the creator) calls `/approve` or `/reject`; the status change is an atomic `UPDATE ... WHERE status='SUBMITTED'` so two concurrent decisions can't both succeed, and a history row is appended.
8. Responses are JSON; the frontend re-fetches the PO and history to render the detail page.

## Database schema

- **users** — id, username (unique), email (unique), password_hash, roles (CSV), created_at
- **purchase_orders** — id, po_number (**UNIQUE**), po_date, vendor_name, vendor_address, document_total (Numeric), calculated_total, totals_match, status, creator_id (FK), pdf_storage_path, extraction_method, created_at, updated_at
- **line_items** — id, purchase_order_id (FK, cascade), sku, description, quantity, unit_price, line_total (all Numeric)
- **action_history** — id, purchase_order_id (FK), user_id (FK), action, previous_status, new_status, remark, created_at — append-only, no update/delete endpoints

Money is stored as `Numeric(14,2)` (never float); dates as ISO `YYYY-MM-DD`.

## PDF extraction levels

- **L1 (works):** digital PDFs → PO number, date, vendor, PO total, extraction method saved, editable review form.
- **L2 (works):** line items incl. multi-line descriptions (continuation lines handled), label variants (`PO Number`, `P.O. #`, `Order No.`), date formats (`15-11-2026`, `20.11.2026`, `15 Nov 2026`), money formats (`₹1,24,500.00`, `Rs. 124500`, `INR 1,24,500`, `124,500`).
- **Unreadable PDFs:** detected by text-layer presence + printable-character ratio; the UI shows "can't be read automatically" and allows manual entry. Verified with `sample_4_garbled.pdf`.
- **OCR (optional challenge):** not implemented. To add it: render pages with PyMuPDF (`page.get_pixmap`), run Tesseract/EasyOCR, then feed the OCR text into the same parser and checks.

## Permission checks (where they live)

All in `backend/app/routers/purchase_orders.py` + `backend/app/deps.py`:

- **401** — `get_current_user` (missing/invalid JWT) on every protected route.
- **403** — `require_approver` for approve/reject; self-approval/self-rejection blocked (`creator_id == user.id`); approver edit attempts blocked.
- **404** — non-owner non-approver opening another creator's PO (chosen over 403 to avoid leaking PO existence).
- **409** — second approve/reject, editing SUBMITTED/APPROVED PO, duplicate PO number.
- **422** — rejection without reason; submit blocked by financial validation errors.

## Local setup

```bash
# Backend
cd backend
python -m venv .venv && .venv\Scripts\activate   # Windows
pip install -r requirements.txt
cp ..\.env.example .env   # then edit: sqlite is fine for local dev
python ../scripts/seed_users.py
uvicorn app.main:app --reload --port 8000

# Frontend
cd frontend
npm install
npm run dev   # http://localhost:5173 (proxies /api -> :8000)
```

## Environment variables

See `.env.example`. Backend: `DATABASE_URL`, `JWT_SECRET`, `CORS_ORIGINS`, `SUPABASE_URL`, `SUPABASE_SERVICE_KEY`, `SUPABASE_BUCKET`, `MAX_PDF_SIZE_MB`, `SEED_USER_PASSWORD`. Frontend: `VITE_API_URL`.

## Deployment

- **Backend (Render):** `render.yaml` blueprint — set `DATABASE_URL` (Neon/Supabase Postgres), `JWT_SECRET`, `CORS_ORIGINS` (your Vercel URL), Supabase vars. Run `scripts/seed_users.py` once (e.g. via Render shell or locally against the prod DB).
- **Frontend (Vercel):** import repo, set `VITE_API_URL=https://<render-app>.onrender.com`, deploy.
- **Database:** create a free Postgres project on Supabase or Neon; run `Base.metadata.create_all` (automatic on startup) or `alembic`/manual DDL.
- **Storage:** create a private Supabase Storage bucket named `po-pdfs`; the service-role key is used server-side only.

## API summary

`POST /auth/login` · `GET /auth/me` · `GET /health` ·
`POST /purchase-orders` · `GET /purchase-orders` · `GET /purchase-orders/{id}` ·
`PUT /purchase-orders/{id}` · `POST /purchase-orders/{id}/submit` ·
`POST /purchase-orders/{id}/approve` · `POST /purchase-orders/{id}/reject` ·
`GET /purchase-orders/{id}/history` · `GET /purchase-orders/{id}/pdf` ·
`POST /purchase-orders/upload`

Interactive docs at `/docs` when the backend is running.

## Testing

```bash
cd backend
pytest tests -q
```

32 tests cover: login (valid/invalid/missing/bad token), creator isolation, approver rules, self-approval block (incl. lead1), full workflow, rejection reason, resubmission, immutability, double-approve 409, duplicate PO 409, financial validation, and all four sample PDFs.

## Known limitations

- Approvers can view all POs (including others' drafts) for oversight; creators see only their own. Documented choice — tighten to SUBMITTED-only if required.
- PDF re-upload on edit is not supported (PDF attaches at creation).
- OCR for scanned PDFs not implemented (optional challenge).
- Render free tier sleeps when idle; Supabase free projects pause after ~1 week inactivity.

## Future improvements

- OCR via Tesseract for scanned POs; confidence scoring.
- Email notifications on submit/approve/reject.
- Pagination + filters on PO lists.
- Alembic migrations instead of `create_all`.
