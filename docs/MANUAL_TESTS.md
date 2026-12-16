# Manual test record — Stage 1

Run these checks in a browser after installing requirements and starting the server.
Record each result as Pass/Fail and add a screenshot to your project submission where useful.

| ID | Steps | Expected result | Result |
|---|---|---|---|
| MT-01 | Open `/register`; register with a new email, display name, and valid matching password | Account is created; browser opens dashboard | Not run in build environment |
| MT-02 | Try registering the same email again | Registration is rejected with duplicate-email message | Not run in build environment |
| MT-03 | Register with a password shorter than 8 characters or missing a digit | Validation message appears; account is not created | Not run in build environment |
| MT-04 | Log in using correct credentials | Dashboard opens and greets the user | Not run in build environment |
| MT-05 | Log in with unknown email, then with wrong password for a known email | Both attempts show `Invalid email or password.` | Not run in build environment |
| MT-06 | Change display name from Profile | Updated name appears on the next dashboard view | Not run in build environment |
| MT-07 | Change password using an incorrect current password | Password is not changed; user remains logged in | Not run in build environment |
| MT-08 | Change password using correct current password, log out, log in with new password | New password works; old password fails | Not run in build environment |
| MT-09 | Stop and restart the process, then log in | Account still exists in SQLite | Not run in build environment |

Automated checks in `tests/` have been executed in the build environment; see README for the result and the Flask runtime caveat.
