# TACTIQ product design system

## Direction

The Electric Sports-Tech interface pairs midnight surfaces with cyan interaction states. Amber identifies warnings and selected football categories. Violet distinguishes interpretation and secondary analytical emphasis. Source values remain visible alongside their units and coverage.

## Tokens

The shared implementation lives in `frontend/src/styles/product.css`, with base tokens in `tokens.css`. Overview composition lives in `overview.css`.

| Role | Value |
| --- | --- |
| Background | `#080D19` |
| Surface | `#111A2B` |
| Primary action | `#00E5FF` |
| Text | `#EDF4FF` |
| Secondary text | `#91A4BC` |
| Warning | `#FFB547` |
| Secondary emphasis | `#A998FF` |

Use Segoe UI with system fallbacks. Reserve monospace for source identifiers, score displays and compact numerical references. Use tabular numerals for comparable values.

## Components

- The application shell provides grouped navigation, breadcrumbs, global search and a mobile navigation drawer.
- Page headers identify the workspace. Profile marks derive from source names and carry no independent statistical meaning.
- Panels contain related content. Cards identify selectable records or summarize measurements.
- Controls have visible labels, keyboard focus and explicit selected states. Global search supports Ctrl+K or Command+K, arrow keys, Enter and Escape.
- Tables retain headers and scroll within their containers when necessary. Charts provide legends, direct values and accessible controls.
- Loading, empty and error states preserve the surrounding context and offer retry where appropriate.

## Football data

The overview pitch drawing is a decorative coordinate reference. Shot and passing plots use recorded source coordinates. Passing-network nodes represent average pass origins. They do not represent continuous tracking. Keep missing values and sample limitations visible.

## Responsive behavior

Layouts adapt to the available width. The mobile navigation drawer supports Escape and keyboard focus containment. Motion respects the reduced-motion preference. Verify desktop, tablet and mobile layouts using the browser tests in `frontend/e2e/`.
