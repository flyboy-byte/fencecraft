# App design system

Started 2026-12-04 (owner: "polished per competition"). Every screen uses these pieces; a new screen adds no colours,
sizes or one-off button styles of its own. Code: `app/web/app.css` (tokens at the top), `icon()` in `app/web/ui.js`.

## The idea
A field instrument: the map is the product, and status is read at a glance by someone outdoors on a phone. Calm warm
neutrals, one pasture green for actions, and signal colours only for meaning (red outside, amber cue, violet check
collar, grey not heard). Dark mode is a first-class theme, not an inversion.

## Tokens
| Token | Use |
|---|---|
| `--bg`, `--card`, `--raised` | page, surfaces, controls on a surface |
| `--ink`, `--muted`, `--faint` | text: primary, secondary, hints and chevrons |
| `--line`, `--hair` | control borders; list dividers and card edges |
| `--accent`, `--accent-soft` | the one action colour; selected states |
| `--ok`/`--warn`/`--bad`/`--check` (+ `-soft`) | status text on its soft tint |
| `--glass` + `.glass` | anything floating over the map |
| `--r-sm` 10, `--r` 14, `--r-lg` 20 | controls, cards, sheets |
Type: Inter (vendored, OFL, `vendor/inter-var.woff2`), tabular numbers. 26/21/17 headings, 15 body, 13 secondary,
11.5 uppercase eyebrow.

## Pieces
| Piece | Class | Where |
|---|---|---|
| Floating status card | `#ranch-brief.glass`, `.brief-main`, `.brief-chips` | Map: one headline (move, herd's paddock, or fence) and status chips |
| Floating map buttons | `.fab.glass`, `.layers` popover, `.seg`, `.toggle` | Map: History, Layers (background, grazing, legend), Show all |
| Grouped list | `.list > .item` (`.lead`, `.title`, `.sub`, `.end`), `.list-head` | Herd, Alerts |
| Filter chips | `.chips` | Herd filters, "Pulsed most" |
| Tag | `.tag.ok/.warn/.bad/.check` | status beside a row |
| Stat strip / tiles | `.stats`, `.tiles` | animal sheet, More, alert digest |
| Bottom sheet | `#sheet` with grab handle, `.sheet-head` | animal and paddock sheets |
| Segmented control | `.seg` | time ranges, map background |
| Icons | `icon(name)` | nav, map buttons, alert leads |

## Rules
- One headline per screen; numbers big, words small.
- Status is colour + word, never colour alone.
- Lists are one grouped card, not a card per row.
- Anything over the map floats on glass; nothing pushes the map down except the header and demo strip.
- Explanations go in Layers, About or a sheet, not on the first screen.

## Done and not done
Done 2026-12-04: shell, map, Herd, Alerts, More, animal sheet, paddock sheet, Fence panel lists (paddocks, marks,
move card with a capped collar list), About, login and "Make your own ranch" screens.
Editors (paddock, fence, move) got a section header, stacked name field, draw hint with size, compact toolbar and a
sticky save bar; the playback bar a grab handle and pill controls (2026-12-04, after the deploy).
Rotation as a timeline, rotation editor with numbered steps, strip-graze with segmented choices, sandbox Ranch tab
(clock card, herd snapshot, settings row, Start over) and the settings faults control: done 2026-12-04.
Not hand-tuned yet: the settings dialog's rows, Herd groups card, alert settings form in More. Desktop layout not checked. Checked at 390 px light and dark against
the live API through a read-only preview (2026-12-04).
