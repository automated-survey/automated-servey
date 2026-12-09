"""Browser assistant: a Playwright engine that helps the user, who stays in control.

Hard rules, enforced in code (see runner.py and autofill.py):
- Only hosts on the allowlist are opened (policy.py).
- CAPTCHA, sign-in and access-denied pages stop the run and hand control to the user.
- Nothing is ever submitted. The engine never clicks buttons or links on a survey page.
- Form fields are filled only with values the user stated in My Profile, only after the user
  approves the exact field -> value list, and never for declarations or consent checkboxes.
"""
