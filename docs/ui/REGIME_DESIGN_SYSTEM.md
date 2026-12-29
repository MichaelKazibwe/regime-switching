# REGIME design system

The authenticated shell composes dashboard/investor.css, pilot/pilot.css and pilot/decision-workspace.css in order. Change semantic tokens on the body in investor.css. Keep layout rules scoped to a component. The pilot has no additional UI dependencies. The credential form uses its own minimal inlined stylesheet under the existing content security policy.

Use Inter with native UI fallbacks. Use IBM Plex Mono, ui-monospace or Menlo for compact numerical data and identifiers. Fonts are not downloaded. Body type is 14px with tabular figures. Titles use 28–32px, section headings 19px, subheadings 16px, tables 13px and proposal figures 23–32px on desktop. Use an 8px spacing unit, 12px card radius and 8px control radius. Reduce padding on tablets and stack the portfolio panels below 1050px.

A new browser starts in dark mode. The keys regime.theme and regime.rail contain only display preferences. Blocked storage retains in-page controls. The URL fragment retains the active view. Investment inputs, holdings and credentials do not belong in display preferences.

Use a paper-coloured print surface. Keep signed PDF files and schemas intact. Only rebuild a signed report using its approved generation and verification process.
