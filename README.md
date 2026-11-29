# TagLens

A web photo library that tags uploaded images with AI so you can find them by what's in them.

- **Sprint 1** (16–20 Nov 2026): accounts, upload and the gallery.
- **Sprint 2** (20–29 Nov 2026): AI auto-tagging, adding, editing and removing tags, search and filter by tag.
- **Sprint 3** (28 Nov – 1 Dec 2026): delete a photo, tagging status and AI retry, password reset.
- **Still in the backlog:** albums, share links, dashboard, integration tests, responsive layout, fallback AI model.

- **Backend:** Python 3.14, Flask, SQLite, Pillow (`backend/`)
- **AI tagging:** CLIP ViT-B/32 (LAION, MIT licence) run locally with PyTorch and Hugging Face Transformers
- **Frontend:** React 19 with Vite and React Router (`frontend/`)
- **Tests:** pytest for the backend, Vitest for the frontend

Keep the project in a folder whose path has no `#` in it. Vite and Python virtual environments both break on a `#` in the path.

## Requirements

**Software** (all free)

| Needed | Version |
|---|---|
| Python | 3.14 |
| Node.js and npm | Node 22, 24 or 26+ (25 works with an npm warning) |
| Git | any recent version |
| Web browser | a current Chrome, Edge, Firefox or Safari (tested in a Chromium-based browser) |
| Ports | 5001 (backend) and 5173 (frontend) must be free |

Tested on macOS (Apple silicon) with Python 3.14.6 and Node 25.2.1. Windows and Linux have not been tested; the steps are the same except for the virtual-environment path (`.venv\Scripts\python` on Windows).
Internet is needed the first time only (packages and the 605 MB AI model). After that the app runs offline.

**Computer**

| | Minimum | Recommended |
|---|---|---|
| Memory (RAM) | 4 GB (1 GB with AI tagging switched off) | 8 GB or more |
| Free disk space | 4 GB (1 GB with AI off) | 6 GB or more |
| CPU | 2 cores | 4 cores or more |

Measured on the test machine (16 GB RAM, 10 cores): the AI model uses about **880 MB of memory** once loaded. The first photo after a server start takes about 3.7 s while the model loads, then each photo takes about 0.03 s. Disk use: Python packages about 1.0 GB (about 50 MB without the AI libraries), AI model about 0.6 GB, frontend packages about 80 MB.
The minimum figures are estimates with a safety margin; they were not tested on a machine that small.

**Limits of the app (what it is built and tested for)**

- Image types: JPG, PNG, WebP. Up to **10 MB per image** and **20 images per upload**.
- Library size: search was tested with **500 images** and answers in under 2 seconds. Larger libraries have not been tested.
- AI tags: 3 to 6 per photo, chosen from a fixed list of about 276 words (`backend/taglens/labels.py`). One photo is tagged at a time.
- Users: built for a handful of users on one machine (SQLite database, single backend process). It is not set up for a public website.
- Password reset: there is no email server, so the reset link is written to `backend/instance/reset_links.log`. Open that file to get the link.

## Run it locally

Install the software above first.

**1. Backend** (runs on http://127.0.0.1:5001):

```bash
cd backend
python3.14 -m venv .venv
.venv/bin/pip install -r requirements.txt
.venv/bin/python run.py
```

The database (`backend/instance/taglens.db`) and the uploads folder are created on first start. Port 5001 is used because macOS's AirPlay Receiver often holds 5000.

**AI model (first run):** the first time a photo is tagged, the app downloads the CLIP model, about **605 MB**, into `~/.cache/huggingface`. After that it's loaded from disk: the first upload after each server start waits a few seconds while the model loads, then each photo takes well under a second. To run fully offline once it's downloaded (for example at the demo), start the backend with `HF_HUB_OFFLINE=1`. To switch AI tagging off, use `TAGLENS_TAGGER=none`.

The model version is pinned in `backend/taglens/tagging.py`, and only safe `.safetensors` weights are loaded.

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

Test names start with the Jira key they cover, for example `test_ts9_duplicate_email_is_rejected` covers TS-9. The backend tests use a fake tagger, so they never load the model.

One test runs the real CLIP model and is skipped unless you ask for it. It checks that every image gets at least 3 tags in under 5 seconds (SMART objective 2). If you put your own photos in a `demo-photos/` folder at the project root (it's kept out of git), the test uses up to 10 of them:

```bash
cd backend && TAGLENS_REAL_MODEL=1 .venv/bin/pytest -s tests/test_tagging.py -k real_model
```

### Automated tests on GitHub

`.github/workflows/tests.yml` runs both test suites on every push and pull request. It does not install PyTorch or the AI model, because the tests use a fake tagger (a stand-in class in `backend/tests/conftest.py` that returns the same three tags, dog, park and grass, instantly, so tests are fast and need no download). If the repository has a secret called `ZEPHYR_API_TOKEN`, a push to `main` also records the results in Zephyr as a new cycle, "CI run <number>".

Saved results for each sprint are in `docs/test-results/`. `tools/zephyr/` has the script that loads the test cases and results into Zephyr (see its docstring).

## How it fits together

| Part | File | Jira |
|---|---|---|
| Register, log in, log out, current user | `backend/taglens/auth.py` | TS-9, TS-10, TS-11 |
| Upload, gallery, image and thumbnail files, search and filter | `backend/taglens/images.py` | TS-13, TS-14, TS-15, TS-23, TS-24 |
| AI tagging in a background worker, the model, tag choice | `backend/taglens/tagging.py` | TS-17, TS-30 |
| The words the AI can choose from | `backend/taglens/labels.py` | TS-17 |
| Add, rename and remove tags, the user's tag list | `backend/taglens/tags.py` | TS-20, TS-21, TS-22, TS-24 |
| Database tables | `backend/taglens/schema.sql` | TS-33 |
| App set-up, limits, no-cache header | `backend/taglens/__init__.py` | TS-33, TS-11 |
| Log in and sign-up page | `frontend/src/pages/AuthForm.jsx` | TS-9, TS-10 |
| Gallery, upload button, search and filter, full-image view | `frontend/src/pages/Gallery.jsx` | TS-13, TS-14, TS-15, TS-23, TS-24 |
| Tag panel (add, rename, remove) | `frontend/src/components/TagPanel.jsx` | TS-20, TS-21, TS-22 |
| Route guard (checks the session on every page change) | `frontend/src/App.jsx` | TS-10, TS-11 |

Rules the code enforces:

- Passwords are hashed with Werkzeug and must be at least 8 characters.
- Only JPG, PNG and WebP images are accepted. The type is checked by opening the file with Pillow, not by its extension.
- Each file can be up to 10 MB, with up to 20 files per upload. In a batch, one bad file doesn't stop the others.
- Files are saved under random names in a folder per user. Images and thumbnails are only served to their owner; anyone else gets a 404.
- Uploads return straight away. A background worker then tags each image: `tag_status` goes `processing` → `tagged`, or `not tagged` if the model fails (the photo is still kept). Anything left `processing` when the server stops is reset on the next start.
- Every image gets at least 3 AI tags. It gets more (up to 6) only when the model is clearly sure, so most images get 3. Each AI tag keeps its score, which shows how that word ranked against the others, not how certain the model is. The AI can only pick words from `labels.py`.
- Tags are trimmed and lower-case, can't contain commas, and an image can't have the same tag twice. A tag you add or fix is yours (`manual`) and the AI never overwrites it.
- Search matches whole tags, not parts of words. Choosing several tags shows only photos that have all of them.
