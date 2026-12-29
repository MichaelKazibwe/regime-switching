# Accessibility review

The pilot uses native buttons, field labels, summaries, headings, sorted table header states and a labelled keyboard-accessible comparison chart with text output. The navigation uses line icons with accessible names and programmatic selection. The dark and light palettes use text and shape as well as colour. Reduced motion disables transitions. OS-native date and selection popups remain platform-dependent.

The first Chromium screen flagged low contrast in headers, labels, tags, allocation tiles and news topics. Manual review also found light-theme titles against dark gradient backgrounds and a partly clipped mobile navigation label. The redesign replaced the hero gradients with a bordered surface and reflowed the navigation. The remaining light proposal date was given a darker foreground.

The final contrast screen measured rendered text against opaque CSS backgrounds inside the active panels. It used 4.5:1 for normal text and 3:1 for large text. It reported no below-threshold pairs across 6,964 Chromium, 7,255 WebKit and 7,272 Firefox measurements. Measurements include repeated content. Transparent layers with uncertain compositing, disabled controls, native menus, icons, canvas pixels, SVG, pseudo-elements, focus and offscreen interactions were not fully assessed. The test did not certify WCAG conformance.

The browser checks used reduced motion and keyboard Home on the comparison chart. A real screen-reader review, OS forced colours, browser zoom beyond viewport emulation and assisted navigation across every dialog remain separate validation tasks.
