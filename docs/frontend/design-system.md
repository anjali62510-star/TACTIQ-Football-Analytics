# Frontend design system

## Scope

Day 15 establishes the React, TypeScript and Vite UI foundation. The design-system preview remains available in the reference navigation. Match Explorer and Match Center are documented in [Match workspace](match-workspace.md). Other destinations show an explicit planned state.

## Run locally

Use Node.js 24 and pnpm 11.25.0. From the repository root

```powershell
Set-Location frontend
pnpm install --frozen-lockfile --ignore-scripts
pnpm dev
```

Open the local URL printed by Vite. Run `pnpm typecheck`, `pnpm test` and `pnpm build` from the same directory. The production output is written to the ignored `dist/` directory. No backend process is required for the preview.

## Structure

| Path | Responsibility |
| --- | --- |
| `src/styles/tokens.css` | Color, type, spacing, border, radius, shadow, layout and transition tokens |
| `src/styles/app.css` | Shared component styles and responsive rules |
| `src/components/ui.tsx` | Buttons, fields, tabs, tables, feedback and panel primitives |
| `src/components/Icon.tsx` | Shared line icons and brand mark |
| `src/components/AppShell.tsx` | Navigation, breadcrumb and responsive shell |
| `src/navigation.ts` | Planned destinations and grouping |
| `src/pages/Foundation.tsx` | Interactive design-only component preview |
| `tests/foundation.test.mjs` | Server-rendered semantic and navigation checks |

The CSS variables in `tokens.css` define the visual palette and scales. Media queries in `app.css` use the documented 64rem and 42rem breakpoint values because CSS custom properties cannot be used directly in media-query conditions. Update the matching tokens and queries together when changing breakpoints.

## Usage

The preview includes palette swatches, type specimens, button variants, badges, a tooltip, searchable and filterable sample fields, tabs, loading and error states, a chart frame and a placeholder statistic card. The sample fields illustrate UI states and do not represent football results.

Navigation uses URL fragments and supports browser back and forward. The mobile menu supports keyboard dismissal. Tabs support arrow, Home and End keys. Tables use captions and column headers. Focus indicators and reduced-motion preferences are supported.

## Verification and limitations

TypeScript runs in strict mode. The Node test runner checks rendered semantics and navigation. Desktop and a 390px mobile viewport were visually checked in Edge. Browser automation and a dedicated accessibility audit are not configured. There is no lint configuration yet.

The match workspace consumes the API through the local Vite proxy. The backend uses local SQLite storage. Design-only samples remain confined to the preview.
