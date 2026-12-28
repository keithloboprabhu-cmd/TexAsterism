# Asterism design system

Minimal. The interface follows the minimal-design-system skill (`.claude/skills/minimal-design-system`):
shadcn-style neutral tokens, one typeface, generous whitespace, borders before shadows, and colour only
where it carries meaning. The skill is written for Tailwind and Google Fonts from a CDN. This site ships with
no outside requests, so the same tokens and rules live in `site/css/app.css` as plain CSS, and Inter is bundled.

## Principles

1. **Neutral first.** Background, text, borders and controls are zinc.
2. **Two brand colours, each with one meaning.** Star gold is a startup: every point on the sky and the
   map, and bars that count startups or their money. Constellation blue is an investor, and the colour of
   action: constellation lines, investor marks and bars, primary buttons, the active page, focus. A chart with
   several series uses the validated set below, in order.
3. **The constellation is the brand.** The mark is Texas drawn as a constellation with one gold star inside.
   The same idea recurs wherever it carries information: the night sky, a small sky on every startup and
   investor profile, the co-investors figure, and timelines drawn as a path between points. Empty and
   loading states carry a small constellation glyph. It is never used as wallpaper.
4. **Type carries hierarchy.** Inter only. Size, weight and tight tracking separate levels; nothing is
   set in capitals, italics or a second face.
5. **Whitespace before lines, lines before boxes, boxes before shadows.** Shadows are for things that float.
6. **One layout per kind of page.** A canvas page (Night sky, Map) is a canvas with a dock on the right:
   year control, tabs, list. A data page is a title, a row of stat cards, then cards.
7. **Every number opens its records**, and every chart has a table twin.
8. **Say what is not known**, in a quiet note that shows its first sentence and opens for the rest.

## Tokens

| Role | Dark | Light |
|---|---|---|
| Background, card | `#09090b` | `#ffffff` |
| Hover, selected | `#18181b` `#27272a` | `#f4f4f5` `#e4e4e7` |
| Border, strong border | `#27272a` `#3f3f46` | `#e4e4e7` `#d4d4d8` |
| Text, secondary, tertiary | `#fafafa` `#a1a1aa` `#8b8b95` | `#09090b` `#52525b` `#71717a` |
| Focus ring | `#d4d4d8` | `#18181b` |
| Star gold (points) | `#f0ad5c` | `#b5650f` |
| Constellation blue (brand) | `#7692f2` | `#3657cc` |
| Status: verified, likely | `#34d399` `#60a5fa` | `#059669` `#2563eb` |

Chart series, fixed order, never cycled. Both sets pass the colour-blind, lightness, chroma and 3:1 contrast
checks of the palette validator on their surface: `#d38a38 #7692f2 #45b38d #a384e9 #e56f5a` (dark) and
`#b5650f #3657cc #1b7d58 #6a4bc9 #bb432c` (light). The first is the fill for startup bars; the second is investors.

Type: 12, 13, 14 (body), 15, 16, 17 for text; 22 to 34px semibold with tight tracking for titles and
figures. Radii: 4, 6, 8px. Controls are 36px tall on desktop and at least 44px on phones. Page padding 40px,
cards 24px, gaps 16 to 32px.

## Layout

- **Shell.** A sidebar with five labelled groups (Explore, Directory, Analysis, Updates, About the data) and a
  top bar holding search, the command bar and the filters. A filter shows only its name until it is set.
  The sidebar folds to icons under 1240px; phones get a bottom bar of four views and a More sheet.
- **Night sky.** Each startup is a point above the horizon: across is metro, west to east; up is equity
  raised on a log scale; opacity is how recently it has a dated fact; a ring is an exit. An investor's
  tracked startups can be joined as a constellation, up to three at once, and the choice is kept in the URL.
- **Map.** A plain map: Texas as one flat shape, startups as points, investors as blue diamonds. County lines
  and roads appear only when zoomed in.
- **Pages.** Title and one-sentence description, stat cards, then cards for tables and charts.

## Rules

- Icons are Lucide at 1.75px stroke. No emoji.
- No gradients, glows, decorative blur or textures. Blur is used only behind the top bar and floating panels.
- Identity is never colour alone: points, diamonds and rings differ in shape, and status badges carry text.
- Text meets 4.5:1, focus is always visible, motion stops under reduced-motion.
