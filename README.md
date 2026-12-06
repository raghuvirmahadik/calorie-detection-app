# AI Calorie Detection App

Upload a photo of a meal and get the foods it contains with estimated calories and macros. Built as a hands-on project with AI-assisted development (Claude as pair programmer); I ran, tested and evaluated each stage myself.

## How it works
```
photo -> upload checks (size, real file type) -> vision model lists foods and portions -> SQLite food database gives calories -> JSON -> web page
```
The vision model only **identifies** foods and portions. Calories come from the project's own database, so every number is traceable. Unknown foods are reported as "not in database yet" and are never guessed.

## Features
- REST API (FastAPI) with input validation: `POST /estimate` (text), `POST /estimate-photo` (image), `GET /foods`, `GET /health`
- SQLite food database (Indian dishes and common foods) with parameterised queries; an automated test proves a SQL-injection attempt is harmless
- Photo step with pluggable providers: `demo` (no key, sample meal, clearly labelled), `gemini`, `anthropic`
- Secure handling: API key only in `.env` (git-ignored), key sent in a header, image type checked by file signature, 5 MB limit, model output validated before use, UI renders text with `textContent`
- Retry on temporary API errors (429/5xx) with clear error messages
- Evaluation script that measures food-level precision and recall on labelled photos
- 33+ automated tests (unit, API and mocked provider tests, no network needed)

## Run it
```
pip install -r requirements.txt
copy .env.example .env        # then edit .env; demo mode works with no key
python -m uvicorn calorie_app.api:app --reload
```
Open http://127.0.0.1:8000. API docs at http://127.0.0.1:8000/docs.

Command-line estimate: `python -m calorie_app "2 roti, 1 bowl dal, 100g paneer"`
Tests: `python -m unittest discover -s tests`

## Evaluation
`python -m calorie_app.evaluate photos photos/labels.csv` writes `RESULTS.md`. See that file for the latest numbers, the model used and the limits. It measures food recognition only, not portion size or calorie accuracy. Test photos are personal and are not included in the repository.

## Known limitations
- Nutrition values in `foods_seed.py` are approximate typical-serving estimates and still need verification against the Indian Food Composition Tables (IFCT 2017).
- Portion size is not estimated from the image; the model reports a rough quantity.
- Small test set. Not medical or dietary advice.

## AI workflow log
| What happened | How it was handled |
|---|---|
| Demo mode returned idli and sambar for a pizza photo | Made demo mode show a clear banner; real recognition added through a provider |
| First real run listed an extra dish | Kept as a precision data point; labelling rules written down before scoring |
| Photo request failed with a temporary 503 | Added retry with backoff and a clear message, plus tests |
| Dosa/chutney/cake naming ambiguity | Documented labelling rules; grouped chutneys and cakes as single classes |
