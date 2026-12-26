# Post-Workstream Review (Diff-Driven Step 9 Audit)

Load this reference right after finishing a `moderate`, `high`, or `destructive` workstream—or when the user asks *"what should I check next?"*

**Skip silently** on `low`-risk edits (typos, copy tweaks, isolated formatting).

---

## 1. Diff-Driven Regression Audit Sequence

Before writing the triage, silently walk through these 6 checks against what **actually changed** (use `systems-impact-and-invariants.md` only for active dimensions):

1. **Contract & caller trace:** Did any signature, response shape, event payload, DB column, env var, or error code shift without updating every caller or keeping backward compatibility?
2. **Unhandled paths & partial failure:** Check `null`/empty inputs, timeouts, retries, duplicate execution, non-atomic writes, and silent error swallowing.
3. **Invariants & data safety:** Verify DB/state constraints hold under concurrency and migrations have a safe rollback (or expand/contract path).
4. **Security & trust delta:** Verify every new/changed endpoint or mutation enforces server-side authN/authZ, object ownership, input validation, rate limits, and zero secret/PII leakage.
5. **Test reality check:** Did tests cover *boundary and negative failure cases*, or only one mocked happy path? State plainly what was **not** tested.
6. **Ops & drift check:** New env vars documented/validated at startup? Structured logs/alerts for silent async failures? Dead code or leftover debug flags?

---

## 2. Four-Bucket Triage (Mandatory Structure)

Every surfaced finding belongs in exactly one bucket:

### 1. Must fix now *(blocks completion)*
- Correctness bugs, broken existing callers/workflows, or unhandled boundary failures.
- Security/privacy defects (authZ/IDOR gaps, reusable reset tokens, missing CSRF/`SameSite` verification, rate-limit gaps, exposed secrets).
- Data-integrity, dual-write loss, or destructive-migration rollback gaps.
- Missing negative/boundary tests on `high`-risk paths where only a happy-path test exists.

### 2. Document / monitor *(residual risk or assumption)*
- Accepted trade-offs, retry/timeout caps, and concrete scaling triggers.
- Alerts/observability needed to catch silent failures (failed jobs, auth spikes, drift).
- Key unverified assumptions and specialist-review reminders for sensitive domains.

### 3. Could improve later *(optional, non-blocking)*
- Valid optimizations, cleaner abstractions, MFA/UX polish, or future scaling upgrades not needed at current project scale.

### 4. Not relevant *(omit silently)*
- Concerns that do not apply to this change, stack, or realistic scale. **Do not print this bucket.**

---

## 3. Good vs. Noisy Review Examples

### Noisy (Anti-Pattern — Never Do This)
> *"Consider Kubernetes autoscaling, GraphQL schema stitching, multi-region failover, WCAG AAA certification, full chaos testing, and migrating to microservices."* *(Dumped on a small REST auth flow — buries real blockers in noise.)*

### Good (RIAI Standard — Auth & Password Reset Example)
> - **Must fix now:**
>   - `resetPassword()` does not invalidate the reset token after use — a leaked link can be replayed (`auth/reset.ts`).
>   - Cookie session lacks verified `SameSite`/CSRF protection; login & reset routes have no rate limiting.
>   - Only the happy-path login test ran; expired-token, reused-token, and unauthorized-user paths are unverified.
> - **Document / monitor:**
>   - Add alerting on repeated failed resets/logins; obtain specialist security review before production launch.
> - **Could improve later:**
>   - Optional MFA and active-session revocation UI (not blocking the next prototype step).

---

## 4. Discipline Rules

- **Cite evidence:** Point to the exact file, function, flow, or untested path behind each finding.
- **Zero busywork:** If no real blockers exist, say so plainly (*"No blockers found; 1 assumption worth documenting."*).
- **Never overclaim:** A passing happy-path test on auth, payments, or migrations does **not** prove security or production readiness.
- **No silent scope expansion:** Never start editing unrelated modules or fixing *Could improve later* items without asking.
- **Concise forward bridge:** End `moderate`+ reviews with **1–2 concrete considerations** before starting the next workstream—never a mandatory quiz.
