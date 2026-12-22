# Phase 3 demonstration and verification

This candidate was built from the uploaded calorIQ_Phase3_source.zip. No remote
repository, Jira issue, pull request, existing database or release was modified.

## Pattern roles
- CR-1 Observer: MealService calculates over-limit minerals with the existing diet
  strategy, AlertPublisher (subject) dispatches immutable LimitAlert events and
  AlertListener (concrete observer) keeps current alerts scoped by user/date.
  Log/edit/delete/undo/redo trigger notification; dashboard refresh reconstructs state.
- CR-2 Strategy: ExportStrategy is the interface; JsonExport and CsvExport are
  concrete strategies. MealService selects the strategy and passes authorized meal data.
- CR-3 Memento: MealEntry stores an ordered tuple of photo names; MealSnapshot
  captures it; EditHistory remains unchanged and never accesses snapshot fields.
  Database migrates legacy rows and serializes names. The original photo binaries are
  not stored, only their names; scanning still uses the transient image preview.

## Evidence screenshots 4–8 (use fictional inputs)
1. Run `py webapp.py`, open http://127.0.0.1:8000 and choose a fresh demo account
   or an empty test date. In Profile enable Renal diet demo mode. In Diary add a
   fictional "CR test meal", 300 calories, 2500 mg sodium and photo names a.jpg and
   b.jpg on separate lines. Take screenshot 4 of the Limit alert banner on Today
   or Diary. The 2000 mg limit in the demonstration is a software fixture, not
   personalized medical advice.
2. Edit that meal. Attempt negative sodium. The browser rejects invalid form input;
   the service independently rejects negative nutrient values as verified by tests.
   Screenshot 5 of refusal is adapted evidence only. Original SafeZone evidence
   calls for a non-admin denied resolution of an escalated report; calorIQ has no
   incident/administrator resolution workflow. Ask the professor to approve the
   adaptation rather than claiming a non-admin rule was implemented.
3. In Diary click Export JSON. Open downloaded JSON in Notepad. Take screenshot 6
   showing the meal and photos. CSV is also supported.
4. In Diary take screenshot 7 of the meal showing Photos: a.jpg, b.jpg.
5. Click Edit; replace the filenames with c.jpg and Save edit. Click Undo on the
   same meal. Take screenshot 8 showing a.jpg, b.jpg again. Redo should restore c.jpg.
6. Run the commands in README for coverage and lint. Local outputs are not GitHub
   Actions evidence. Use the latest successful main run for screenshots 9 and 10.
7. For screenshots 11–13 use actual reviewed and merged CR pull requests with
   the real Jira keys, protected main, and a published v1.1 only after verification.

## Integration into cloned repository
The existing CI runs from calorIQ_final. Extract this ZIP to a separate folder,
not onto your existing repository. Pull the current main branch, create a new
branch, review differences, and copy the changed files into calorIQ_final.
Changed software files: mealplanner/database.py, export.py, memento.py,
observer.py, services.py, vision.py; webapp.py; index.html; tests/test_phase3.py
and tests/test_web.py. Updated docs: README.md, docs/PHASE3_GUIDE.md,
docs/TEST_RESULTS.txt. The vendor decoder and demo example are included for
standalone operation (reused from the prior calorIQ package).
Do not copy database/cache files or overwrite unrelated team changes. Run the
full coverage and lint commands; commit the reviewed code, associate actual
Jira keys, push and ask a teammate to approve. If each CR requires its own
pull request, split changes with the team before merging; this package is an
integrated candidate, not three already-merged PRs.

The earlier test evidence and Phase 2 diagrams do not prove Phase 3 progress.
Use actual Jira sprint reports, reviews, approvals, and commit history.
