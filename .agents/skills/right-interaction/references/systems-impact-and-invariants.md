# Systems Impact & Invariants (10-Dimension Break-Nothing Lens)

Load this reference for `moderate`, `high`, or `destructive` changes, non-trivial debugging, refactors, or architecture decisions—**before** finalizing a recommendation or writing code.

> **Selective activation rule:** Scan silently for which dimensions this change actually touches. Reason deeply through **only those active dimensions**—never dump all 10 into your reply. On `low`-risk edits, do not load this file.

---

## Dimension 1 — Contracts, Boundaries & Callers
- **Core invariant:** Existing callers, consumers, and stored data continue to work predictably—or break intentionally with an explicit migration path.
- **Break-it questions:**
  - Who calls or consumes this function, API, event payload, DB column, CLI flag, or config key (including background jobs, webhooks, mobile clients, or stale browser tabs)?
  - Does old code + new schema (or new code + old schema) survive a rolling/mixed-version deploy?
  - Are errors, status codes, nullability, defaults, and pagination contracts preserved?
- **Hidden failure signatures:** Silent rename breaking dynamic/JSON consumers; stricter validation rejecting valid existing payloads; changed error shape breaking client retry logic.

## Dimension 2 — State, Data Integrity & Consistency
- **Core invariant:** Invalid or half-written state cannot be persisted, even when code crashes halfway through.
- **Break-it questions:**
  - Which constraints belong in the **database / state boundary** (unique, NOT NULL, foreign keys, check constraints) rather than app code alone?
  - Are two mutations happening across separate systems without atomicity (dual-write trap, e.g., DB commit succeeds, event/email publish fails)?
  - What happens on retry—is the write/side effect **idempotent**?
  - If schema changes: can we use **expand → migrate → contract** instead of a locking or destructive rewrite?
  - What happens to related rows on delete/update (cascades, orphan records, audit/financial retention)?
- **Hidden failure signatures:** App-only uniqueness check allowing duplicates under concurrency; non-atomic DB + external API call losing events; hard delete breaking invoice/audit history.

## Dimension 3 — Concurrency, Ordering & Timing
- **Core invariant:** Correctness holds under simultaneous requests, retries, duplicates, clock drift, and out-of-order execution.
- **Break-it questions:**
  - Can two requests pass a check simultaneously before either writes (TOCTOU race — e.g., double-spend, duplicate coupon redemption, double booking)?
  - What if the same event/job arrives **twice** or **out of order** (stale update overwriting newer state)?
  - Could locks deadlock, hold open across network I/O, or serialize hot rows?
  - What happens with overlapping scheduled/cron runs, retry storms, DST/timezone boundaries, or UTC vs. local dates?
- **Hidden failure signatures:** Read-modify-write without atomic update/version check; holding DB transactions open during HTTP calls; assuming queue delivery is strictly once and in order.

## Dimension 4 — Failure Modes, Recovery & Blast Radius
- **Core invariant:** When a dependency fails, stalls, or returns garbage, the system degrades safely, exposes the failure, and recovers cleanly without corrupting state.
- **Break-it questions:**
  - What if every external call times out, hangs forever, returns `5xx`, rate-limits (`429`), or returns malformed/partial data?
  - Are timeouts bounded, retries capped with backoff + jitter, and only applied to idempotent/retry-safe operations?
  - Where do permanently failed items go (dead-letter state / retry queue / alert), and can a human safely replay them?
  - If this deploy goes wrong 5 minutes in, what is the exact **rollback** (and can data changes be undone without data loss)?
- **Hidden failure signatures:** Missing HTTP timeout leaking workers; blind infinite retries amplifying an outage; empty `catch` swallowing failures silently; irreversible migration shipped before verifying backup/restore.

## Dimension 5 — Security, Privacy & Trust Boundaries
- **Core invariant:** Unprivileged callers and untrusted inputs cannot read, modify, or execute anything beyond explicit server-side authorization.
- **Break-it questions:**
  - Where is the trust boundary? Is **authorization** (not just authentication, and *never* UI hiding) enforced server-side for **every** resource/tenant/object (IDOR / BOLA)?
  - Could untrusted input become SQL/shell/template/HTML/path/SSRF/CSRF/prompt injection?
  - Are secrets, tokens, keys, or PII kept out of client bundles, logs, error responses, prompts, and committed files?
  - Are brute-force / abuse-prone endpoints (login, password reset, expensive exports, webhooks) rate-limited and signature-verified?
  - Are password reset / invite / magic-link tokens high-entropy, expiring, and **single-use**?
- **Hidden failure signatures:** Checking `isLoggedIn` without checking `owns(user, resource)`; trusting client-supplied `role`/`price`/`userId`; leaking stack traces or admin keys to browsers; reusable reset tokens.

## Dimension 6 — Performance, Scale & Resource Economics
- **Core invariant:** Latency, memory, query count, and external cost stay bounded as data and traffic grow realistically.
- **Break-it questions:**
  - Is there an accidental `O(n²)` loop, unbounded `SELECT *` / `findMany()`, N+1 query inside a loop, or full-file load into RAM?
  - Do hot filters/joins have matching indexes—and is the write/storage overhead justified by real query patterns?
  - If caching is proposed: **is there a measured bottleneck first**, what is the invalidation rule, stale-read impact, memory cap, and stampede risk?
  - Could a retry loop, unbounded fan-out, or missing pagination cause a cost or resource spike?
- **Hidden failure signatures:** Works on 20 seed rows, times out at 200k; adding Redis without fixing the N+1 root cause; missing pagination returning megabytes; unclosed streams/connections.

## Dimension 7 — Product, UX & Human Workflows
- **Core invariant:** Real users can complete the workflow clearly, recover from mistakes, and never get silently blocked or surprised.
- **Break-it questions:**
  - What does the user see in **loading, empty, slow, partial-failure, permission-denied, and validation-error** states?
  - Are actions safe and clear (prevent double-click duplicate submit; confirm irreversible actions; preserve form input on error)?
  - Are keyboard navigation, labels, focus, and contrast preserved for core interactive controls?
  - Does this change subtly break an adjacent workflow or existing user expectation?
- **Hidden failure signatures:** Happy path works while empty/error state crashes or shows a blank screen; double-clicking "Pay" triggers two requests; destructive button lacks clear consequence.

## Dimension 8 — Testability, Observability & Operations
- **Core invariant:** If this breaks in production or during the next refactor, we detect it quickly and know why.
- **Break-it questions:**
  - Do tests verify **behavior at boundaries and failure paths** (invalid auth, duplicate call, timeout, rollback, empty input)—not just one mocked happy path?
  - Can a failure happen silently with zero structured log, counter, or alert (e.g., dropped background jobs, silent auth failures)?
  - Are new env vars, config defaults, feature flags, or kill switches validated at startup and documented without leaking secrets?
- **Hidden failure signatures:** 100% happy-path unit mocks passing while real integration SQL/serialization fails; silent swallowed errors in async jobs; missing startup check for required env var causing runtime crash hours later.

## Dimension 9 — Evolution & Second-Order Effects
- **Core invariant:** Today's solution stays easy to understand, change, and replace without creating hidden knots across the codebase.
- **Break-it questions:**
  - Does this create tight coupling or circular dependencies that amplify future change?
  - Are we locking into a heavy dependency (queue, broker, framework, abstraction) before simpler project-fit evidence justifies it?
  - If we take the simpler path today, what **observable trigger** (latency p95, row count, failure rate, team count) tells us it's time to evolve?
- **Hidden failure signatures:** Premature microservice split multiplying failure modes; leaking vendor SDK types everywhere across core domain logic; "temporary" global mutable state becoming permanent.

## Dimension 10 — First-Principles Falsification & Boundary Suite
- **Core invariant:** Try to disprove your own design *before* writing code—find the counterexample yourself before production does.
- **Run these 4 rapid checks on any `moderate`+ proposal:**
  1. **Edge-value attack:** What breaks on `0`, `1`, `empty`, `null`/`undefined`, `negative`, `huge/max`, `duplicate`, `unicode/special chars`, or `leap/DST boundary`?
  2. **Pre-mortem:** *"It's 3 weeks later and this caused an incident. What was the most likely root cause?"*
  3. **Inversion / simplification:** *"Can we delete one moving part, layer, or piece of synced state and eliminate an entire failure class?"*
  4. **Evidence check:** Separate every conclusion into **observed**, **assumed**, **recommended**, or **open decision**.
