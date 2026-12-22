# Phase 2 remediation and Jira traceability
Existing Jira keys are from the provided backlog screenshots. This document is a proposed evidence map, not a record of changes in Jira. Epic names should be confirmed before renaming or attaching diagrams; no Jira action was taken.

| Story | Implementation / evidence |
|---|---|
| AMP-4 capture or upload | Scan file inputs (including mobile capture hint), VisionService.validate_photo |
| AMP-5 confirm and save | Scan Review & log → Application.dispatch(add) → MealService.log_meal → Database.add_meal |
| AMP-6 daily totals | MealService.daily_totals, dashboard; HTTP test goal_strategy_water_and_isolation |
| AMP-7 set target | Profile goal form, GoalService.set_goal; HTTP goal test |
| AMP-8 review/edit AI suggestions | Scan form, portion scaling, editable fields; test_http_photo_dashboard_and_macro_history |
| AMP-9 breakdown and trends | Diary all nutrient fields, Today macro totals, Progress seven-day chart; HTTP photo/dashboard test |
| AMP-10 progress | saved goal passed to StandardLimits or RenalLimits by dashboard; HTTP goal/strategy test |
| AMP-11 errors | VisionService validation, empty detection, provider errors; test_http_errors_and_html, test_real_recognition_responses, test_provider_http_errors |
| AMP-12 empty state | Today and Diary empty-state text, test_http_photo_dashboard_and_macro_history |
| AMP-13 invalid goal | RecordFactory validation; test_goal_strategy_water_and_isolation |

## Pattern cards
| Field | Memento |
|---|---|
| Jira | AMP-5, AMP-8 (proposed link; dedicated edit/undo story to create) |
| Problem | Meal edits need reversible state changes. |
| Solution | MealEntry validates before EditHistory.checkpoint; frozen MealSnapshot includes name, calories, portion, all three minerals and all three macros. Caretaker only saves/restores. |
| Trade-off | Memory and a 20 snapshot cap; no cross-restart history, no undo for deletion. |
| Tests | test_memento_undo_redo_restores_exact_state; test_history_limit_and_redo_cleared; test_http_photo_dashboard_and_macro_history |
 
| Field | Strategy |
|---|---|
| Jira | AMP-6, AMP-7, AMP-10 |
| Problem | Dashboard must check against the selected profile and saved target. |
| Solution | MealService.dashboard reads saved goal/profile and selects StandardLimits or RenalLimits; progress uses the strategy interface. |
| Trade-off | Renal defaults are illustrative only, not clinical recommendations. |
| Tests | test_strategies; test_goal_strategy_water_and_isolation |

| Field | Factory |
|---|---|
| Jira | AMP-5, AMP-7, AMP-13 |
| Problem | Centralize validated record creation. |
| Solution | RecordFactory.create(kind, **data) constructs MealEntry, GoalRecord or WeightRecord. |
| Trade-off | New kinds require modifying the conditional factory (technically a Simple Factory). |
| Tests | test_factory; test_meal_validation_and_all_fields; test_goal_strategy_water_and_isolation |

## Proposed Jira follow-up (do not mark done until team verifies)
Create Bugs for failed-edit redo (AMP-8), missing macro snapshots (AMP-8), negative minerals (AMP-5), duplicate console demo (AMP-5), profile selection and saved goal (AMP-10), and poor photo error handling (AMP-11). Attach corresponding test results and link to stories. Create testing tasks for HTTP endpoints, account registration/login, migration, coverage and responsive/accessibility checks. Attach class/architecture diagrams to the actual meal planner epics; attach Photo Logging, Dashboard and Goal Setting sequence diagrams to AMP-4/6/7 and Memento to AMP-8. Portfolio-only requirements AMP-14–17 are unrelated; do not delete or rename them without team/instructor agreement. AMP-19 theme toggle retained. AMP-20–23: local first-load, responsive width checks, automated accessibility and HTML lint evidence appear in TEST_RESULTS.txt; external-network timing and full manual accessibility/HTML5 conformance remain outside the verified scope. FR1 registration and FR6 macro totals from professor feedback are implemented, but do not confuse those with unrelated portfolio FR numbering.
