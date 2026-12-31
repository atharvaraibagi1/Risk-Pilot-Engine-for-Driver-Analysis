# Frontend redesign review

## Before

| Priority | Observation | Change |
| --- | --- | --- |
| P1 | Three KPI cards gave the closing level and the movement similar visual weight. Driver bars extended in a single direction even when signs differed. | Lead with the net change, put the two observations on one scale, and use a shared zero line for signed drivers. |
| P1 | The mobile report compressed prices into three small tiles and hid the reference amount at the position level. | Give the variance a full-width line and put reference and close underneath. Keep position reference values available in each expanded row. |
| P2 | Five bordered report containers and a tall empty chat panel set the same visual rhythm for unrelated content. | Use a ruled close report with a compact Analyst pane and one aligned position ledger. |
| P3 | The first redesign pass left excess vertical space in the empty pane. In a mobile conversation the tool trace could push the question and result above the scroll frame. | Keep the empty pane close to its composer. On completion, anchor the new reply at its question and place the result above the retained trace. |

The [design guide](../../DESIGN.md) compares three directions and records the design system. The close-report direction gives an analyst a reading order from variance to driver, position, and evidence.

## Rendered evidence

| View | Before | After |
| --- | --- | --- |
| Desktop report · 1440 px | [Screenshot](before-desktop.png) | [Screenshot](after-desktop.png) |
| Mobile report · 390 px | [Screenshot](before-mobile.png) | [Screenshot](after-mobile.png) |

- [Desktop date-range investigation](after-investigation.png)
- [Mobile Analyst empty state](after-mobile-analyst.png) and [completed investigation](after-mobile-investigation.png)
- [Recoverable date error](after-recoverable-error.png) and [keyboard-focused evidence disclosure](after-source-evidence.png)

The screenshots contain only the local synthetic fixture. The single frontend route contains both panes. The Next.js proxy and investigation API continue to use their existing routes.

## Verification

- Production Next.js build passed, and the local Compose web service reached healthy. The PostgreSQL test suite passed all 109 tests.
- Chrome checked horizontal fit at 360, 390, 768, 1024, 1440, and 1920 px. The automated browser flow switched panes, submitted a date range with Enter, inspected the tool trace, ran a +50 bp follow-up, displayed the certified-date error, and opened evidence with Space.
- Axe returned zero violations under the selected WCAG A and AA rule tags in the desktop report and mobile investigation states. The browser reported zero uncaught exceptions or console errors during the flow. Coverage is limited to those states and Chrome. A full assistive-technology audit and cross-browser sign-off remain open.
- The build uses the existing locally served fonts and has no new frontend runtime dependencies. One desktop Chrome lab run recorded 788 ms LCP, 0.00002 summed initial layout shift, and three font requests. Field Web Vitals and INP remain unmeasured. [Web Vitals thresholds](https://web.dev/articles/defining-core-web-vitals-thresholds)

## Self-review

| Category | Score | Evidence and remaining trade-off |
| --- | ---: | --- |
| Distinct visual identity | 16/20 | Ruled variance and contribution strips distinguish the report. The wordmark remains compact and restrained. |
| Typography and hierarchy | 13/15 | The signed change leads and numerical columns align. Supporting tool identifiers stay compact. |
| Composition and spacing | 13/15 | One ledger and the shortened empty Analyst pane replace equal visual containers. Evidence can lengthen the report below the fold. |
| Usability and functionality | 14/15 | Dated analysis, trace, position details, and recovery work in the browser. The fixture limits the set of available closes. |
| Component consistency | 9/10 | Shared tokens cover focus, surfaces, rules, and typography. Report and Analyst disclosures serve different roles. |
| Product-specific design | 9/10 | The signed baseline, close labels, and reconciliation are driven by the actual investigation payload. |
| Responsiveness and accessibility | 8/10 | Six widths, keyboard checks, and two axe states passed. Other browser and assistive-technology combinations remain open. |
| Interaction and polish | 4/5 | Completed replies lead with the result, and a failed prompt can be edited. Dense traces still require scrolling on small screens. |
| **Total** | **86/100** | Internal assessment based on the rendered review. |

Run from the repository root with `docker compose up --build -d`, then open [Risk Pilot](http://localhost:3000).
