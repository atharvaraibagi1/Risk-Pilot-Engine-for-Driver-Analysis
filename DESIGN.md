# Risk Pilot design

Risk Pilot is a synthetic Treasury risk workspace. A risk analyst compares two certified closes, identifies the positions and drivers behind the change, and checks the source records. An investigation can begin in the Analyst pane and return to the report for drill-down.

## Direction

| Direction | Form | Trade-off |
| --- | --- | --- |
| Trading blotter | Compact sans-serif, near-black, dense column grid, and fast keyboard access. An aligned quote strip anchors the screen. | Fast for monitoring many live instruments. The simulated close analysis has fewer numbers and needs more room for attribution. |
| Audit workbook | A quiet, neutral case ledger with evidence and chronology side by side. Monospaced references give the report trail a strong presence. | Strong for checking completed cases. Exposes more evidence than an analyst usually needs on the first read. |
| Financial close report | Geist for headings and reading, tabular figures for comparison, orange for adverse movement and active actions. A ruled report reads from close-to-close variance to attribution and positions, with a separate Analyst pane. | Makes one investigation legible at a glance. Longer evidence belongs under explicit disclosures. |

Use the close-report direction. It is **precise, restrained, tactile, and legible**. Its signatures are the zero-centred driver chart and the close-to-close headline with aligned reference and closing values. Both have analytical meaning.

## Foundations

- Use Geist for interface text. Reserve Geist Mono for tool names, dates, and record IDs. Use tabular digits for amounts. The lead variance is the largest figure, followed by the two observed values, report and section headings, body copy, and small supporting labels.
- The canvas is obsidian black `#0c0b0a`, with two warm surfaces `#131210` and `#1b1815`. Text `#f2ede7` and muted text `#b5a99c` carry the hierarchy. Orange `#ff9556` marks focus, actions, and adverse figures. Signed amounts, axis direction, and written verification statuses convey meaning independently of color.
- Use the shared 4, 8, 12, 16, 24, 32, and 48 px spacing scale. Reserve enclosing surfaces for independent interactions. Use rules and alignment for report sections.
- At wide widths, keep the report and Analyst visible together. At compact widths, show one pane at a time with both destinations reachable in the header. Preserve the report order and keep reference values available on small screens through the position disclosure.

## Components and interaction

- The variance headline gives the metric, scope, and dates. Reference and closing values share the same visual scale. Use the report currency consistently.
- Contribution marks share a real zero baseline and a common numerical scale. Keep each signed amount visible, including values too small to make a prominent mark. Use a ledger for positions. Row disclosures add position IDs, reference values, and DV01.
- The Analyst composer is the primary action. Show actual tool activity in sequence and open the most recent trace by default. Provide a separate completion announcement for assistive technology. A failed question can be edited and sent again.
- Put methodology, residuals, source batches, and calculation IDs behind the evidence disclosure. Keep the reconciliation outcome visible at rest.
- Use native buttons, headings, table headers, and disclosure controls. Support visible keyboard focus, short labels, comfortable target sizes, overflow at narrow widths, and reduced motion. Use brief transitions for feedback on interactive controls.
- Keep API payloads, certified data, financial calculations, and unit conventions in the existing services. Read reports from the current endpoints.

Avoid KPI card grids, decorative chart backgrounds, badges that repeat the surrounding label, and panels that enclose single values. The report order should follow the analyst’s questions about magnitude, cause, position, and evidence.

## References

The aligned ledger draws on general data-table conventions. The Analyst emphasizes status visibility and recovery. Accessibility checks use WCAG 2.2 as a reference. [Carbon data tables](https://carbondesignsystem.com/components/data-table/usage/) · [Nielsen Norman Group heuristics](https://www.nngroup.com/articles/ten-usability-heuristics/) · [WCAG 2.2](https://www.w3.org/TR/WCAG22/) · [Vercel Web Interface Guidelines](https://github.com/vercel-labs/web-interface-guidelines)
