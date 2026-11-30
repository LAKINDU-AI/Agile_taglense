# Sprint 3 review and retrospective (DRAFT: check it and add your own view)

**Sprint:** TS Sprint 3, 28 Nov to 1 Dec 2026 (4 days)
**Goal:** Let users manage their library: delete photos, see tagging status, and reset a forgotten password.

## Sprint planning (what changed from the first plan)
- The sprint was first dated 30 Nov to 9 Dec with five larger stories (albums, share links, common tags, integration tests, responsive design) in it.
- When the draft deadline moved to 2 Dec, the sprint was shortened to 4 days and cut to three small stories plus the testing task. The five larger stories went back to the product backlog.
- Sprint 2 was closed on 27 Nov, a day before Sprint 3 started.
- During the sprint, TS-31 (integration tests) was pulled in from the backlog and finished, because the assignment brief asks for unit, integration and system testing. This changed the scope by 5 story points and is recorded here on purpose.

## Sprint review (what was delivered)
| Issue | Story | Result |
|---|---|---|
| TS-16 | Delete a photo | Done. Confirmation step, removes tags and both files, other users' photos protected. |
| TS-18 | Tagging status and retry | Done. "Try AI tagging again" for untagged photos, "Not tagged" badge, tags added by the user are kept. |
| TS-12 | Reset a forgotten password | Done. One-time link valid 1 hour, only a hash of the token stored, same answer for unknown emails. |
| TS-31 | Integration tests (added during the sprint) | Done. Three end-to-end journeys through the real app and database (tests/test_flow.py). |
| TS-36 | Sprint 3 testing | Done. 45 automated cases in cycle "TS Sprint 3", plus 11 manual system, acceptance and exploratory cases in cycle "TS System and Acceptance Run". |

**Tests at the end of the sprint:** 113 backend tests passed (1 skipped, the real-model test), 22 frontend tests passed. Backend line coverage 91% (96% with the real-model test switched on).

**Defects found by system and exploratory testing, fixed in this sprint**
1. A password-reset link used by two requests at the same moment worked twice. Fixed by claiming the link in one atomic database update, with a regression test.
2. A tag name (or email, password, token) sent as a number or list crashed the server with a 500 error. Fixed with a safe JSON reader and 19 new tests.
3. A 40-character tag overflowed its box and hid its remove button. Fixed in the styles.

**Demonstrated live:** a photo was deleted, an old untagged demo photo was retagged, and a password was reset using the link from the log file.

**Not done, still in the product backlog:** albums (TS-25), share links (TS-26, TS-27), common tags and upload charts (TS-28, TS-29), responsive design (TS-32), fallback model (TS-19).

**Known limits to be open about**
- Reset links are written to a log file because the project has no email server. A real release needs an email sender.
- The AI picks only from a fixed list of words and was tuned on a small set of photos.
- Changing a password does not log out other devices that are already signed in.

## Retrospective
**What went well**
- Each story was built with its tests alongside, and each was checked in the running app before it was marked Done.
- Testing by hand in the running app found three real defects that the automated tests had missed. The two server defects were reproduced with a failing test first, then fixed; the layout defect was fixed and checked on screen.
- Splitting the work into small stories made a 4-day sprint possible.
- Test names carry the Jira key (for example `test_ts16_...`), so Zephyr cases and results come straight from the test run.

**What did not go well**
- Zephyr loading was blocked until the API token was available, which held up closing Sprint 2.
- The first sprint plan was too big for the time available and had to be cut when the deadline moved.
- Only one person is working on the project, so there was no peer review of the code.

**What to change next time**
- Plan the sprint scope against the real number of days before choosing stories.
- Load Zephyr results at the end of each day instead of at the end of the sprint.
- Ask someone else to review the code, or use the code review tool, before a story is marked Done.

**After the retrospective:** the unfinished backlog stays prioritised for a possible Sprint 4 (albums and share links first), and the changes above apply from the next sprint.

> Add your own words here: what you found hard, and what you would do differently. This is your reflection, so it should read as yours.
