# Calculator History Dashboard — Implementation Plan

## 1. Project starting point

- **Base repository:** [`MatthewFeroz/module14_is601`](https://github.com/MatthewFeroz/module14_is601)
- **Base commit:** `5888259d` (`docs(module14): preserve complete submission evidence`)
- **New repository:** `MatthewFeroz/calculator-history-dashboard`
- **Existing stack:** FastAPI, SQLAlchemy 2, PostgreSQL/SQLite, Pydantic 2,
  Jinja templates, JavaScript, JWT/bcrypt authentication, Pytest, Playwright,
  Docker Compose, GitHub Actions, and Docker Hub publishing.
- **Verified baseline:** 38 Python tests pass with 95% application coverage,
  including the inherited Playwright flows; 4 Bun tests pass.

The base already has calculation BREAD operations and a small authenticated
`GET /insights` summary panel. The final-project feature must therefore be a
clear expansion: a dedicated, polished history/reporting experience with
richer statistics, filtering, sample data, and full unit/integration/E2E
coverage.

## 2. Product goal

Build an authenticated **History Observatory** where a user can understand
their calculation activity at a glance and explore every saved calculation.
The experience should answer:

1. How many calculations have I run?
2. What operations do I use most?
3. What are my average operand count, average operand value, and average result?
4. How has my activity changed over time?
5. Can I quickly find a calculation by operation, date, input, or result?

All results must be scoped to the JWT-authenticated user. No report, record,
filter, or aggregate may expose another user's calculations.

## 3. Dashboard concept

Retain the application's paper, forest, ink, and orange visual identity, but
evolve it into an editorial/scientific “calculation observatory.” Avoid a
generic grid of interchangeable cards.

### Desktop composition

- A strong report masthead with username, selected period, and “seed demo”
  development action.
- A horizontal statistics band for total calculations, average operands per
  calculation, average operand value, and average result.
- A large activity timeline showing calculations by day.
- An operation distribution section with four distinct, accessible bars.
- A “notable numbers” panel for highest result, lowest result, most-used
  operation, and latest activity.
- A searchable/filterable history ledger with operation, expression, result,
  created/updated dates, and existing Read/Edit/Delete actions.
- Clear loading, empty, no-results, API-error, and expired-session states.

### Responsive and accessible behavior

- Collapse the timeline and statistics into a readable single-column flow on
  small screens; allow the ledger to scroll without clipping actions.
- Use semantic headings, table captions, real form labels, keyboard-visible
  focus, `aria-live` status messaging, and text labels in addition to color.
- Respect `prefers-reduced-motion`; use one restrained staggered entrance and
  meaningful hover/focus transitions.
- Maintain sufficient contrast and test key flows at desktop and mobile sizes.

## 4. Sample history

Add an **explicit, idempotent development seed command**, never an automatic
production seed. The command will create a demo user if necessary and insert
approximately 16–20 calculations distributed across the previous 30 days.

The fixture should include:

- all four operations;
- positive, negative, integer, and decimal results;
- calculations with two operands and several operands;
- repeated days plus quiet days so the activity timeline looks realistic;
- recognizable examples such as `18 + 24 = 42`, `144 / 12 = 12`,
  `7.5 * 8 = 60`, and `10 - 16 = -6`;
- deterministic timestamps and values so screenshots and E2E assertions remain
  stable;
- no division-by-zero or non-finite values.

Proposed command:

```bash
python -m scripts.seed_demo_history --email demo@example.com
```

Document the demo credentials for local use only. Re-running the command must
not duplicate the fixture. Tests should seed through factories/fixtures rather
than depend on a developer's database.

## 5. Backend and data design

### Existing storage to reuse

The current `Calculation` model already stores `user_id`, operation type,
JSON operands, result, `created_at`, and `updated_at`. That is enough for the
report feature, so a schema migration is not initially required.

Before implementation, confirm PostgreSQL JSON aggregation behavior and query
performance. Add a composite index such as `(user_id, created_at)` only if the
query plan or pagination design justifies it. If an index is added, introduce
Alembic and document `alembic upgrade head`.

### Report contracts

Add focused Pydantic response/query models rather than returning unvalidated
dictionaries:

- `HistoryQuery`: period/date range, operation, search, sort, page, page size.
- `HistorySummary`: total, averages, extrema, latest activity, most-used type.
- `OperationStat`: operation, count, percentage.
- `ActivityPoint`: date and count.
- `HistoryItem`: existing calculation fields plus a display-safe expression.
- `HistoryReport`: summary, operation distribution, activity series, paginated
  items, and pagination metadata.

Reject invalid date ranges, unsupported operations/sorts, oversized page sizes,
and ranges over a documented maximum with Pydantic validation.

### Routes

- `GET /reports/history` — authenticated, filterable report payload used by the
  dashboard.
- `GET /history` — Jinja page shell for the dashboard.
- Keep `GET /insights` temporarily for compatibility, either backed by the new
  report service or marked for later removal.

Do not accept `user_id` from the browser. Always derive it from
`get_current_user`. Apply the owner predicate before aggregates, filtering,
sorting, and pagination.

### Service layer

Create `app/reports.py` for pure summary functions plus database query helpers.
Keep HTTP concerns in `app/main.py` and arithmetic rules in
`app/calculations.py`.

Preferred implementation order:

1. Normalize and validate filters.
2. Build one owner-scoped base query.
3. Derive totals/distribution/timeline from that scope.
4. Apply stable sorting and pagination to history items.
5. Return predictable empty-state values (`0`, empty lists, and `null` where a
   statistic is mathematically undefined).

Define rounding rules once and keep raw numeric values in JSON; formatting and
local dates belong in the UI.

## 6. Front-end implementation

Add `templates/history.html` and organize report-specific behavior in a small
module such as `static/js/history.js`. Reuse authentication fetch handling and
extract shared helpers only when it reduces duplication.

### UI controls

- Period selector: 7 days, 30 days, 90 days, all time.
- Operation selector: all/addition/subtraction/multiplication/division.
- Search input for displayed expression/result.
- Sort control: newest, oldest, result ascending, result descending.
- Previous/next pagination with current-page status.
- Reset-filters action and retry action for recoverable API errors.

Update the URL query string when filters change so the view is refreshable and
shareable without placing secrets in the URL. Debounce search input. Cancel or
ignore stale requests so a slower response cannot overwrite newer filters.

Charts should be accessible and dependency-light. Prefer semantic HTML/CSS or
an inline SVG with a text/table equivalent over introducing a heavy charting
library.

## 7. Test plan

### Unit tests

Cover report logic independently of FastAPI and the database:

- empty history defaults;
- one calculation;
- mixed operations and operation percentages;
- average operand count and operand value;
- negative and decimal results;
- highest/lowest/average result;
- activity bucketing across dates and timezone boundaries;
- date/operation/search/sort validation;
- deterministic rounding and tie-breaking for most-used operation;
- idempotent demo-data generation.

Add Bun tests for query-state parsing, number/date formatting, and stale-request
handling where these functions are pure.

### Integration tests

Use the real FastAPI test client and test database to verify:

- missing, malformed, and expired JWTs return `401`;
- an empty user receives a valid empty report;
- seeded calculations produce the expected summary and timeline;
- operation/date/search/sort/page filters return correct records;
- invalid filters return `422` without querying unsafe values;
- page-size limits and deterministic pagination;
- strict isolation between two users in items and every aggregate;
- existing BREAD operations immediately change report results;
- response JSON matches the Pydantic contract.

### E2E tests with Playwright

Positive journey:

1. Register/login (or log in as the locally seeded demo user).
2. Open History Observatory.
3. See sample totals, timeline, distribution, and ledger.
4. Apply operation and time filters and verify the URL and visible metrics.
5. Search, sort, paginate, and open a record.
6. Add/edit/delete a calculation and verify the dashboard updates.

Negative and edge journeys:

- unauthenticated history redirects to login;
- invalid/expired token clears the session safely;
- new user sees an intentional empty state, not fake data;
- filters with no matches show “no matching calculations” and reset action;
- mocked report failure shows a retryable error without destroying the page;
- keyboard navigation and a narrow/mobile viewport keep controls usable.

Use stable `data-testid` attributes only where role/text locators are not
reliable. Save traces/screenshots as CI artifacts on failures.

## 8. CI/CD and Docker plan

- Rename workflow, database, artifact, badge, and image references from Module
  14 to `calculator-history-dashboard`.
- Run Bun tests and all Pytest layers against PostgreSQL before image work.
- Preserve coverage XML and Playwright failure artifacts.
- Build the production image as a non-root user and keep the health check.
- Run Trivy after tests and before publishing.
- Publish `matthewferoz/calculator-history-dashboard:latest` plus immutable
  commit-SHA tags only for successful pushes to `main`.
- Configure `DOCKERHUB_USERNAME` and `DOCKERHUB_TOKEN` in the new GitHub
  repository before enabling the first publish.
- Verify Docker Compose from a clean volume and confirm the report works with
  PostgreSQL, not only SQLite.

## 9. Documentation and submission evidence

Rewrite the README for the final project and include:

- feature overview and architecture;
- local, Docker Compose, and demo-seed instructions;
- all test commands and expected layers;
- migration instructions if Alembic is introduced;
- API endpoint examples;
- GitHub repository and Docker Hub links;
- required secrets and CI/CD behavior;
- screenshots of populated dashboard, filtered/no-results state, successful
  Actions run, and Docker Hub tags;
- an honest reflection describing design decisions, security boundaries,
  testing lessons, and tradeoffs.

Remove or clearly label inherited Module 14 screenshots so the submitted
evidence proves the new feature.

## 10. Delivery phases

### Phase 0 — Safe project split

- Create the new GitHub repository while preserving base history.
- Rename remotes (`origin` for the new repo, `upstream` for Module 14).
- Update project/release identifiers before allowing CI to publish.
- Record a clean baseline test run.

### Phase 1 — Report domain and API

- Add report query/response schemas and report service.
- Implement owner-scoped report route and compatibility for `/insights`.
- Add unit and integration coverage.

### Phase 2 — Demo data and dashboard

- Add deterministic, opt-in seed command.
- Build the responsive History Observatory and all states.
- Add pure front-end tests.

### Phase 3 — Full workflow tests

- Add positive and negative Playwright journeys.
- Run the complete suite against PostgreSQL and verify ownership isolation.
- Run accessibility and responsive checks.

### Phase 4 — Delivery hardening

- Update Compose, CI names, Docker image tags, secrets, and README.
- Verify clean Docker startup, health check, Trivy gate, and multi-platform push.
- Capture fresh submission evidence and complete the reflection.

## 11. Definition of done

- The dashboard shows real authenticated-user history and opt-in sample data.
- Metrics and filters are correct, responsive, accessible, and user-isolated.
- BREAD operations still work and immediately affect report results.
- Unit, integration, Bun, and Playwright tests pass locally and in GitHub
  Actions using PostgreSQL.
- The Docker image builds, passes security scanning, and publishes only after
  all tests succeed.
- README, reflection, migration notes (if needed), screenshots, repository link,
  and Docker Hub link are complete.
- No secrets, demo passwords intended for production, or cross-user data appear
  in the repository, API responses, URLs, logs, or screenshots.

## 12. Rubric alignment

| Rubric area | Planned evidence |
| --- | --- |
| Functionality | Existing BREAD plus complete filterable history/report dashboard |
| Code quality | Pydantic contracts, report service, focused JS module, clear separation |
| Security | JWT-derived ownership, `404` isolation, validation, no production auto-seed |
| Testing | Unit, integration, front-end unit, positive/negative Playwright coverage |
| CI/CD | PostgreSQL tests → image build → Trivy → multi-platform Docker Hub push |
| Documentation | Rewritten README, commands, links, screenshots, and reflection |
| Front-end | Responsive, accessible, polished observatory and ledger |
| Innovation | Timeline, filtering, deep-linkable state, stable demo seed, report insights |
