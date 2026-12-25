# Design system: Coral

Warm grey paper on a felt desk. Content sits on cotton sheets, the chrome is an ink board, and the one thing the product
is known for is the statement: a ruled sheet of figures with a single pressed mark. Every value below lives in
`frontend/src/styles/tokens.css`. Change it there, nowhere else.

The theme is Coral from the Hallmark design skill, dealt for a signed-in analytics tool (genre modern-minimal, app scope).
The first lines of `app.css` hold the stamp, the critique, and the two answers recorded against the linter.

## Principles

1. **Paper, not glass.** Sheets, ruled lines and tabular figures. Surfaces have an edge and a soft cast shadow, never blur.
2. **One filled action.** The ink button is the only filled control on a page. Secondary actions are outlined. The pressed
   value of a joined choice control is a state, not a second action.
3. **Words carry meaning, colour only helps.** A change shows a sign and the word up or down.
4. **Show the shape of what is loading.** Grey placeholder lines in the layout of the content. No spinners.
5. **Calm errors.** One plain sentence, and a way to retry.
6. **The chrome stays out of the way.** The sidebar can be hidden. Page content never depends on it.

## Layout

| Part | Rule |
| --- | --- |
| Sidebar | Ink board, 17rem, fixed on the left. Eight places in three groups, separated by rules, no group headings. The current page is a cotton card. Foot: email, theme, Hide sidebar, Sign out |
| Hide and show | "Hide sidebar" at the foot of the sidebar. When hidden, a "Show sidebar" button appears in the top bar and the page uses the full width. The choice is kept on the device |
| Phones (under 60rem) | The sidebar becomes a drawer opened by "Menu". Escape, the scrim, or choosing a page closes it. Focus moves in and back out |
| Top bar | Sticky, desk colour. The primary action "New analysis" is always one tap away |
| Page | One cotton sheet per page, centred, at most 82rem. Narrow pages shrink the sheet (54rem, 70rem) instead of leaving it half empty |
| Sheet queries | Columns collapse by the width of the sheet (container query), because with the sidebar open the sheet is narrower than the window |
| Sign in, sign up, signed out | A cotton form sheet and a tilted receipt worked out from the sample file, with the pressed "Explained" mark |

## Colour

| Token | Light | Dark | Use |
| --- | --- | --- | --- |
| `--color-desk` | `oklch(94.3% .008 64)` with felt | `oklch(16.5% .009 50)` | the page behind the sheets |
| `--color-cotton` | `oklch(98.8% .0045 80)` with cotton | `oklch(25% .010 55)` | every sheet and raised card |
| `--color-ink`, `--color-muted` | near black, mid warm grey | near white, light grey | text. Both are 4.5:1 or better on cotton |
| `--color-rule`, `--color-rule-2` | light and mid hairlines | | rules between rows and under headings |
| `--color-board`, `--color-board-type` | `oklch(22% .011 40)`, near white | darker board | sidebar and the primary button |
| `--color-coral-deep`, `--color-focus` | `oklch(54% .165 29)`, `oklch(54% .17 30)` | lighter pair | link underlines, ranks, focus ring |
| `--color-paid` | `oklch(52% .15 33)` | lighter | the pressed mark only |
| `--color-error`, `--color-success` | red, green | lighter pair | falls and rises |

Texture comes from three generated SVG files in `public/textures/` (cotton, felt, ink). No CSS gradient is used anywhere
(a test enforces it). Print switches to white stock with no texture and no shadow.

## Type

| Role | Face | Notes |
| --- | --- | --- |
| Interface, headings, explanation | Bricolage Grotesque, 400 and 700 | Self-hosted from `public/fonts/` (SIL Open Font License, licence text beside the files). Stands in for General Sans, which cannot be loaded here |
| Figures | Geist Mono, 400 | Self-hosted. Tabular figures, used for money, ranks and dates |

Scale (ratio 1.2): 1, 1.2, 1.44, 1.728, 2.074 rem. Nothing is set under 1rem. Settings can raise the root size to 112.5% or 125%.

## Controls

| Control | Rule |
| --- | --- |
| Button | 2.75rem tall at least. Ink with a faint letterpress edge. Hover lifts 1px, press sinks 1px. `.quiet` is outlined |
| Link button | Underlined in coral, bold, 2.75rem hit area |
| Segmented | A groove with joined buttons. The chosen one rides as a cotton card |
| Field | Label above, hint, error below with `aria-describedby`. Inset edge, 6px radius |
| Table | Figures in mono, right aligned, firm rule under the head. On a phone each row restacks into a labelled list |
| Sidebar item | Icon and label, 2.75rem. Icons are drawn in `components/Icon.jsx`, always decorative |
| Danger button | Outlined in the error colour, never filled. Used once: Delete my account |
| Icon | A line that dips and recovers, with a coral point on the dip. Ink tile with a cream line, reversed for dark tab bars (`favicon.svg`). ICO, 180px and 512px PNG and `site.webmanifest` beside it |
| Pressed mark | `Explained`, coral, tilted, with an ink-noise mask. Decorative, so hidden from assistive tech and from print |

## Settings that change the look

Colour theme is saved to the account. Text size, spacing in tables and lists, movement, and the sidebar are saved on the
device (`lib/ui.js`) and applied as attributes on the root element before first paint (`theme-init.js`).

## Motion

Short (120 to 220 ms), `transform`, `opacity` and colour only. Nothing animates width, height or position. Everything stops
under `prefers-reduced-motion` and under the Movement setting.

## Accessibility checklist

Skip link, one `h1` per screen, visible focus ring (lighter on the board), 44px targets, 200% text without sideways
scrolling, labels on every input, live regions for status and errors, drawer focus management, `aria-expanded` on the
sidebar toggles.

## Rules the tests enforce

No gradients, no purple, no emoji, no text under 16px, no spinners, no inline styles. See `backend/tests/test_project_rules.py`.
Run `node <hallmark>/scripts/sloplint.mjs frontend/src --genre modern-minimal --scope app --render --url <running app>` to
check the design rules too.
