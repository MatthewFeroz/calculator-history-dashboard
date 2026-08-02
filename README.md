# Cipher History Observatory

[![History Observatory CI/CD](https://github.com/MatthewFeroz/calculator-history-dashboard/actions/workflows/ci.yml/badge.svg)](https://github.com/MatthewFeroz/calculator-history-dashboard/actions/workflows/ci.yml)

Cipher History Observatory is a secure FastAPI and SQLAlchemy calculator with
complete BREAD operations and a dedicated reporting dashboard. Authenticated
users can explore private calculation history through summary statistics, a
daily activity chart, operation distribution, search, filters, sorting, and
pagination.

- Repository: <https://github.com/MatthewFeroz/calculator-history-dashboard>
- Docker Hub: <https://hub.docker.com/r/matthewferoz/calculator-history-dashboard>
- Reflection: [REFLECTION.md](REFLECTION.md)
- Detailed implementation plan: [IMPLEMENTATION_PLAN.md](IMPLEMENTATION_PLAN.md)

![Populated Cipher History Observatory with report filters and live calculation count](docs/images/history-observatory-hero.jpg)

## Verified quality gates

| Gate | Current result |
| --- | --- |
| Python test suite | 80 unit, integration, and Playwright tests passing |
| Application coverage | 96% across the `app` package |
| Browser-side logic | 12 Bun tests passing |
| Container security | Trivy high/critical vulnerability gate passing |
| Container delivery | Linux AMD64 and ARM64 images published to Docker Hub |

The badge above always links to the latest GitHub Actions run. Docker images
are published only after the test and security jobs succeed.

## Final-project feature

The **History Observatory** expands the inherited calculation ledger into a
complete report experience:

- Total calculations, average operands per calculation, average operand value,
  average result, highest/lowest result, most-used operation, and latest
  activity.
- Daily activity for 7, 30, or 90 days, plus an all-time view.
- Distribution across all eight operations, including the advanced set.
- Operation filtering, expression/result search, four sort modes, and stable
  pagination.
- URL-backed filters that survive refreshes without exposing tokens.
- Loading, empty, no-results, expired-session, and retryable API-error states.
- Responsive editorial dashboard and an accessible text equivalent for every
  visualization.

Every calculation and aggregate is scoped by the user identity extracted from
the verified JWT. The report route never accepts a browser-supplied `user_id`.

## Calculator console

The dashboard replaces free-text operand entry with a number pad backed by a
single operation catalogue served from `GET /operations`. The keypad, the
operation selector, and the history filters all render from that one response,
so the browser never keeps its own copy of the supported operations.

Alongside addition, subtraction, multiplication, and division, the console adds
four advanced operations:

| Operation | Symbol | Key | Notes |
| --- | --- | --- | --- |
| Power | `^` | <kbd>^</kbd> | Two or more operands |
| Modulo | `%` | <kbd>%</kbd> | Rejects a zero modulus |
| Integer division | `//` | <kbd>&#92;</kbd> | Rejects a zero divisor |
| Square root | `√` | <kbd>r</kbd> | Unary, prefix notation, rejects negatives |

Every pad button has a physical-key equivalent. Typing resolves to a pad button
and clicks it, so keyboard and pointer input share one code path and cannot
drift apart:

- Digits `0`–`9` and <kbd>.</kbd> to build an operand.
- <kbd>+</kbd> <kbd>-</kbd> <kbd>&#42;</kbd> <kbd>/</kbd> <kbd>^</kbd>
  <kbd>%</kbd> <kbd>&#92;</kbd> <kbd>r</kbd> to choose an operation.
- <kbd>n</kbd> to flip the sign, <kbd>Backspace</kbd> to delete,
  <kbd>Delete</kbd> to clear the entry, <kbd>Esc</kbd> to clear everything.
- <kbd>Enter</kbd> or <kbd>=</kbd> to calculate.

## Quick start with Docker

Prerequisites: Docker Desktop and Docker Compose.

```bash
git clone https://github.com/MatthewFeroz/calculator-history-dashboard.git
cd calculator-history-dashboard
docker compose up --build
```

Open:

- Application: <http://localhost:8000>
- History dashboard: <http://localhost:8000/history>
- Interactive API docs: <http://localhost:8000/docs>
- Health check: <http://localhost:8000/health>

Stop without deleting PostgreSQL data:

```bash
docker compose down
```

Delete the local database volume too:

```bash
docker compose down --volumes
```

## Local development

Python 3.12 and Bun are recommended. The local default is SQLite; Docker and
CI use PostgreSQL 17.

```bash
python3.12 -m venv .venv
source .venv/bin/activate
python -m pip install --upgrade pip
python -m pip install -r requirements.txt
python -m playwright install chromium
uvicorn app.main:app --reload
```

Copy `.env.example` to `.env` to use PostgreSQL or custom JWT settings. Use a
long random JWT secret outside development and never commit `.env`.

## Populate the example history

The project includes an explicit development seed. It creates 18 varied
calculations across the previous 30 days, covering all operations, decimals,
negative results, multi-operand expressions, active days, and quiet days.

Local environment:

```bash
python -m scripts.seed_demo_history
```

Docker Compose environment:

```bash
docker compose exec app python -m scripts.seed_demo_history
```

Then sign in with the local-only demo account printed by the command and open
`/history`. Running the seed again does not duplicate records. The seed never
runs automatically and should not be used in production.

## API

All calculation and report routes require `Authorization: Bearer <JWT>`.

| Method | Route | Purpose |
| --- | --- | --- |
| `POST` | `/register` | Create an account with a hashed password |
| `POST` | `/login` | Receive a signed JWT |
| `GET` | `/calculations` | Browse the user's calculations |
| `POST` | `/calculations` | Calculate and save a record |
| `GET` | `/calculations/{id}` | Read an owned record |
| `PUT` | `/calculations/{id}` | Recalculate and edit an owned record |
| `DELETE` | `/calculations/{id}` | Delete an owned record |
| `GET` | `/reports/history` | Retrieve the filtered report payload |
| `GET` | `/insights` | Backward-compatible compact summary |
| `GET` | `/operations` | Publish the operation catalogue the browser renders |

Example report request:

```text
GET /reports/history?period=30d&operation=addition&search=42&sort=newest&page=1&page_size=8
```

Validated values:

- `period`: `7d`, `30d`, `90d`, `all`
- `operation`: `addition`, `subtraction`, `multiplication`, `division`,
  `power`, `modulo`, `integer_division`, `square_root`
- `sort`: `newest`, `oldest`, `result_asc`, `result_desc`
- `page`: at least `1`
- `page_size`: `4` through `50`
- `search`: at most 100 characters

## Tests

Run the complete Python suite, including real Chromium flows:

```bash
pytest -q
```

Run browser-side unit tests with Bun:

```bash
bun test static/js/script.test.js static/js/history.test.js
```

Focused suites:

```bash
pytest -q tests/unit
pytest -q tests/integration
pytest -q tests/e2e
```

Coverage includes:

- Unit tests for arithmetic across all eight operations, guarded rejections
  (zero divisor, zero modulus, negative radicand), report summaries, operand
  averages, operation percentages, daily buckets, filtering, searching,
  sorting, JWTs, bcrypt, and validation.
- Integration tests for the operation catalogue contract, report schemas, empty
  states, pagination, invalid filters, persistence, seed idempotency, and
  strict two-user isolation.
- Bun tests for client validation, query parsing, URL construction, number
  formatting, and chart scaling.
- Playwright journeys for login, calculation BREAD, number-pad entry by pointer
  and by physical keyboard, unary square root, populated report filters,
  search/no-results, empty history, API failure/retry, invalid sessions, and a
  390-pixel mobile viewport.

## Database and migrations

The report derives its values from the existing `calculations` table, which
already stores owner ID, operation, JSON operands, result, creation time, and
update time. No schema change was required, so Alembic is not necessary for
this release. SQLAlchemy creates the schema during application startup.

## Security

- Passwords are hashed with bcrypt and never returned by the API.
- JWT signatures and expiration are verified on every protected request.
- Owner identity comes from the token, never request JSON or query parameters.
- Read/edit/delete lookups match both calculation ID and owner ID and return
  `404` for unowned records.
- Report records and all aggregates start from the same owner-scoped query.
- Pydantic rejects unknown fields, non-finite values, invalid enums, oversized
  searches/page sizes, and division by zero.
- The production container runs as an unprivileged user.

## Docker image

Build locally:

```bash
docker build --tag matthewferoz/calculator-history-dashboard:local .
```

Pull the verified release:

```bash
docker pull matthewferoz/calculator-history-dashboard:latest
```

The image exposes port `8000`, runs as a non-root user, and includes an
application health check.

## CI/CD

`.github/workflows/ci.yml` gates delivery in this order:

1. Start PostgreSQL and run Bun, unit, integration, API, and Playwright tests.
2. Build the production image and reject fixed high/critical vulnerabilities
   with Trivy.
3. For a successful push to `main`, publish Linux AMD64 and ARM64 images with
   `latest` and immutable commit-SHA tags.

Configure these GitHub Actions secrets in the repository:

| Secret | Purpose |
| --- | --- |
| `DOCKERHUB_USERNAME` | Docker Hub account name |
| `DOCKERHUB_TOKEN` | Docker Hub access token, not the account password |

## Project structure

```text
app/
├── auth.py              # Account creation and bearer authentication
├── calculations.py      # Declarative operation catalogue and arithmetic rules
├── config.py            # Environment-driven settings
├── database.py          # SQLAlchemy engine and sessions
├── insights.py          # Compact summary used by the dashboard meters
├── main.py              # Page, auth, BREAD, catalogue, and report routes
├── models.py            # SQLAlchemy ORM models
├── reports.py           # Owner-scoped report/filter/summary service
├── schemas.py           # Pydantic request and response contracts
└── security.py          # bcrypt and JWT helpers
scripts/
├── seed_demo_history.py # Idempotent local sample dataset
└── capture_submission_evidence.py
static/
├── css/style.css        # Responsive observatory visual system
└── js/
    ├── history.js       # Report state, fetch, filters, and rendering
    ├── history.test.js  # Bun report UI unit tests
    ├── keypad.js        # Pure number-pad state machine
    ├── script.js        # Authentication and calculation BREAD UI
    └── script.test.js   # Bun calculation UI unit tests
templates/
├── dashboard.html       # Calculator console and ledger
└── history.html         # Dedicated report dashboard
tests/
├── unit/
├── integration/
└── e2e/
```
