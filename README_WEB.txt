AI Meal Planner & Calorie Tracker - classroom web edition
Extract the ZIP into Downloads. Open PowerShell in the folder containing webapp.py.
Run: py webapp.py
Open http://127.0.0.1:8000 in your browser. Ctrl+C stops the server.
No additional runtime packages are required. The web demo uses web_demo.db, separate from main.py.
Demo scan works offline. For real photo recognition, set OPENAI_API_KEY in your terminal before starting the server. API usage may cost money and sends the selected photo to the provider. Never share your key. Barcode lookup needs internet and uses Open Food Facts; values are per 100g. Food search uses a small sample catalog. Meal suggestions are rule-based, not clinical advice. Macro values can be entered when logging but are not editable via undo/redo. Demo accounts have no authentication. Undo/redo history resets when the server stops. Grocery and renal preferences are browser-local.
Run original tests: py -m pytest -v
Run lint and formatting: py -m ruff format . ; py -m ruff check .
