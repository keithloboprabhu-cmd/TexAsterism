# Caprock design system

The interface is an instrument for reading the Texas startup economy. It should feel calm, exact and
expensive: one plane, hairlines, quiet type, and colour that belongs only to the data.

The direction was checked against the UI/UX Pro Max skill (`.claude/skills/ui-ux-pro-max`), which
recommends, for a product like this, an app shell with a sidebar, a filter bar, a compact stats strip,
dense tables and a detail panel, on neutral surfaces with crisp borders. The rules below follow that,
and its accessibility, layout and chart checklists.

## Principles

1. **Colour is data.** Chrome is monochrome. Warm light is startups and capital; cool blue is investors.
   Text never wears a series colour. The only warm pixels in the chrome are small state marks.
2. **One plane.** Sidebar, top bar, filters and page share one background and are divided by 1px lines.
   Boxes are for things that float: map controls, popovers, the command bar, the records drawer.
3. **Quiet numbers.** Totals sit in a strip at 20 to 26px in the ink colour, with a label under each.
   Every number is a button that opens its records.
4. **One voice for the tool, one for reading.** IBM Plex Sans for everything you operate. Source Serif 4
   only where you read: stories, the About page, company descriptions.
5. **The map is the showpiece.** Points are small lights; the horizon under the map shows each metro's
   startups as lights above the caprock, west to east. Nothing else on the page competes with it.
6. **Say what is not known.** Method notes stay next to the numbers they qualify, in plain small text.

## Tokens (`site/css/app.css`)

| Role | Night | Day |
|---|---|---|
| Background | `#07090f` | `#f6f7f9` |
| Surface, raised, pressed | `#0b0e16` `#111520` `#181d2b` | `#ffffff` `#f3f4f7` `#e9ecf1` |
| Hairline, strong line | `#1b2130` `#2b3346` | `#e1e4ea` `#c9ceda` |
| Ink, secondary, tertiary | `#e9ecf3` `#a5aebf` `#7a8598` | `#10141f` `#4a5263` `#667085` |
| Focus ring | `#a9bbff` | `#2f4fd0` |

Series colours, used in this fixed order and never cycled. Both sets pass the colour-blind, lightness,
chroma and 3:1 contrast checks of the palette validator on their own surface.

| Slot | Meaning where it has one | Night | Day |
|---|---|---|---|
| 1 ember | startups, equity | `#d38a38` | `#b5650f` |
| 2 blue | investors | `#7692f2` | `#3657cc` |
| 3 green | public awards, verified | `#45b38d` | `#1b7d58` |
| 4 violet | programs | `#a384e9` | `#6a4bc9` |
| 5 coral | exits, declines | `#e56f5a` | `#bb432c` |

`--star` (`#f0ad5c` at night) is the brighter warm used for lights on the map and the horizon.

Type scale: 11.5, 12.5, 13.5 (body), 15, 18, 24px, then the serif display sizes for stories. Weights
400, 500 and 600 only. Figures are tabular everywhere except running prose.

Spacing follows a 4px grid. Radii: 4px small marks, 6px controls, 10px floating panels. One shadow, used
only by things that float.

## Layout

- **Shell.** A 216px sidebar with every view, a 52px top bar with search and the command bar (Ctrl or
  Cmd K), and a filter row. Between 821 and 1180px the sidebar folds to icons. On phones it becomes a
  bottom bar of four views and a More sheet, with 48px targets.
- **Map.** The map, the totals strip, the layer control, the year control and metro horizon under it,
  and a list of the startups or Texas investors in view that follows the map.
- **Overview.** The same filters across every instrument at once.
- **Pages.** A title, a stats strip, an optional method note, then sections divided by a hairline. Charts
  are not boxed. Each chart has a caption and a table twin.

## Rules

- No emoji or mixed icon sets: icons are Lucide, 1.6px stroke, 16px in the sidebar.
- No coloured left-border callouts, gradient washes, glow effects or decorative blur.
- Identity is never colour alone: marks differ in shape (dot, diamond, ring) and carry a label.
- Body text and controls meet 4.5:1; focus is always visible; motion stops under reduced-motion.
- A new chart uses the series tokens in order. A sixth series folds into "Other".
