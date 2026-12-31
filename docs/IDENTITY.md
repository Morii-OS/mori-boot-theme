# Mori Bloom — the identity specification

The single place Mori's visual identity is written down: the symbol, the palette,
the clearspace, and every surface that carries the brand with the exact file it
needs.

**Since 1.4 the files are not in this repository.** One component cannot own the
mark that every component draws, so the masters live in
[mori-toolkit](https://github.com/Morii-OS/mori-toolkit) at `data/brand`, are
installed to `/usr/share/mori/brand`, and are reached by every consumer through
one resolver. This document is the specification; the toolkit's directory is the
asset, and this repository is one of the asset's four consumers along with the
menu bar, the About page and the login screen.

## 1. The symbol

The Mori Bloom is four rounded petals in a 2x2 arrangement, meeting at one centre
across a narrow gutter, with the two petals on one diagonal carrying more ink than
the two on the other. It is 180-degree rotationally symmetric, and symmetric about
both diagonals in shape.

It is **measured, not drawn**. `mori-toolkit/scripts/generate-identity.py` takes the
reference sheet the developer approved — one raster, 886 x 1774, carrying the mark
twice: a dark panel over a black field and a light panel over a near-white one — and
recovers from it, for each panel, the alpha of the ink (by un-premultiplying against
that panel's own field, because colour-keying fails: the light petals reach 255
against a 254 background and the dark ones reach 0 against black), the four
connected components (fitted with rounded rectangles by maximising IoU, averaged
over the reference's own 180-degree pairs so the mark comes out exactly symmetric),
and the tone inside each petal (sampled as gradient stops). The script reproduces
the committed masters byte for byte, and a test asserts it.

Geometry, from `data/brand/geometry.json`, on a 1000-unit square canvas:

| Quantity | Value |
|---|---|
| Canvas | 1000 x 1000, centre at (500, 500) |
| Petal | rounded rectangle, 392.35 x 424.67 |
| Petal corners | 178.22 on the two sides, 41.72 at the centre, 0 at the outer corner |
| Gutter | 33.15 across, 29.83 down — 8.4 % and 7.0 % of a petal |
| Mark | 817.85 x 879.17, centred, in a height of 880 units |
| Clearspace inside the canvas | 9.1 % of the canvas to either side, 6.0 % above and below |
| Fit against the reference | IoU 0.9986, 0.9972, 0.9984, 0.9961 for the four petals |

The gutter is not decoration: it is what separates four petals from one blob, and it
is 33 units of a 1000-unit canvas. At 16 px that is half a pixel. Hence three masters.

### The tone

The mark is monochrome — one ink, `#FFFFFF` on a dark ground and `#000000` on a light
one — and carries no palette colour at all. What makes it a bloom rather than a
stencil is that its ink is *uneven*: measured on the reference's dark panel, the
top-left and bottom-right petals hold 0.19 of the field and the top-right and
bottom-left hold 0.82. That pairing is on the diagonal, which is why the mark is
180-degree symmetric and not mirror-symmetric in tone. The tone master keeps the
gradient inside each petal as measured stops; the symbolic and micro masters drop it
and keep the pairing as two ink weights.

| Variant | Files | What it carries | Use |
|---|---|---|---|
| Tone | `mori-bloom{,-dark,-light}.svg` | the measured fold, the measured alpha | the boot splash, the About page — anywhere the mark is the subject and is 48 px or more |
| Symbolic | `mori-bloom-symbolic{,-dark,-light}.svg` | two ink weights, gutter opened 2.4x | panels, toolbars, the login and lock screens, documents |
| Micro | `mori-bloom-micro{,-dark,-light}.svg` | two ink weights, gutter opened 3.2x | the menu bar and anything at 16 px |

The opening scales are measured, not chosen: 2.4 is the smallest gutter that keeps
four separate petals when the symbolic master is rasterised from 22 px down, and 3.2
is the one that keeps them at 16 px. Nothing else about the mark changes between the
three - same petal geometry, same pairing, same ink.

`-dark` and `-light` are named for the **ground** they are for: `-dark.svg` is light
ink, for a dark field. A consumer never picks a colour; it says which way up its
ground is:

```cpp
cutefish::ui::branding::markFile(/*darkGround=*/bar->lightContents(),
                                 cutefish::ui::branding::Variant::Micro);
```

The same function in Python, `artwork/brand.py`, is what the renderers in this
repository use, and `artwork/ci-brand.sh` fails if the two search orders drift apart.

### Clearspace and minimum size

The canvas carries its own clearspace — 9.1 % of its width on either side, 6.0 %
above and below — which is 0.10 of the mark's height. Beside text or another mark,
keep one petal's width (0.45 of the mark's height) between the *ink*, and treat the
mark's box as its ink rather than its canvas, or the spacing reads as loose.

| Context | Minimum | Variant |
|---|---|---|
| Screen | 16 px | Micro |
| Screen, beside text at panel size | 22 px | Symbolic |
| Screen, as the subject | 48 px | Tone |
| Print | 6 mm | Tone |
| Favicon | 16 px | Micro |

Below 16 px even the opened gutter fails and the four petals read as a cross; the
mark is not drawn smaller than that anywhere, and nothing draws one master at all
the sizes.

## 2. The palette

`#FFF3E2` is not new: it is already the warm ground in the foundation diagrams at
`mori-os/docs/images/architecture/`. The rest are the muted tones those documents
describe, fixed here. **These are the only colours Mori artwork may hardcode**, and
`artwork/check-assets.py` says so: it reads every colour in the files that carry
colour into shipped bitmaps and fails on one that is not listed below.

| Role | Name | Hex | sRGB floats | Where |
|---|---|---|---|---|
| Primary | Mori Sage | `#9FB79A` | 0.624 0.718 0.604 | progress fill, selection text, the GRUB mark |
| Primary, deep | Mori Sage Deep | `#6F8A6C` | 0.435 0.541 0.424 | GRUB background mark, muted edges |
| Accent | Mori Teal | `#4F8B86` | 0.310 0.545 0.525 | mid petals where a tone is wanted |
| Accent, deep | Mori Teal Deep | `#2F5B58` | 0.184 0.357 0.345 | GRUB selection |
| Background | Mori Cream | `#FFF3E2` | 1.000 0.953 0.886 | light ground, bullets, GRUB wordmark |
| Background, soft | Mori Lavender | `#CFC7E6` | 0.812 0.780 0.902 | secondary light ground, wallpapers |
| Ink | Mori Ink | `#16211F` | 0.086 0.129 0.122 | GRUB message background |
| Ink, raised | Mori Ink Raised | `#22302D` | 0.133 0.188 0.176 | dialog plates |
| Field, top | — | `#1C2826` | 0.110 0.157 0.149 | GRUB gradient start |
| Field, bottom | — | `#101817` | 0.063 0.094 0.090 | GRUB gradient end, darkest desktop field |
| Boot field | — | `#000000` | 0.000 0.000 0.000 | the boot splash's field, and nothing else |

Seven more values appear in shipped artwork and are named here rather than allowed
silently — a colour that ships in no list is a colour no reviewer can account for.
They are chrome, not brand: none of them may be used as a brand colour.

| Hex | Where |
|---|---|
| `#31423E` | the password plate's hairline |
| `#3A4E49` | the entry field's hairline |
| `#2A3A37` | the progress track |
| `#141D1B` | the GRUB frame's ground |
| `#2F403C` | the GRUB frame's hairline |
| `#C9D6CB` | GRUB message, item and entry text |
| `#E8EFE7` | GRUB's brighter entry text |

Rules:

- Never pure black, never pure white as a *ground* — except the boot splash, which is
  pure black and has been decided so rather than drifted so. The darkest desktop field is
  `#101817`, the lightest `#FFF3E2`. A splash is written on a panel that is off, in a room
  that may be dark, at the one moment Mori is not yet a desktop: any field lighter than
  `#000000` is a rectangle the boot has to be inside, and `#000000` is the only colour that
  is not a choice about a panel. The mark's own ink is the other exception and has to be:
  `#FFFFFF` and `#000000` at measured alpha are what the reference is made of.
- Because the splash field is `#000000`, everything on it is light ink. That is the whole
  reason `-dark` exists and the reason `artwork/check-assets.py` measures the rasters
  instead of trusting their names: a master whose fold gradients carry `stop-opacity` but
  no `stop-color` rasterises black (SVG's default stop colour), and a black mark on a black
  field is a splash with nothing in it.
- Tone belongs to the surfaces where the mark is the subject — the splash, the About
  page. Everywhere it is a control or a label's neighbour it is symbolic or micro, and
  a second full-colour bloom in the same view is two things competing to be the logo.
- The accent is not a brand colour and must not be baked into artwork: it is
  `Highlight`, whatever the user chose in Settings.

## 3. Surfaces

Every place the identity appears, what it needs, and where that file goes.

| # | Surface | Asset | Size | Format | Repository | Status |
|---|---|---|---|---|---|---|
| 1 | Organisation avatar | composed: `mori-bloom.svg` + wordmark | 1200 × 300 crop, or 400 × 400 symbol | PNG | GitHub setting, not a file | spec here; upload pending owner |
| 2 | Boot splash | `mori-bloom-dark.svg` | 192 × 192 (2x of a 96 logical mark — a third of what the splash drew until 1.4.1), drawn at 1:1 wherever the panel holds it, centred | PNG | mori-boot-theme | **done** — 4.6 s on `#000000`, the mark alone, ending on the mark itself |
| 3 | Boot splash dialog | `mori-bloom-symbolic-dark.svg` + plates | 720×168, 640×64, 32×32, 56×56 | PNG | mori-boot-theme | **done** |
| 4 | Boot menu | `geometry.json`, drawn as paths | 1920×1080, 1200×480, 1120×76, 48×48 | PNG | mori-boot-theme | **done** |
| 5 | Login screen | `mori-bloom-symbolic-{dark,light}.svg` | 128 px | SVG | mori-compositor (`src/auth`) | **done in 1.4** |
| 6 | Lock screen | the same view as row 5 | 128 px | SVG | mori-compositor (`src/auth`) | **done in 1.4** |
| 7 | Menu bar | `mori-bloom-micro-{dark,light}.svg` | 16 px in a 40 px cell, no text beside it | SVG | mori-compositor | **done in 1.4** — it is the bar's leading control and opens the session menu |
| 8 | Application icons | per-app mark on the rounded-square bloom plate | 16–1024 px, 48 grid | SVG + PNG | mori-icon-theme | not started |
| 9 | System icon / About | `mori-bloom{,-dark,-light}.svg` | 96 px on the page | SVG | mori-settings | **done in 1.4** — no copy installed by Settings any more |
| 10 | Wallpapers | the *petal* as motif on `#FFF3E2` / `#CFC7E6` / `#101817` fields — never the assembled mark | 3840 × 2160, paired light and dark | PNG | mori-wallpapers | **done in 1.4** — ten concepts, two halves each, generated from the master's own path data; upstream's third-party photographs still install beside them |
| 11 | Fastfetch logo | `artwork/fastfetch-logo.py`, committed into the ISO as `usr/share/mori/fastfetch/logo.txt` | 16 lines × 32 columns | text | mori-packaging `iso/config/includes.chroot` | **done** — drawn from `geometry.json` |
| 12 | Installer | `mori-bloom.svg` | 256 px | PNG | mori-installer | not started |
| 13 | Documentation | composed: mark + wordmark | header height 48 px | SVG | mori-os `docs/` | available now |
| 14 | Release artwork | composed: mark + wordmark on cream | 1600 × 480 | SVG + PNG | mori-os | available now |

Rows 1, 13 and 14 are *compositions*, not files. Until 1.4 this repository held a
`mori-bloom-lockup.svg` with the mark and the words "Mori OS" baked into one drawing;
it carried the wrong mark, and a lockup is the one asset that cannot be measured off a
reference sheet the developer approved, because the type is a decision still open
(section 5). A surface that wants a lockup composes `mori-bloom.svg` with the wordmark
set in the stack below, at the size that surface has.

### The boot splash sequence

`plymouth/mori-bloom/mori-bloom.script`, checked by `artwork/check-boot-sequence.py`.
Plymouth gives a script no clock, so the sequence counts refreshes and Plymouth drives
refresh 50 times a second:

| Refreshes | Seconds | What is on the panel |
|---|---|---|
| 0–14 | 0.00–0.30 | `#000000`, nothing drawn |
| 15–144 | 0.30–2.90 | the mark's opacity on a smoothstep, 0 → 1 |
| 145–199 | 2.90–4.00 | exactly the approved mark, unmoving |
| 200 onward | 4.00 s | the same frame, until Plymouth quits |

- The animation moves one number: the opacity of `logo.png`. Nothing is scaled, rotated,
  cropped, re-centred or redrawn between frames, so every frame of the sequence is the same
  artwork as the last one and the final frame is the master, at 1:1, upright, at full
  strength. The opening comes from the mark's measured fold — `tone.json`'s B petals sit at
  0.83–0.97 alpha and the A petals at 0.15–0.32, so rising off black brings the bright pair
  into sight first and the folded pair after them. That is a bloom in the artwork that is
  already there, not one the script adds.
- A passphrase prompt, a message, or the root being mounted ends the sequence at its final
  frame rather than interrupting it, and dims the mark to 0.45. A two-second boot and a
  ninety-second boot both finish on the logo; only how long it is held differs.
- Nothing else is ever drawn. No progress bar, no track behind one, no percentage, no
  second indicator of any kind: the theme does not register Plymouth's boot-progress
  function and the theme directory ships no progress art, so there is nothing to draw. A
  bar would claim a measurement the loader does not make, and a splash that showed one
  would be reporting on the boot instead of being part of it.

## 4. Naming

- Masters: `mori-bloom.svg`, `mori-bloom-{dark,light}.svg`, and the same three stems for
  `-symbolic-` and `-micro-`. Eleven files in `data/brand`, ten SVGs plus the geometry
  and tone records `geometry.json` and `tone.json`.
- Installed directory: `${CMAKE_INSTALL_DATADIR}/mori/brand`, i.e.
  `/usr/share/mori/brand`. `$MORI_BRAND_DIR` overrides it for a build tree, a test, or
  a developer trying a generated set — the resolver checks that override first, then
  `/usr/local`, then `/usr/share`, and returns the empty string if there is nothing,
  which tells a surface to draw no mark rather than a placeholder one.
- Plymouth theme directory and theme name: `mori-bloom`. Plymouth shows this name in
  `plymouth-set-default-theme --list`, so it is user-visible and says Mori.
- GRUB theme directory: `mori`. Reached by `GRUB_THEME` in
  `/etc/default/grub.d/mori-boot-theme.cfg`.
- Terminal banner: `artwork/fastfetch-logo.py` renders the bloom onto a terminal grid
  (twice as many columns as rows, because a cell is about twice as tall as it is wide)
  and the result is committed in mori-packaging's ISO includes as
  `/usr/share/mori/fastfetch/logo.txt`. The cells are assigned by the measured radius
  bands of `geometry.json`, and the RGB values they resolve to live in the ISO's
  `config.jsonc` rather than in the artwork, so a theme can recolour the banner without
  redrawing it. At fourteen rows or fewer a filled bloom reads as a cross, so the mark
  is line art.
- Package: `mori-plymouth-theme`. It `Provides: cutefish-plymouth-theme` so an installed
  system that still names the old package resolves to this one.
- Raster files inside a theme keep the names Plymouth's script API expects by convention
  (`logo.png`, `box.png`, `entry.png`, `bullet.png`, `lock.png`) — those are technical
  identifiers, not branding. There are no progress rasters, and `check-boot-sequence.py`
  fails the theme if one comes back.

## 5. What this does not decide

- **Wallpaper photography.** Upstream's wallpapers are Unsplash photographs by named
  photographers and `mori-wallpapers` records no licence for them. Mori's own wallpapers
  have to be made or licensed; the palette above is enough to compose them, and
  `UPSTREAM_ATTRIBUTION.md` has to carry the photographers if any of their work stays.
- **Typography.** The wordmark is set in Inter because `cutefish-desktop` already
  Recommends `fonts-inter`. A Mori type choice is a design decision the owner has not
  made; until it is, `Inter, Cantarell, Noto Sans, sans-serif` is the fallback stack used
  here. It is also why there is no lockup file.
- **The GRUB font.** No `.pf2` is shipped, so the menu uses whatever font the machine's
  GRUB loaded. Generating one is a `grub-mkfont` step that belongs with the ISO build,
  not with the theme.
- **Where the masters came from.** The reference sheet is the developer's, supplied for
  1.4. `mori-toolkit` records it as the input to `scripts/generate-identity.py`; the
  geometry and the tone pairing are measurements of it, and any change to the mark means
  a new reference, not an edit to a generated file.
