# Mori Bloom — the identity specification

The single place Mori's visual identity is written down: the symbol, the palette,
the clearspace, and every surface that carries the brand with the exact file it
needs. Before this document, the brand existed only as words — "a minimal,
symmetrical four-petal flower … muted sage and teal, soft lavender and warm
cream" in `mori-os/PROJECT_VISION.md` — and no repository held an image of it.

Nothing here invents a new direction. It fixes numbers to the direction the
project already chose, so that artwork can be made by someone who is not the
person who wrote the description.

## 1. The symbol

The Mori Bloom is four rounded leaf-shaped petals meeting at one centre, with a
small round core. It has four-fold rotational symmetry and mirror symmetry on
both axes and both diagonals. It is drawn, not traced from anything.

Geometry, from `artwork/generate-svg.py`, in a 512-unit square:

| Quantity | Value |
|---|---|
| Canvas | 512 × 512, centre at (256, 256) |
| Petal | ellipse, `rx` 62, `ry` 128 |
| Petal centre distance from the flower centre | 88 |
| Petal reach from the flower centre | 216 (`88 + 128`) |
| Clearspace inside the canvas | 40 units, `256 − 216` |
| Core | circle, `r` 26, cream |
| Petals at | 0°, 90°, 180°, 270° |

A petal is 124 units wide against 256 long, so the flower reads as a bloom and
not as a cross. The petals overlap through the centre by 40 units on each side,
which is what makes it one shape rather than four.

### Variants

| Name | File | Fill | Use |
|---|---|---|---|
| Full colour | `artwork/svg/mori-bloom.svg` | radial gradient, `#2F5B58` → `#4F8B86` → `#9FB79A`, cream core | boot splash only |
| Monochrome, light ground | `artwork/svg/mori-bloom-symbolic-light.svg` | `#16211F`, no core | menu bar, light wallpapers, documents |
| Monochrome, dark ground | `artwork/svg/mori-bloom-symbolic-dark.svg` | `#FFFFFF`, no core | display manager, lock, dark wallpapers, splash dialogs |
| Lockup | `artwork/svg/mori-bloom-lockup.svg` | full colour on cream, "Mori OS" at its side | organisation profile, README front pages, website header |

The core dot is dropped from the monochrome marks: at 16 px it fills the whole
centre and the flower turns into a blob.

### Clearspace and minimum size

Keep clearspace of **one petal width (0.25 × the symbol height)** on every side.
The SVG canvas already carries 40/512 ≈ 8 % of its own; anything tighter has to
be spaced by hand.

| Context | Minimum |
|---|---|
| Screen, monochrome | 16 px |
| Screen, full colour | 48 px |
| Print | 6 mm |
| Favicon | 16 px, monochrome variant only |

Below 16 px the four petals stop separating and the mark reads as a cross.

## 2. The palette

`#FFF3E2` is not new: it is already the warm ground in the foundation diagrams at
`mori-os/docs/images/architecture/`. The rest are the muted tones those documents
describe, fixed here. **These are the only colours Mori artwork may hardcode.**
Inside the running desktop, colour comes from the theme's `ColorId` roles, per
`mori-os/docs/design-rules.md`, and a view must not pick an RGB value.

| Role | Name | Hex | sRGB floats | Where |
|---|---|---|---|---|
| Primary | Mori Sage | `#9FB79A` | 0.624 0.718 0.604 | petal tips, progress fill, selection text |
| Primary, deep | Mori Sage Deep | `#6F8A6C` | 0.435 0.541 0.424 | GRUB watermark, muted edges |
| Accent | Mori Teal | `#4F8B86` | 0.310 0.545 0.525 | mid petals |
| Accent, deep | Mori Teal Deep | `#2F5B58` | 0.184 0.357 0.345 | petal cores, GRUB selection |
| Background | Mori Cream | `#FFF3E2` | 1.000 0.953 0.886 | light ground, lockup, bullets |
| Background, soft | Mori Lavender | `#CFC7E6` | 0.812 0.780 0.902 | secondary light ground, wallpapers |
| Ink | Mori Ink | `#16211F` | 0.086 0.129 0.122 | monochrome mark on cream, GRUB message background |
| Ink, raised | Mori Ink Raised | `#22302D` | 0.133 0.188 0.176 | dialog plates |
| Field, top | — | `#1C2826` | 0.110 0.157 0.149 | splash and GRUB gradient start |
| Field, bottom | — | `#101817` | 0.063 0.094 0.090 | splash and GRUB gradient end |

Rules:

- Never pure black, never pure white as a ground. The darkest field is `#101817`;
  the lightest is `#FFF3E2`.
- Full colour belongs to the boot splash alone. A second full-colour bloom on the
  desktop is two things competing to be the logo.
- The accent is not a brand colour and must not be baked into artwork: it is
  `Highlight`, whatever the user chose in Settings.

## 3. Surfaces

Every place the identity appears, what it needs, and where that file goes.

| # | Surface | Asset | Size | Format | Repository | Status |
|---|---|---|---|---|---|---|
| 1 | Organisation avatar | `artwork/svg/mori-bloom-lockup.svg` | 1200 × 300 crop, or 400 × 400 symbol | PNG | GitHub setting, not a file | spec here; upload pending owner |
| 2 | Boot splash | `plymouth/mori-bloom/logo.png` | 576 × 576 (2× of a 288 logical mark) | PNG | mori-boot-theme | **done** |
| 3 | Boot splash dialog | `plymouth/mori-bloom/{box,entry,bullet,lock}.png` | 720×168, 640×64, 32×32, 56×56 | PNG | mori-boot-theme | **done** |
| 4 | Boot menu | `grub/themes/mori/{background,frame,selection,booticon}.png` | 1920×1080, 1200×480, 1120×76, 48×48 | PNG | mori-boot-theme | **done** |
| 5 | Login / display manager | `mori-bloom-symbolic-dark.svg` | 96–160 px | SVG | mori-display-manager | not started, needs a source change |
| 6 | Lock screen | `mori-bloom-symbolic-dark.svg` | 128 px | SVG | mori-compositor | not started |
| 7 | Menu bar | `mori-bloom-symbolic-{light,dark}.svg` | 16 px, no text beside it | SVG | mori-compositor | not started |
| 8 | Application icons | per-app mark on the rounded-square bloom plate | 16–1024 px, 48 grid | SVG + PNG | mori-icon-theme | not started |
| 9 | System icon / About | `mori-bloom.svg` | 256 px | PNG | mori-settings | blocked on the merge of its branding PR |
| 10 | Wallpapers | bloom on `#FFF3E2` / `#CFC7E6` / `#101817` fields | 3840 × 2400 | PNG | mori-wallpapers | not started; upstream's are third-party photographs |
| 11 | Fastfetch logo | `artwork/fastfetch-logo.py`, committed into the ISO as `usr/share/mori/fastfetch/logo.txt` | 16 lines × 32 columns | text | mori-packaging `iso/config/includes.chroot` | **done** |
| 12 | Installer | `mori-bloom.svg` | 256 px | PNG | mori-installer | not started |
| 13 | Documentation | `mori-bloom-lockup.svg` | header height 48 px | SVG | mori-os `docs/` | **available now** |
| 14 | Release artwork | lockup on cream | 1600 × 480 | SVG + PNG | mori-os | **available now** |

## 4. Naming

- Symbol files: `mori-bloom.svg`, `mori-bloom-symbolic-light.svg`,
  `mori-bloom-symbolic-dark.svg`, `mori-bloom-lockup.svg`.
- Plymouth theme directory and theme name: `mori-bloom`. Plymouth shows this name
  in `plymouth-set-default-theme --list`, so it is user-visible and says Mori.
- GRUB theme directory: `mori`. Reached by `GRUB_THEME` in
  `/etc/default/grub.d/mori-boot-theme.cfg`.
- Terminal banner: `artwork/fastfetch-logo.py` renders the bloom onto a terminal
  grid (twice as many columns as rows, because a cell is about twice as tall as
  it is wide) and the result is committed in mori-packaging's ISO includes as
  `/usr/share/mori/fastfetch/logo.txt`. Its colour indices are assigned by
  radius, the same bands as the gradient in the vector masters, and the RGB
  values they resolve to live in the ISO's `config.jsonc` rather than in the
  artwork, so a theme can recolour the banner without redrawing it. At fourteen
  rows or fewer a filled bloom reads as a cross, so the mark is line art.
- Package: `mori-plymouth-theme`. It `Provides: cutefish-plymouth-theme` so an
  installed system that still names the old package resolves to this one.
- Raster files inside a theme keep the names Plymouth's script API expects by
  convention (`logo.png`, `box.png`, `entry.png`, `bullet.png`, `lock.png`,
  `progress_box.png`, `progress_bar.png`) — those are technical identifiers, not
  branding.

## 5. What this does not decide

- **Wallpaper photography.** Upstream's wallpapers are Unsplash photographs by
  named photographers and `mori-wallpapers` records no licence for them. Mori's
  own wallpapers have to be made or licensed; the palette above is enough to
  compose them, and `UPSTREAM_ATTRIBUTION.md` has to carry the photographers if
  any of their work stays.
- **Typography.** The wordmark is set in Inter because `cutefish-desktop` already
  Recommends `fonts-inter`. A Mori type choice is a design decision the owner has
  not made; until it is, `Inter, Cantarell, Noto Sans, sans-serif` is the fallback
  stack used here.
- **The GRUB font.** No `.pf2` is shipped, so the menu uses whatever font the
  machine's GRUB loaded. Generating one is a `grub-mkfont` step that belongs with
  the ISO build, not with the theme.
