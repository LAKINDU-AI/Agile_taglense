# TagLens

A web photo library that tags uploaded images with AI so you can find them by what's in them.

Sprint 1 (TS Sprint 1, 16–22 Nov 2026) covers accounts, upload and the gallery. AI tagging, tag editing and search come in Sprint 2.

- **Backend:** Python 3.14, Flask, SQLite, Pillow (`backend/`)
- **Frontend:** React 19 with Vite and React Router (`frontend/`)
- **Tests:** pytest for the backend, Vitest for the frontend

Keep the project in a folder whose path has no `#` in it. Vite and Python virtual environments both break on a `#` in the path.

## Run it locally

You need Python 3.14 and Node.js 22, 24 or 26+. Node 25 works but npm will warn about it.

**1. Backend** (runs on http://127.0.0.1:5001):

```bash
cd backend
python3.14 -m venv .venv
.venv/bin/pip install -r requirements.txt
.venv/bin/python run.py
```

The database (`backend/instance/taglens.db`) and the uploads folder are created on first start. Port 5001 is used because macOS's AirPlay Receiver often holds 5000.

**2. Frontend** (runs on http://localhost:5173), in a second terminal:

```bash
cd frontend
npm install
npm run dev
```

Open http://localhost:5173. Vite forwards `/api` requests to Flask, so the login cookie works without any CORS set-up.

## Run the tests

```bash
cd backend && .venv/bin/pytest -q
cd frontend && npm test
```

Test names start with the Jira key they cover, for example `test_ts9_duplicate_email_is_rejected` covers TS-9.

## How it fits together

| Part | File | Jira |
|---|---|---|
| Register, log in, log out, current user | `backend/taglens/auth.py` | TS-9, TS-10, TS-11 |
| Upload, gallery, image and thumbnail files | `backend/taglens/images.py` | TS-13, TS-14, TS-15 |
| Database tables | `backend/taglens/schema.sql` | TS-33 |
| App set-up, limits, no-cache header | `backend/taglens/__init__.py` | TS-33, TS-11 |
| Log in and sign-up page | `frontend/src/pages/AuthForm.jsx` | TS-9, TS-10 |
| Gallery, upload button, full-image view | `frontend/src/pages/Gallery.jsx` | TS-13, TS-14, TS-15 |
| Route guard (checks the session on every page change) | `frontend/src/App.jsx` | TS-10, TS-11 |

Rules the code enforces:

- Passwords are hashed with Werkzeug and must be at least 8 characters.
- Only JPG, PNG and WebP images are accepted. The type is checked by opening the file with Pillow, not by its extension.
- Each file can be up to 10 MB, with up to 20 files per upload. In a batch, one bad file doesn't stop the others.
- Files are saved under random names in a folder per user. Images and thumbnails are only served to their owner; anyone else gets a 404.
- Every image has a `tag_status`, which starts as `not tagged`. Sprint 2's AI tagging (TS-17) will fill it in.
