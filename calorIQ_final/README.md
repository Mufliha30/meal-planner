# calorIQ — AI Meal Planner & Calorie Tracker
CSC 4110 classroom application | Phase 3 change requests (candidate v1.1)
Team: Mufliha Alom, Malik Bazzy, Shreyash Babu

## Run on Windows (PowerShell)
1. Extract this archive into a **new folder** called calorIQ_Phase3 in Downloads. Stop the old server with Ctrl+C first.
2. Enter `cd "$HOME\Downloads\calorIQ_Phase3"` (adjust the path if needed). Confirm `dir` shows webapp.py.
3. Run `py webapp.py`. Open http://127.0.0.1:8000 in Chrome. Use Ctrl+C to stop.
4. Run `py main.py` for the separate, repeatable console demo.

Python 3.10+; the runtime uses only the standard library. The web database is created on first run. If migrating an earlier installation, back up its web_demo.db, then copy it into the new folder **before** starting. The schema migrates legacy extras into meals; internal demo IDs Alex/Jordan/Sam are retained so Yash/Malik/Mufliha keep their logs. No database or credentials are bundled. Old invalid negative or non-finite records require manual correction before reading them.

## Demo workflow
- Today: choose Yash/Malik/Mufliha and a date. Empty days display a message. Log a meal and view calories/macros/minerals/water.
- Scan: choose JPEG/PNG/WebP or mobile capture input. Demo scan works offline and returns sample foods. Review & log opens an editable form; changing a scanned portion scales the estimate, which can be edited before saving. Items save individually.
- Diary: add, edit, delete; undo/redo on a meal restores all ten fields including the ordered photo-name list. Undo history is in memory, capped at 20; deletion cannot be undone.
- Profile: save calorie goal, select standard/renal demo profile, register or log in with username/password. Registration immediately signs in. Registered accounts use salted PBKDF2 hashes and ephemeral session tokens; refresh/restart requires login again. Demo accounts intentionally remain password-free.
- Today: check goal progress, nutrient flags and Observer limit alerts. Renal thresholds are illustrative test inputs, not prescribed medical targets. No clinical decisions should rely on this app.
- Progress: view seven-day calorie chart, enter weight. Plan: personalized meal ideas by cuisine, vegetarian preference, and preparation time, plus AI-ranked recipes when local AI is available. Grocery list additions, checkmarks and removals are persisted per account. Theme button persists light/dark preference.

## Phase 3 changes
- CR-1 Observer: switch on Renal diet demo mode in Profile. Saving or editing a meal across an illustrative mineral limit publishes an event to the dashboard alert listener. Undo, redo, removal, profile changes and switching dates/accounts refresh the active alerts. Alerts are current conditions, not an email or persistent notification log.
- CR-2 Strategy: Diary → Export JSON or Export CSV downloads the selected account and day's meals, including photo names. Export authorization uses the same account permission checks as the diary.
- CR-3 Memento: enter photo filenames one per line or select files to add their names. The ordered immutable tuple is included in the meal snapshot; undo and redo restore it along with nutrition fields. The names persist in SQLite, with backward-compatible migration. Original image bytes are not stored; the recognition preview is unchanged.
- See docs/PHASE3_GUIDE.md for exact demonstration, verification, and Git integration instructions. Actual Jira keys, approvals, sprint reports, and the published release must come from your team's real repository and Jira history.

## Free local AI (optional, no paid API)
1. Download and install Ollama for Windows from https://ollama.com/download/windows.
2. Open Ollama and in PowerShell run `ollama pull gemma3:4b`. This vision model requires about 3.4 GB for the download and additional RAM/disk to run. On CPU it may be slow.
3. Keep Ollama running in the background. If necessary run `ollama serve` in a separate terminal (if the port is already in use, the app may already be running).
4. Start calorIQ using `py webapp.py`. In Scan upload a photo and choose **Local AI scan (free)**; in Plan choose **Generate with local AI**.
5. The app sends the image only to local Ollama on 127.0.0.1:11434. If unavailable, use Demo scan and offline Personalized plan. The model weights are not included. Model inference was not verified on the user's hardware; endpoint, parsing, validation and errors were verified using mocks. AI estimates require review and are not medical recommendations.

## Cloud recognition and barcode
Optional: set `$env:OPENAI_API_KEY = "your-secret-key"` **in PowerShell** before running webapp.py. Never include keys in screenshots or source. Real scan sends the selected image to the configured API and may incur charges; quota/auth/network errors are presented as helpful messages. Without credentials use Demo scan. Barcode lookup supports typing, USB input, camera scanning, and uploaded barcode photos (bundled ZXing open-source decoder). Live lookup uses Open Food Facts; values are per 100 g and unknown nutrient fields need manual review. Use examples/demo_barcode.png or the Try demo barcode button to test a labeled illustrative offline product. Recognition accuracy, live provider availability, billing and camera hardware were not verified. Photos and estimates are not a substitute for nutrition labels or professional advice.

## Test and lint
```powershell
py -m pip install -r requirements-dev.txt
py -m pytest -v
py -m pytest --cov=. --cov-branch --cov-report=term-missing --cov-fail-under=80
py -m ruff check .
py -m ruff format --check .
py main.py
```
Coverage config excludes tests from the denominator but includes every application Python module (main.py, webapp.py, mealplanner). Browser JavaScript is not part of Python coverage. Ruff configuration explicitly checks E4/E7/E9/F/I. See docs/TEST_RESULTS.txt for the actual run.

## Architecture and files
- index.html: UI, theme and browser interactions.
- webapp.py: HTTP Handler, Application dispatch, serve entry point; no SQL or private cross-layer access.
- mealplanner/services.py: MealService, GoalService, WaterService, UserService.
- mealplanner/database.py: sole SQL gateway; migrations and persistence.
- mealplanner/memento.py, strategy.py, factory.py: original design patterns, expanded for macros, photo lists and validation.
- mealplanner/observer.py: alert publisher and listener. mealplanner/export.py: export strategy interface and concrete JSON/CSV exporters.
- mealplanner/vision.py: demo, local Ollama and cloud recognition; barcode adapter.
- mealplanner/planner.py: account-based personalized meal ideas and persisted grocery list.
- vendor/: bundled ZXing decoder and license. examples/: offline demo barcode.
- tests/: original unit tests and HTTP/regression tests.
- docs/: Phase 2 architecture/class/sequence diagrams and traceability, plus Phase 3 guide and updated test evidence. Phase 2 diagrams are historical and do not include the new classes.

## Scope and limitations
Local classroom demonstration only: HTTP loopback, no production deployment, email verification, password recovery, rate limiting, or durable login sessions. No live camera recognition verification or public URL. Photo scan supports image format/signature checks and browser decoding, not a full server-side image decoder. The catalog contains illustrative estimates, and recipe suggestions are not a prescribed meal plan. Camera hardware and live external/local model results remain dependent on the user’s machine; see docs/TEST_RESULTS.txt for the latest Python and lint verification. The new interface has not been manually browser-tested in the current execution environment. Automated accessibility testing does not establish full WCAG AA conformance, and local load time does not prove typical-home-internet performance. The earlier separate README_WEB.txt is superseded by this README. Jira was not changed; proposed issue links require team action.
