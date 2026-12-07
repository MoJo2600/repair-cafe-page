# UI Style Guide

How the Repair Café app presents information. Every page follows these rules; the
shared components in `frontend/src/components/ui/` implement them, so pages use those
instead of styling things themselves. Base: Vuetify 4 (Material Design 3) defaults.

Enforced by lint (`frontend/eslint.config.js`): outside `components/ui/`, no raw
`<v-chip>` (except closable filter chips) and no palette colors (`teal`, `grey-*`, …)
in `color` / `dot-color` / `bg-color`. Admins see every building block at `/styleguide`.

## Principles

1. **Built for the workbench.** Tablets and the shared workshop PC, used with dirty
   hands and in a hurry: large touch targets (≥ 48 px), the next step always visible,
   few taps for the main flow (scan → log work → close).
2. **One meaning per color.** A color either says *which status a repair has* or
   *how an action went* — never both.
3. **Same thing, same look.** A status, a person, a date or a repair number looks the
   same on every page. If two pages show it differently, one of them is wrong.
4. **Structure through layout, not decoration.** Cards, spacing and headings group
   information; color and chips are reserved for things that need to stand out.
5. **Calm by default.** Most text is plain. Emphasis (color, chips, bold) is rare, so it
   still means something.

## Colors

| Role | Token | Used for | Never for |
|---|---|---|---|
| Brand / action | `primary` | main buttons, links, selected navigation, featured surfaces | statuses, messages |
| Repair status | `status-open`, `status-in-progress`, `status-repaired`, `status-not-repaired` | status chips, repair number avatars, status buttons | anything else |
| Feedback | `success`, `info`, `warning`, `error` | toasts, alerts, form validation, VDE test result, destructive actions (`error`) | statuses, decoration |
| Neutral | default surface / `medium-emphasis` text | everything else | — |

Status hues stay as people know them (amber = open, blue = in progress, green =
repaired, red = not repaired), but as their own theme colors, defined once in
`plugins/vuetify.ts`. No palette colors (`teal`, `grey-darken-1`, `blue-lighten-1`, …)
in templates.

## Chips

Chips are only for **short values from a fixed set** that the user scans for.

| Value | Component | Look |
|---|---|---|
| Repair status | `StatusChip` | tonal, status color, status icon, square corners (`label`) |
| Category (repair type) | `TagChip` | tonal, neutral, `mdi-tag-outline` |
| Count (tabs, section headers) | `CountBadge` | x-small, neutral |
| Active / inactive (users, settings) | `StatusChip` (generic variant) | tonal, success / neutral |
| Active filter (e.g. customer in the repair list) | `v-chip closable` | tonal, removable |

**Not chips:** people, dates, durations, free text, IDs, anything clickable that is
really a button.

## People

People are shown with `PersonLabel`: uploaded avatar or role icon + full name. If the
user has not uploaded an avatar, the role icon remains the fallback.

| Role | Icon | Example |
|---|---|---|
| Customer (Kunde) | `mdi-account` | 👤 Erika Muster |
| Repairer (Reparateur, assignee) | `mdi-account-wrench` | 🔧 Hans Müller |
| Author of an entry, tester (Prüfer) | no icon, after the date | 03.11.2026, 16:09 · Hans Müller |

- Name format everywhere: **Vorname Nachname** (helper `personName()`); fallback is
  the username, then "–". Nobody builds names by hand.
- Avatars belong only to application users. They are circular, use `UserAvatar`,
  and appear beside user names in navigation, profiles, repair activity, user
  administration, and user pickers. Invalid or missing images fall back to the
  generic account icon; customer names continue to use the customer role icon.
- Contact details (phone, e-mail) only where you'd act on them (repair detail,
  customers), as tap-to-call / tap-to-mail links.
- "Nobody assigned" is shown as text in `medium-emphasis`: *Niemand zugewiesen*.

## Repair identity

- Repair number: `#23` in text; in cards and headers an avatar with the number in the
  repair's status color (`RepairNumber`).
- Title of a repair is the device (`geraet_art`).
- **Device picture** (`DevicePhoto`): the repair's one device photo; without one, a
  light placeholder with the category's icon (`domain/repairCategory.ts`). A device has
  exactly one photo (a new one replaces it, enforced by the API); further photos belong
  to log entries. Live captures use a portrait 3:4 frame. Keep selected and stored images
  completely visible without cropping, especially for portrait phone photos, and open a
  larger in-page viewer when the image is selected.
- **Fixed order** everywhere a repair is shown (cards, summary, "Nächste Reparatur"):
  1. picture (on the left where there is room), 2. number + device, 3. **meta row** (`RepairMeta`):
  status chip, then category chip; the status may be shown again even where the
  context already shows it (e.g. the status panel on the work page), 4. people, one
  per line: customer, then repairer,
  5. content (defect, latest entry, ...).

## Dates and numbers

- Always German format, independent of the browser language: `03.11.2026`,
  `03.11.2026, 16:09`. Helpers in `utils/date.ts`.
- Durations: `45 Min.`

## Typography

| Element | Class |
|---|---|
| Page title | `text-headline-small` (in `PageHeader`) |
| Section title | `text-title-large`, with a leading icon |
| Card title | `text-title-large` |
| Field label above a value | `text-title-small text-medium-emphasis` |
| Body text | Vuetify default within `v-card-text`; use `text-body-large` only for deliberately emphasized card text |
| Navigation and interactive list labels | default Vuetify body sizing; do not use `text-label-*` |
| Meta (dates, authors) | `text-body-small text-medium-emphasis` |

## Layout

- Pages: `<v-container fluid class="page-container">` (max width 1400 px, centered;
  defined in `src/styles/main.css`), `PageHeader` (title, optional subtitle and actions),
  content in cards. Only the lock screen (wall display) is wider.
- User pages are split by responsibility: `Mein Profil` is read-only and shows
  assigned repairs; editable account data and avatar upload/removal live under
  `Kontoeinstellungen`, with password and PIN controls only on `Sicherheit`.
- Action bars and step content line up with the page content (no extra side padding).
- Spacing on the 4 px grid; between cards `mb-4`, inside groups `ga-2`.
- Application-wide colors and component defaults are owned by
  `frontend/src/plugins/theme.ts`. Components use semantic theme roles instead of raw
  palette values or repeated component styling.
- The visual system is a restrained Modernize-style theme: cool neutral page
  backgrounds, white elevated surfaces, generous 8–12 px radii, subtle borders and
  soft shadows. The app bar stays neutral so primary blue remains meaningful for
  selected navigation and actions.
- Small screens: one column, tabs instead of side-by-side sections, the main action in
  a bottom bar or `v-fab`; dialogs fullscreen (`ResponsiveDialog`).
- Tables on small screens: no column header; each row becomes one compact entry in the
  same order as cards (number, title, meta row, people, meta line), secondary actions
  in a ⋮ menu. Search, sorting and paging stay those of the table.
- Full table pages use the banner variant of `PageHeader`, with the page's navigation
  icon and a live item count. Data tables use `DataTableCard`: search, optional
  filters, metadata and primary actions share one toolbar above the table. Keep
  list-specific row rendering and actions inside the page or feature component.
- Loading: skeletons in the shape of the content; empty: `v-empty-state` with icon and
  one sentence.

## Buttons and actions

| Action | Look |
|---|---|
| The main action of a view (one per view) | `variant="flat"`, `size="large"` on touch views |
| Status change | color of the target status, status icon |
| Secondary actions | `variant="tonal"` or `text` |
| Destructive (delete, deactivate) | `color="error"`, `variant="text"`, always with confirmation |
| Icon-only buttons | always with `aria-label` |

Always set `variant` explicitly: Vuetify picks different defaults by context (e.g.
`text` inside `v-card-actions`), so the same action would look different on every page.
Desktop table rows use `TableRowActions`: one labeled primary action plus an overflow
menu for secondary or destructive actions. Mobile table rows keep their compact,
card-like action layout.

## Action feedback

- Use `useToast()` for the result of every completed user action: success, warning
  and recoverable API failure.
- Do not show green success banners after saves. Toasts are transient and keep the
  page layout stable.
- Keep an inline `v-alert` only for content the user must resolve before continuing,
  such as a validation/server error inside an open dialog or a persistent load state
  with a retry action.
- Avoid reporting the same result both inline and as a toast.

## Wording

German throughout; no English UI text (today e.g. the QR scanner still says "Scan QR
Code"). "du" towards helpers, "Sie" in everything the customer reads or signs
(disclaimer, cancellation). Short labels, verb + object: "Reparatur starten",
"Logeintrag speichern".
