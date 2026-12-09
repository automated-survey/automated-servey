# Browser assistant

A Playwright engine that opens one allowlisted page, reads it, helps where the user allows,
and hands over. The user answers and submits every survey.

## Safeguards (enforced in code)

| Rule | Where |
|---|---|
| Only hosts in `BROWSER_ALLOWED_HOSTS` can be opened. Default: `localhost,127.0.0.1` (the test site). http(s) only, no credentials in URLs. Checked at the API, before launch, after each navigation, and on every main-frame request (redirects and links included). | `app/browser/policy.py`, `navigation.py` (`NavGuard`) |
| Access denied (401/403/429/451), `robots` meta with `noai`/`noautomation`, or "automated access not allowed" text stop the run. No retry. | `detector.py` |
| CAPTCHA, sign-in and declaration pages pause the run and hand control to the user. The engine never types a password, never touches a CAPTCHA and never ticks a declaration. | `detector.py`, `runner.py` |
| Nothing is submitted. While the engine is in control, any non-GET main-frame navigation (a form submission, even one the page's own script fires) is aborted at the network layer. The engine never clicks on the page. | `NavGuard`, `runner.py` |
| Autofill uses only active, non-sensitive facts from My Profile with an exact label match, only for text, number, select and radio fields, never for checkboxes, passwords, files or hidden fields, and never for declaration wording. The user approves the exact field-to-value list first. | `autofill.py` |
| Each run has its own browser process and fresh context. Popups are closed. Downloads and service workers are off. | `manager.py` |

## Run lifecycle

`queued → running → (waiting_for_user ↔ running) → completed | blocked | failed | cancelled`

- Navigation timeout `BROWSER_NAV_TIMEOUT_SECONDS`, retried `BROWSER_NAV_RETRIES` times with backoff.
- Approvals expire after `BROWSER_APPROVAL_TIMEOUT_SECONDS`; the whole run after `BROWSER_RUN_TIMEOUT_SECONDS`.
- At most `BROWSER_MAX_SESSIONS` runs at once. At most 3 "needs you" pauses per run.
- Browser crash: the run fails with a clear message; the browser is always closed in `finally`.
- App restart: runs left open are marked failed and their approvals expired at startup.
- Failed and blocked runs, and every approval request, create a notification.

Headless mode (the default, and forced in Docker) has no window, so a step that needs the user
can only be stopped, and filled fields are not kept after the run ends. For real hand-over, run the
backend on your machine with `BROWSER_HEADLESS=false`: a window opens, the engine fills what you
approved, and the run waits for you to press **Done** after you submit.

## Local test site

```bash
cd backend
python -m testsite.server --port 8765
```

Pages: `/survey`, `/captcha`, `/login`, `/consent`, `/restricted` (403), `/redirect-out`
(redirects off the allowlist), `/autosubmit` (submits itself on input), `/slow`. POSTs are counted
so tests can prove nothing is submitted (`tests/test_browser_engine.py`).

## Real platforms

Not connected. Before adding a platform's host to the allowlist, read its terms. YouGov, Toluna and
ySense do not publish a permission for third-party browser automation, so they stay off the list.
