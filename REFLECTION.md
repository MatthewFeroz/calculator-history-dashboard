# Calculator History Dashboard Reflection

## Evolving an existing application

The project began with a secure calculator that already supported registration,
JWT login, calculation persistence, full BREAD operations, and a small Insights
panel. The central design challenge was making the final feature a meaningful
extension rather than visually rearranging statistics that already existed.

I treated the prior Insights endpoint as groundwork and introduced a dedicated
report domain. The new report combines richer operand and result statistics,
operation distribution, an activity series, search, filters, sorting, and
pagination. This gives the feature its own purpose: understanding behavior over
time, not merely listing stored rows.

## Data and API decisions

The existing calculation table already stored the owner, operation, JSON
operands, result, and timestamps. Because the report is derived from those
records, adding columns would have created migration complexity without adding
value. I kept the schema stable and added explicit Pydantic response models so
the richer nested JSON remains validated and documented.

The most important rule is that every report begins with an owner-scoped query.
The API never accepts a user ID as a filter. Summary values, chart points,
operation counts, search results, and paginated rows are all derived from the
same authenticated user's records. Integration tests use two users and an
intentionally extreme foreign result to prove that even aggregate values remain
isolated.

## Designing the History Observatory

I wanted the report to feel connected to the calculator's existing paper,
forest, orange, and acid-green identity without becoming a generic dashboard of
rounded cards. The result uses an editorial/scientific observatory concept:

- an orbital live-record counter;
- a typographic report masthead;
- one continuous statistics ribbon;
- a daily signal chart with a dark extremes panel;
- oversized mathematical symbols for operation distribution;
- a ledger that reads like source material.

The interface still prioritizes practical states. It includes loading feedback,
an intentional first-use state, a different no-results state, a recoverable API
error, disabled pagination boundaries, session expiration handling, and a
mobile layout. Visualizations retain text labels and a table equivalent, focus
styles are visible, motion is reduced when requested, and the full page remains
within a 390-pixel viewport.

## Sample data without production risk

A populated report communicates the feature much better than an empty
screenshot, but silently inserting fake data would be inappropriate. I added an
explicit, idempotent seed command instead. It creates a local-only demo account
and 18 recognizable examples across all operations and the previous 30 days.
Re-running it creates no duplicates, and application startup never invokes it.

The fixture includes quiet days, repeated days, decimals, negative outputs, and
multi-operand expressions. This makes the chart and summary visually useful
while remaining deterministic enough for documentation and testing.

## Testing lessons

The report made the boundaries between test layers especially clear:

- Unit tests validate averages, percentages, empty defaults, expression
  formatting, date buckets, filtering, and sorting without HTTP or a database.
- Integration tests validate FastAPI query contracts, persistence, pagination,
  seed idempotency, invalid input, and owner isolation.
- Bun tests validate URL state and presentation helpers without a browser.
- Playwright tests prove that registration, authentication, live fetches,
  filters, search, pagination, empty/error states, and mobile layout work as a
  single workflow.

The negative journeys were as valuable as the populated example. A dashboard
that looks good only when the API succeeds and contains data is not a complete
feature.

## Delivery and security

The CI pipeline uses PostgreSQL, runs all Python and Bun tests, builds the
production image, scans fixed high and critical vulnerabilities with Trivy, and
publishes only after every preceding gate succeeds. Release images use both a
convenient `latest` tag and an immutable commit SHA for traceability.

The application retains bcrypt password hashing, expiring signed JWTs,
Pydantic validation, owner-filtered record access, non-root container execution,
and secret-backed deployment. The development seed is opt-in, and its account
is never presented as a production default.

## Final takeaway

The strongest part of this project is the agreement between backend rules,
front-end states, and tests. The dashboard is memorable because of its visual
direction, but it is trustworthy because each displayed number comes from a
validated, owner-scoped API and each important success or failure path is
automated. That combination is what turned a small Insights panel into a
complete final-project feature.
