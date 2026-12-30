# 08 — Frontend and User Experience Audit

Evidence: `pilot/sovereign.html` (27 L), `sovereign.js` (381 L), `sovereign.css`,
`decision-workspace.js` (1,404 L), `home.js` (737 L), `weekly.js` (825 L),
`publication-studio.js` (147 L), `dashboard/*`, `pilot_ui_verification.py`,
`sovereign_ui_verification.py`, `docs/frontend-v2/*` (30 design documents).

**Limitation stated up front:** no HTTP server was listening during this audit
(`lsof` empty on 8780/8781/8782/8501; Colima stopped), so **no page was rendered and no
screenshot was captured**. Every statement below is from source inspection. The rendered-interface
verification the mandate asks for is therefore **not** part of this audit's evidence and must be
repeated once the VM is restored.

---

## 1. Structure of the Sovereign interface

`pilot/sovereign.html` is a 27-line shell: a rail of interface modes, a sidebar navigation, a
top bar (search, settings, alerts, avatar), a context bar (date, theme, analytical depth, focus
mode), `<main id="main">`, a hidden currency section, an inspector, a `<dialog>`, and a toast
region. All views are rendered client-side by `sovereign.js`.

**Pages implemented in `sovereign.js` (20 `case` branches, verified):**
`home`, `markets`, `atlas`, `compass`, `portfolio`, `allocation`, `strategies`, `asset`,
`forecast`, `risk`, `scenario`, `quant`, `performance`, `wealth`, `reports`, `operations`,
`models`, `universe`, `workspace`, plus action cases `search`, `settings`, `inspect`, `save`,
`collapse`, `focus`.

Analytical depth selector offers **Explorer / Professional / Expert** (default Professional), and
theme + focus mode are persisted (`#depth`, `#theme`, `prefs.mode`).

## 2. Security controls visible in the frontend (verified)

| Control | Evidence |
|---|---|
| Strict CSP | `pilot/sovereign.html:3` → `default-src 'none'; script-src 'sha256-__SCRIPT_HASH__'; style-src 'unsafe-inline'; connect-src 'self'; img-src data:; base-uri 'none'; form-action 'none'` — the script hash is **server-substituted**, so no inline script can be injected |
| No third-party assets | No CDN script, font, or analytics reference in the shell; fonts are served locally (`design_reference/.../fonts` copy into the image) |
| Session handling | HttpOnly + `SameSite=Strict` cookie, `Secure` when `pilot.secure`, `Max-Age` from the absolute session lifetime (`pilot_server.py:697-698`) |
| CSRF | Every state-changing POST requires `X-CSRF-Token` compared with `hmac.compare_digest` (`:966`) |
| No client-side authorisation | Role checks are server-side only; the client merely hides controls |

## 3. Accessibility and responsiveness

| Aspect | Evidence | Assessment |
|---|---|---|
| Skip link | `pilot/sovereign.html:18` `<a class="skip" href="#main">Skip to content</a>` | Present |
| ARIA labelling | 4 `aria-*` attributes in `sovereign.html`, 26 in `decision-workspace.html` | Thin on the shell; richer on the workspace |
| Keyboard | `pilot_ui_verification.py` exercises `⌘K` search, `data-act` buttons, focus mode | Covered by the existing harness |
| Responsive ranges | `pilot_ui_verification.py:641-653` tests **1920×1080, 1440×900, 1366×768, 1024×768, 768×1024, 390×844**; `sovereign_ui_verification.py:41` tests 1440/1280/768/390 | Matches the V1-23 requirement list except 320 px |
| 200% zoom | `pilot_ui_verification.py:488-495` sets `root.style.zoom='2'` and asserts no overflow | Present |
| Reduced motion | `matchMedia('(prefers-reduced-motion: reduce)')` respected (`pilot_server.py:228` inline behaviour switch) | Present |

**UX-01 (P2):** the shell carries only 4 ARIA attributes and `benchmark.html`,
`login.html`, `macro-monitor.html` carry none. With 20 pages rendered by one script, there is no
systematic focus-management or landmark discipline. An accessibility audit (axe or equivalent)
has not been recorded as evidence in this repository.

**UX-02 (P2):** 320 px, the narrowest viewport in the requirement list, is not exercised; the
smallest tested width is 360/390 px.

## 4. Information architecture

Strengths:

- A single coherent shell with a mode rail and a consistent page registry — the interface is one
  environment, not a set of unrelated modules.
- Analytical depth is a first-class control rather than a hidden setting; that is the right way to
  serve both a private investor and an analyst.
- The footer states the scope permanently: `Research only` / `Research environment · no trading`
  (`sovereign.html:21`), and the brand block reads `REGIME / SOVEREIGN INTELLIGENCE`.
- Legacy access is preserved through an explicit `All research tools` link to `/classic` — the
  redesign did not delete the older dashboard.

Weaknesses:

- 20 pages is a lot of surface for a single-operator pilot; discoverability of `quant`, `models`,
  `universe`, `operations` for a non-technical user is untested in this audit.
- Two frontends (`pilot/` and `dashboard/`) mean two visual languages reachable from one session.

**UX-03 (P1, conditional):** with the server down, the user-facing behaviour of the reload path
is unverified. `pilot/sovereign-services.js` handles fetch failures, but the error-state rendering
could not be observed. This must be part of staging acceptance (see 23).

## 5. Verdict

The frontend is **institutionally credible in construction** (strict CSP, no third-party assets,
persisted preferences, depth modes, responsive matrix, zoom test, skip link, research-only
labelling) and **unverified in appearance** at this moment because nothing is running. No code
defect was found by inspection. The gaps are measured evidence: no recorded accessibility audit,
no 320 px coverage, and no rendered verification in this audit.
