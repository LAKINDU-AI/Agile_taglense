# TagLens demo script (about 8 minutes)

## 1. Intro (30 seconds)
"TagLens is a personal photo library that tags your photos with AI. You upload photos, the AI suggests tags such as *car*, *tank* or *sunset*, and you can fix them. Then you find any photo by searching or filtering on tags. We built it with Scrum in Jira, two sprints so far, and tested it with Zephyr."

**Problem it solves:** nobody sorts thousands of photos by hand. Automatic tags make them searchable, and manual editing keeps the user in control.

## 2. Sprint 1: foundation (done)
Goal: a user can sign up, log in and get photos into the library.
- Register, log in, log out (passwords hashed, session cookie).
- Upload one or many photos at once, with validation (type, size, broken files rejected per file, not for the whole batch).
- Thumbnails and a gallery showing only your own photos.
- Result: 28 automated tests, all passing, recorded in Zephyr.

## 3. Sprint 2: the AI part (done)
Goal: photos get tagged and can be found.
- **AI tagging** of every upload in the background (status: processing, tagged, not tagged).
- **Edit tags:** add, rename, remove. Your own edits are never overwritten by the AI.
- **Search and filter:** type a tag, or click several tag chips (photo must match all).
- Result: 66 backend + 8 frontend tests passing. One extra test runs the real AI model on the demo photos.

## 4. Remaining backlog (Sprint 3 and later)
Not built yet, so don't promise these:
- Delete photos
- Albums
- Share links
- Dashboard / library stats
- Password reset
- Retry button for photos the AI hasn't tagged
- Wider AI vocabulary

## 5. Tech stack
| Layer | What we use |
|---|---|
| Frontend | React 19, Vite 8, React Router 7 |
| Backend | Python 3.14, Flask 3.1 (REST API, session login) |
| Database | SQLite (WAL mode), tables: users, images, tags |
| Image handling | Pillow (validation, thumbnails) |
| AI | CLIP ViT-B/32 via PyTorch + Hugging Face Transformers, runs locally |
| Backend tests | pytest |
| Frontend tests | Vitest |
| Process | Scrum in Jira (sprints, story points, MoSCoW priorities) |
| Test management | Zephyr Scale in Jira, loaded by a script that calls its REST API |
| Source control | Git, GitHub (Agile_taglense) |

## 6. How the AI tagging works (good to explain)
- CLIP scores a photo against a fixed list of about 276 words (the "labels") and returns the closest matches. This is called zero-shot: no training on our side.
- We keep the top 3 always, plus up to 3 more if their score is 10% or higher.
- Runs in one background worker so uploads return straight away.
- Runs on the user's machine. Photos are never sent to an outside AI service.
- **Limit to admit:** it can only pick words in the list, and the percentage is a ranking against the other words, not true certainty.

## 7. Zephyr testing
- Every story has test cases linked to it in Jira, so you can trace story, test case and result.
- Cases are grouped in folders per epic and run in a test cycle.
- Sprint 1: 28 test cases, 3 folders, cycle TS-R1, 100% passed.
- Sprint 2: 47 test cases prepared, with results from the automated run. **Not loaded into Zephyr yet.** Load them before the demo if you can (command in the project notes), or say it is the next step.
- Test names map to Jira keys (TS-20 add tag, TS-21 edit tag, TS-22 remove tag), so results come from the real test run, not typed in by hand.

## 8. Live demo order
1. Log in with the account in `DEMO_LOGIN.md`.
2. Upload 3 to 4 photos. Show that they appear and the tags arrive a moment later.
3. Open a photo: point out the **AI** badge on suggested tags.
4. Add a tag, rename one, remove one.
5. Search "tank". Then pick two chips to show the combined filter.
6. Show Jira: board, Sprint 1 closed, Sprint 2 active, backlog.
7. Show Zephyr: test cases, the cycle and the 100% result.

## 9. Things to say proactively
- Security: password hashing, users can only see and edit their own photos (tested), login required on every API call.
- Quality: broken uploads are handled per file, a search over 500 images is tested to finish in under 2 seconds.
- Honest limits: the vocabulary was tuned on our cars, jets and tanks photos, so other photo types need testing. This is why a wider vocabulary is in the backlog.

## 10. Likely questions
- *Why CLIP and not a paid API?* Free, private, works offline.
- *Why SQLite?* Right size for a single-user demo. Moving to PostgreSQL is a later change.
- *How do you know the AI is good?* The real-model test and the demo photos give early evidence only, with a small sample. More varied photos are the next step.
- *What would you do in Sprint 3?* Delete, albums, sharing, dashboard.

## Before you start (checklist)
- [ ] Backend running: `cd ~/Desktop/UGM/TagLens/backend && HF_HUB_OFFLINE=1 .venv/bin/python run.py`
- [ ] Frontend running: `cd ~/Desktop/UGM/TagLens/frontend && npm run dev`
- [ ] Upload one photo first so the AI model is loaded before the demo
- [ ] Jira and Zephyr signed in and open in other tabs
