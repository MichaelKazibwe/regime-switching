# Component guidelines

## Research overview

The portfolio selector controls weekly proposal metrics, risk shocks and review links. The daily reporting selector is independent. A weekly proposal is neither a funded account nor a historical return series. The macro strip consumes the existing dated shadow forecast only if the session agrees with publication evidence. The alternative signal cannot override the proposal.

Load historical comparison on demand. The underlying Growth & Resilience and 60/40 US series are independent of the weekly selector. Let V(t) be the verified growth multiple at displayed close t. Return is V(t)/V(first) − 1. Drawdown is V(t)/max(V(first)…V(t)) − 1. Both reset at the first displayed close. Presets use the last observed close on or before the requested boundary. A custom interval includes observed dates inside its endpoints. No interpolation is used. CSV values are decimal ratios. The keyboard supports Home, End and both horizontal arrows.

## Interaction

Build buttons and labels with native controls. Use the existing navigation dispatcher, visible focus, meaningful labels, role-specific review handlers and explicit disclosure text. Never interpret a positive change in risk as a gain. Keep missing and zero observations distinct. Review disclosures and data warnings stay in view. Put trace identifiers and audit descriptions in expandable evidence.

Use the holdings search, invested-only filter and sort buttons to inspect the saved plan. The allocation map starts with weighted holdings. Show full universe restores eligible zero-weight tiles. The separate registry filter continues to expose additional instruments. The currency shortcut focuses the converter at the end of the page and retains the original stress and download controls.
