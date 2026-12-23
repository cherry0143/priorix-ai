# Test report

Tests, types and lint run on 23 December 2026, other checks on 22 December, on macOS (Apple Silicon), Node 26, Chrome.

| Check | Result |
|---|---|
| `npm run typecheck` (strict) | Passed |
| `npm run lint` | 0 errors, 0 warnings |
| `npm test` | **243 of 243 passed** |
| `npm run e2e` | **35 of 35 passed** in 50 s |
| `npm run build` | Passed. First load about 185 kB of compressed script; charts and screens load on demand |
| `npm audit --omit=dev` | 0 known vulnerabilities |

## What is covered

- **Unit (43):** missing values, scores, percentages, durations, timezones and daylight saving, deadlines, evidence offsets with emoji and overlaps, adapters, CSV parsing, form rules, error normalization.
- **Component (57):** two-step sign-in, account security, Gmail connection, sign-in, sign-up, sign-out, expired sessions and administrator controls; loading, empty, error and offline states; filters, debounced search and paging; keyboard use; factor evidence; what-if; corrections; category form; CSV import; theme; simulation banner; unavailable metrics. These use responses captured from the real backend.
- **Saved demo (143):** 138 recorded answers of the real backend, the six examples, what-if, task changes and simulation.
- **End to end (35):** a real backend with a temporary database and the 300 demo emails. Includes analysis, a "Hello?" follow-up joining its case, a new category used without retraining, a saved correction, task changes in the table and by dragging, a rejected change, repeated import, simulation and reset.
- **Layout:** 12 views at 1920x1080, 1440x900, 1366x768, 1280x720, 1024x768, 768x1024 and 390x844 without sideways page scrolling.
- **Accessibility:** automated WCAG 2.1 A and AA rules on 12 views in light and dark mode, no violations.
- Every browser test also fails on console errors, uncaught exceptions and unexpected failed requests.

## Visual review

Screens were captured with `node e2e/shots.mjs <folder>` in desktop, small desktop, tablet, phone and dark versions and corrected. After the redesign, every screen was inspected in light mode at 1366x768 or larger. Overview, Email Review, Inbox split view, Conversations, Workflows, Categories and Settings were inspected in dark mode, and Overview, Inbox, Email Review, Workflows, Conversations, Analyze, Analytics and the Time Simulator on a phone. Analyze, Analytics and the Time Simulator were checked in dark mode by the automated contrast rules only.

Defects found and fixed: a chart legend outside its card, overlapping text in the case summary, advertisement dates shown as overdue, low contrast in the confusion matrix and date labels, a focusable element hidden from
screen readers, sideways scrolling on phones, and hidden task controls on tablets.

## Not tested

Firefox, Safari, Windows, real phones, screen readers with a person, slow networks, and inboxes far larger than 300 emails.
