# Stream B: baseline of the interface ("what would I never come back for")

Folder `/home/user/asterism` (read only: change no file in the repo except those named below). Read
ops/briefs/RULES.md and docs/DESIGN.md first.

Serve `site/` (`python3 -m http.server` from that folder) and open every view in Chromium with Playwright
(already installed; `require('playwright')` or Python `playwright.sync_api`). Views: #/sky, #/map, #/insights,
#/startups, #/investors, #/flow, #/network, #/industries, #/metros, #/momentum, #/pulse, #/stories, one story,
#/coverage, #/about, one startup profile, one investor profile. Widths 1440, 1360, 1024 and 390, dark and light.

Write `ops/truth/ui-baseline.md` with:
1. Measured facts: total bytes and request count on first load of #/sky; time to first content; bytes of
   `site/` in total; frames per second of the night sky while its replay runs at 1440 wide.
2. A defect table: view, width, theme, what is wrong (overlap, clipped text, a table wider than its container,
   sideways scrolling, low contrast, something unreachable by keyboard). Measure, do not guess: use
   scrollWidth against clientWidth, bounding boxes, and computed contrast.
3. For each view, one honest sentence: what a Texas VC would get from it in 30 seconds, or "nothing".
4. The five things you would never come back for, most damaging first.

Save screenshots under `/tmp/claude-0/s/164913626115/scratchpad/baseline/` named `<view>-<width>-<theme>.jpg`.
Do not fix anything. Final message under 200 words with the headline numbers and the five things.
