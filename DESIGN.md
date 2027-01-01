# TexAsterism design system

Minimal. The interface follows the minimal-design-system skill (`.claude/skills/minimal-design-system`):
shadcn-style neutral tokens, one typeface, generous whitespace, borders before shadows, and colour only
where it carries meaning. The skill is written for Tailwind and Google Fonts from a CDN. This site ships with
no outside requests, so the same tokens and rules live in `site/css/almanac.css` and `site/css/app.css` as plain CSS, and Inter is bundled.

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
6. **One main thing per page.** Explore, the front page, is one row of filters over one stage.
   There are no stat cards; a number is underlined and opens its records.
7. **Every number opens its records**, and every chart has a table twin.
8. **Say what is not known**, behind a small Notes or Evidence control. Nothing explains itself in running text.

## Tokens

| Role | Dark | Light |
|---|---|---|
| Background, card | `#06080f` `#0b0f18` | `#f8f9fb` `#ffffff` |
| Hover, selected | `#121826` `#1c2436` | `#eef0f4` `#dfe3ea` |
| Text, secondary, tertiary | `#eef0f6` `#aab1c1` `#868ea1` | `#0f131d` `#434b5c` `#5f6778` |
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

- **Shell.** Three destinations: Explore, Investors, Issues. Along the top on a desktop, along the bottom on a
  phone. Older pages sit in a second row under the destination that owns them.
- **Explore.** The front page. A row of filter buttons (metro, industry, equity raised, date, investor, more). A set
  filter shows its value, the count left after it, and a cross. The totals appear only once something is set. Sky,
  map, table and sizes are one result set on one stage, and the selection is kept between them.
- **Findings.** Under Issues. A headline, one sentence with live counts, the sky, and folded evidence.
- **Sky.** Across is metro, west to east; up is equity raised on a log scale; brightness is how recently a startup
  has a dated fact; a ring is an exit. The haze is the density of the tracked startups. In the light theme it
  prints as stepped contours and the stars as ink discs.
- **Map.** A plain map: Texas as one flat shape, startups as points, investors as blue diamonds. County lines
  and roads appear only when zoomed in.
- **Pages.** Title, a line of underlined figures, then tables and charts. No description under the title.

## Rules

- Icons are Lucide at 1.75px stroke. No emoji.
- No decorative gradients, blur or textures. The soft light around a star and the haze encode brightness and density.
- Identity is never colour alone: points, diamonds and rings differ in shape, and status badges carry text.
- Text meets 4.5:1, focus is always visible, motion stops under reduced-motion.
