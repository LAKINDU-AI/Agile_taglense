# Testing strategy and implementation (DRAFT for the report)

> Draft in plain first-person English for you to edit and make your own. Numbers are from the project on 29 Nov 2026.
> Check each figure against Zephyr and docs/test-results before you submit. References marked [check] are real books
> I know of, but verify the edition and page numbers yourself before adding them to the reference list.
> Suggested screenshots are named in brackets and are in docs/screenshots.

## 1. Approach and why

TagLens was built in three short sprints, so testing had to be quick to run and had to happen inside each sprint, not at the end. My strategy follows the test pyramid (Cohn, 2009 [check]; Crispin and Gregory, 2009 [check]): many fast tests at the bottom that check small pieces of logic, fewer tests in the middle that check parts working together, and a small number of slower tests by hand at the top that check what a user sees. I chose this because fast tests give feedback in seconds, which suits a four-day sprint, while the hand tests catch the problems that automated tests cannot see.

Each user story in Jira has acceptance criteria written as Given / When / Then. A story counted as Done only when its criteria were met, its tests passed, and I had checked it in the running app. This was my Definition of Done.

## 2. Test levels

| Level | What it checks | Tool | Test cases in Zephyr |
|---|---|---|---|
| Unit | One function or screen on its own (choosing tags, cleaning tag names, React components with the network replaced) | pytest, Vitest | 26 |
| Integration | The real app, database and files working together, including whole user journeys | pytest with the Flask test client | 95 |
| System | A complete feature used through the screens in the running app | By hand, written as Given / When / Then | 10 |
| Exploratory | Unusual and hostile input, to find problems nobody thought of | By hand, one chartered session | 1 |

That is 132 test cases in Zephyr, grouped in folders by epic and in test cycles by sprint, each linked to its Jira story so that I can trace a story to its tests and results. [Screenshots 01 to 05]

The automated suite has 114 backend tests and 22 frontend tests (one extra test that runs the real AI model is skipped on GitHub). Backend line coverage is 91 per cent, and 96 per cent when the real model test is switched on. Test names start with the Jira key, for example `test_ts16_...`, so each result can be loaded into Zephyr against the right case. [Screenshot 08]

## 3. Test doubles

The AI model is 605 MB and takes seconds to load, so most tests replace it with a fake tagger (a test double, Meszaros, 2007 [check]). The fake always returns the same three tags instantly, which lets the tests check everything around the AI (saving tags, retry, search, permissions) in seconds without a download. The fake can also be told to fail, which is how I tested "the model fails, the photo is still saved". Because a fake cannot show whether the real tags are any good, one separate test runs the real model on my own photos and checks that every image gets at least three tags in under five seconds (SMART objective 2). A second test checks that searching 500 images takes under two seconds (SMART objective 3).

## 4. Automation and continuous integration

From Sprint 3 a GitHub Actions workflow runs both test suites on every push, without installing the AI libraries. Results are sent to Zephyr through its API as a new test cycle called "CI run <number>", so each run leaves a dated record. Zephyr does not run the tests: it stores the cases, steps and results, and a script uploads the results from the test output. This also works for an app running on a laptop, because the tests run on the laptop or in GitHub, not in Zephyr. [Screenshots 07 and 08]

## 5. System, acceptance and exploratory testing

I wrote ten system test cases and ran each one by hand in the running app, using real photos. For example, SYS-03 uploads three photos and one text file renamed `notes.png` and expects "3 uploaded, 1 failed". The results and screenshots are in Zephyr and in `docs/screenshots` (files starting `sys-`). [Screenshots sys-03 to sys-09]

I also ran one exploratory session, with the charter "explore tag editing and file upload with unusual or hostile input to find crashes, confusing messages or data problems". About twenty probes covered HTML and SQL-like text in tags, emoji, very long tags, numbers instead of text, fake image files, an SVG containing a script, and too many files. Most were handled well. HTML in a tag was shown as plain text and never ran, and SQL-like searches matched nothing.

## 6. Defects found and how the strategy adapted

Testing by hand found three defects that the automated tests had missed:

1. **A password-reset link could be used twice at the same moment.** Two overlapping requests with one link both succeeded. The code checked the link and then used it in two steps, so a second request could slip in between. I wrote a test that reproduced it every time, then fixed it by claiming the link in one atomic database update, and re-ran the check on the live app (eight simultaneous uses gave one success and seven refusals). [Screenshot sys-09]
2. **A number or list sent in place of text crashed the server with a 500 error.** This affected registration, login, password reset and tags. I added a safe JSON reader and 19 new tests.
3. **A 40-character tag overflowed its box and hid its remove button.** I fixed the layout and checked it on screen. [Screenshots ex-01 before and after]

Checking the acceptance criteria against the code also found that I had set the reset link to expire after 30 minutes when the story says one hour. I corrected the code and added a test. A fourth difference is recorded as a comment on TS-18: the story asks for a confidence percentage on every tag, but I now show a score only for strong matches, because the model's scores are rankings and not real certainty.

The strategy also changed over the sprints. Sprint 1 relied on API tests. In Sprint 2 the real-model test showed that the fake model was hiding poor tagging quality, so I widened the word list. A code review found that one damaged image could crash a whole upload batch, so a test now covers it. In Sprint 3 I added the integration journeys (TS-31), the hand-run system tests and the GitHub Actions workflow. The retrospective for each sprint records what I changed as a result. These changes are the "adapt" part of the strategy.

## 7. Limits (be open about these)

- I wrote tests alongside the code, not strictly before it, so I do not claim test-driven development. For the two server defects above I did write the failing test first.
- Usability was checked only by me. No other person tested the screens, and the Three Amigos practice does not apply to a one-person project, so I took the product owner, developer and tester roles myself.
- Performance was tested only up to 500 images. There was no load testing and no test across several browsers.
- Frontend coverage was not measured, and the real AI model's tag quality was judged on a small set of my own photos.
- The system tests were run by hand once. They were not repeated on every change.

## References to check before use

- Cohn, M. (2009) *Succeeding with Agile: Software Development Using Scrum*. Addison-Wesley. [check]
- Crispin, L. and Gregory, J. (2009) *Agile Testing: A Practical Guide for Testers and Agile Teams*. Addison-Wesley. [check]
- Meszaros, G. (2007) *xUnit Test Patterns: Refactoring Test Code*. Addison-Wesley. [check]
