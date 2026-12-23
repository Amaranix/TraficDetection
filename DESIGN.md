---
name: Vigie
description: Analyse de trafic vidéo lue comme le tableau des départs d'une grande gare.
colors:
  hall: "#ECEDEF"
  hall-raised: "#F7F7F8"
  hall-line: "#D3D5D9"
  ink: "#16181B"
  ink-soft: "#4B5057"
  hall-dark: "#15171A"
  hall-raised-dark: "#1D2024"
  hall-line-dark: "#2E3237"
  ink-dark: "#E9EAEC"
  ink-soft-dark: "#A7AAAF"
  frame: "#2A2D31"
  frame-light: "#5B5E63"
  board: "#0B0B0D"
  flap: "#18191C"
  flap-seam: "#050506"
  board-line: "#24262A"
  letter: "#F2F2F2"
  letter-soft: "#A2A5AA"
  steel-series: "#8B9096"
  amber: "#FFB000"
  amber-hover: "#FFC233"
  amber-ink: "#8A5A00"
  red: "#F04444"
  red-ink: "#B3261E"
  green: "#3DBE6E"
  green-ink: "#1E7A43"
typography:
  display:
    fontFamily: "Oswald, Arial Narrow, sans-serif"
    fontSize: "68px"
    fontWeight: 500
    lineHeight: 1
  headline:
    fontFamily: "Oswald, Arial Narrow, sans-serif"
    fontSize: "34px"
    fontWeight: 600
    lineHeight: 1.1
    letterSpacing: "0.04em"
  title:
    fontFamily: "Oswald, Arial Narrow, sans-serif"
    fontSize: "20px"
    fontWeight: 600
    lineHeight: 1.2
    letterSpacing: "0.08em"
  board-row:
    fontFamily: "Oswald, Arial Narrow, sans-serif"
    fontSize: "19px"
    fontWeight: 500
    lineHeight: 1.1
    letterSpacing: "0.08em"
  body:
    fontFamily: "Barlow, system-ui, sans-serif"
    fontSize: "16px"
    fontWeight: 400
    lineHeight: 1.5
    fontFeature: "tnum"
  status-text:
    fontFamily: "Oswald, Arial Narrow, sans-serif"
    fontSize: "17px"
    fontWeight: 500
    lineHeight: 1.2
    letterSpacing: "0.08em"
  label:
    fontFamily: "Oswald, Arial Narrow, sans-serif"
    fontSize: "13px"
    fontWeight: 500
    lineHeight: 1
    letterSpacing: "0.16em"
  control:
    fontFamily: "Oswald, Arial Narrow, sans-serif"
    fontSize: "15px"
    fontWeight: 500
    lineHeight: 1
    letterSpacing: "0.12em"
rounded:
  cell: "2px"
  flap: "3px"
  control: "4px"
  board: "6px"
  pill: "11px"
spacing:
  flap-gap: "3px"
  row-gap: "4px"
  sm: "12px"
  md: "16px"
  lg: "24px"
  xl: "32px"
components:
  button:
    backgroundColor: "{colors.hall-raised}"
    textColor: "{colors.ink}"
    typography: "{typography.control}"
    rounded: "{rounded.control}"
    padding: "13px 18px"
  button-hover:
    backgroundColor: "{colors.hall}"
  button-primary:
    backgroundColor: "{colors.amber}"
    textColor: "{colors.board}"
    typography: "{typography.control}"
    rounded: "{rounded.control}"
    padding: "13px 18px"
  button-primary-hover:
    backgroundColor: "{colors.amber-hover}"
  button-danger:
    backgroundColor: "{colors.hall-raised}"
    textColor: "{colors.red-ink}"
    rounded: "{rounded.control}"
    padding: "13px 18px"
  button-board:
    backgroundColor: "{colors.flap}"
    textColor: "{colors.letter}"
    rounded: "{rounded.control}"
    padding: "13px 18px"
  input:
    backgroundColor: "{colors.hall-raised}"
    textColor: "{colors.ink}"
    rounded: "{rounded.control}"
    height: "40px"
    padding: "0 12px"
  topbar:
    backgroundColor: "{colors.frame}"
    textColor: "{colors.letter}"
    height: "64px"
    padding: "0 32px"
  board:
    backgroundColor: "{colors.board}"
    textColor: "{colors.letter}"
    rounded: "{rounded.board}"
    padding: "16px 18px"
  board-row-cell:
    backgroundColor: "{colors.flap}"
    textColor: "{colors.letter}"
    typography: "{typography.board-row}"
    rounded: "{rounded.flap}"
    padding: "12px 14px"
  flap-cell:
    backgroundColor: "{colors.flap}"
    textColor: "{colors.letter}"
    rounded: "{rounded.flap}"
  badge:
    backgroundColor: "{colors.amber}"
    textColor: "{colors.board}"
    rounded: "{rounded.pill}"
    height: "22px"
    padding: "0 6px"
---

# Design System: Vigie

## Overview

**Creative North Star: "The Departures Hall"**

Vigie reads like the departures board of a large railway station. The page is the hall: pale steel in light mode, near-black in dark mode, with steel frames. Hung in that hall are matte black boards carrying white letters in fixed cells. Every analysis is a numbered departure. Every counter is a row of split-flap cells that turn over, character by character, when the value changes. The interface must stay legible from the back of a room during a projected defence, so the board type is condensed, upper-case and large, and the numbers are tabular.

The boards are objects, not themes: they keep the same black, white and amber in light and dark mode. Only the hall around them changes. Colour is signal, never decoration. Amber means waiting, running or attention, and it is also the primary action. Red means error or a blocked road. Signal green means free-flowing traffic. Everything else is black, white and steel. The system rejects the SaaS dashboard of white cards and neon numbers.

**Key Characteristics:**
- Matte black boards in a 6px steel frame, hung on a pale or dark hall.
- Oswald condensed capitals for everything on a board, Barlow for running text.
- Split-flap cells for numbers and statuses, flipping only the characters that changed.
- Amber as the one warm voice: state and the primary action, nothing else.
- Tabular figures everywhere.

## Colors

A steel-and-black departures hall with three signal colours, each tied to a meaning.

### Primary
- **Departure Amber** (`amber`): queued, running and attention states, the active nav link, the selected tab underline, the progress cells, the alert badge, the focus ring, text selection, and the primary button. It is never used as decoration. Hover on the primary button lifts it to **Pale Amber** (`amber-hover`). On the light hall, amber text uses **Deep Amber Ink** (`amber-ink`) for contrast. In dark mode that ink returns to Departure Amber.

### Secondary
- **Signal Red** (`red`): errors on boards, and the "bouché" traffic level. **Brick Ink** (`red-ink`) carries error notices and the danger button on the light hall.
- **Signal Green** (`green`): the "fluide" traffic level. **Deep Signal Green** (`green-ink`) is its hall-side ink.

### Neutral
- **Pale Steel Hall** (`hall`): the light page background. **Raised Hall** (`hall-raised`) is used for fields, buttons, notices and the dropzone. **Hall Rule** (`hall-line`) draws field borders, tab baselines and list dividers.
- **Hall Ink** (`ink`) and **Soft Ink** (`ink-soft`): text on the hall.
- **Night Hall** (`hall-dark`, `hall-raised-dark`, `hall-line-dark`, `ink-dark`, `ink-soft-dark`): the same roles in dark mode, swapped in under `prefers-color-scheme: dark` or `data-theme="dark"`.
- **Steel Frame** (`frame`): the top bar, board and screen frames, the active segment. **Light Steel** (`frame-light`): the top bar's bottom rule, the dropzone dash, the scrollbar thumb.
- **Board Black** (`board`): board and video-screen faces. **Flap Black** (`flap`): flap cells and board-table rows. **Seam** (`flap-seam`): the split line across each flap and the row's bottom edge. **Board Rule** (`board-line`): dividers and chart gridlines on a board.
- **Letter White** (`letter`): all text on boards, and the IN / first chart series. **Soft Letter** (`letter-soft`): board titles, column headers, axis ticks, empty states.
- **Steel Series** (`steel-series`): the OUT / second chart series. The third and fourth queue-zone series step on through #C9CCD1 and `frame-light`.

### Named Rules
**The Signal-Only Rule.** Amber, red and green each carry a fixed meaning (amber: waiting, running, attention, primary action; red: error, bouché; green: fluide). A colour never appears without its meaning.

**The Boards-Are-Objects Rule.** Board, flap, letter and frame colours are identical in light and dark mode. Only the hall tokens change with the theme.

**The Monochrome Data Rule.** Chart series and drawings on the image are white and steel first: IN is Letter White, OUT is Steel Series. Signal colours enter a chart only to encode traffic level.

## Typography

**Display Font:** Oswald (with Arial Narrow, sans-serif)
**Body Font:** Barlow (with system-ui, sans-serif)

**Character:** Oswald is the board's painted lettering, condensed, upper-case and widely tracked, so it reads from across a room. Barlow is a calm, slightly technical grotesque for sentences, help text and field labels. Figures are tabular across the whole app.

### Hierarchy
- **Display** (500, 68px flap cells, line-height 1): the giant IN/OUT counters on the live board. Drops to 46px under 720px. A medium flap size (40px) exists for secondary counters. In departures-board rows, small flaps are enlarged to 24px so they read when projected.
- **Headline** (600, 34px, 1.1, 0.04em, upper-case): page titles. Drops to 28px under 720px. A Barlow 500 16px subtitle can sit beneath it.
- **Title** (600, 20px, 1.2, 0.08em, upper-case): section titles on the hall. Editor panel headings use 16px with 0.1em.
- **Board Row** (500, 19px, 1.1, 0.08em, upper-case): board-table cells. Cells holding free text (file names) switch to Barlow 500 17px in sentence case. Under 720px, departure statuses drop their flaps and become plain status text (Oswald 500, 17px, 1.2, 0.08em, upper-case, keeping their state colour).
- **Body** (Barlow 400, 16px, 1.5): running text, limited to 68ch.
- **Label** (500, 13–14px, 0.16em, upper-case): board titles, column headers, counter captions, the screen bar.
- **Control** (500, 15px, 0.12em, upper-case): buttons, nav links, tabs. Segmented buttons use 14px at 0.1em.

### Named Rules
**The Board-Speaks-Oswald Rule.** Anything painted on a board or acting as a control is set in Oswald capitals with positive tracking. Sentences, help text and field labels are set in Barlow, in sentence case.

## Layout

The page is a single column with a 1440px maximum width, 32px padding, and 32px between blocks. On the live screen, the annotated video (3fr) sits beside the counter board (2fr, at least 320px). The editor pairs the canvas with a 380px side panel. Two-up result boards use a two-column grid with 24px gaps. Under 1100px everything stacks to one column. Under 720px the page padding drops to 20px vertical and 16px horizontal, board frames thin to 4px, flaps and titles shrink, and lower-priority table columns are hidden. In the departures table, the number column and the IN/OUT flap columns go, and the status flaps are swapped for plain status text. No split-flap cell in a board row shrinks below 24px: it is either full size or replaced by text.

The spacing rhythm is tight inside a board and generous around it. Flaps are 3px apart and table rows 4px apart. Inside a board, gaps run 12–18px. Between boards and blocks they run 24–32px. A totals strip divides its figures with Board Rule verticals instead of separate boxes.

## Elevation & Depth

Depth is physical. A board or video screen is a hung object: a 6px steel frame plus one soft composite shadow (`0 1px 2px rgba(8,10,12,0.18), 0 8px 24px -12px rgba(8,10,12,0.35)`). Everything else is flat on the hall. Inside a board, depth comes from tone (Board Black face, Flap Black cells) and from the seam line across each flap, never from shadows. The top bar is flat steel with a 3px Light Steel rule beneath it.

### Shadow Vocabulary
- **Hung board** (`box-shadow: 0 1px 2px rgba(8,10,12,0.18), 0 8px 24px -12px rgba(8,10,12,0.35)`): boards, the video screen and the editor canvas only.

### Named Rules
**The Hung-Object Rule.** Only framed boards and screens cast a shadow. Controls, notices, fields and list items are flat.

## Shapes

The corners are near-square, like machined parts: 2px on progress cells, 3px on flaps and board rows, 4px on controls, 6px on board frames. The only rounded shape is the 22px alert badge. Each flap is split horizontally by a 2px seam at its midline. Board-table rows read as continuous strips, with only their first and last cells rounded. Borders are solid and structural (1px on controls, 6px on frames). The dashed edge belongs to the dropzone and to the editor's analysed zone only.

## Components

### Buttons
Square-shouldered, stencil-lettered, with a firm press.
- **Shape:** gently squared corners (4px), 1px Steel Frame border.
- **Default:** Raised Hall fill, Hall Ink text, Oswald control type, 13px × 18px padding, optional 18px icon with a 10px gap.
- **Primary:** Departure Amber fill and border, Board Black text. Use one per view (for example "Nouvelle analyse").
- **Danger:** Brick Ink border and text on the Raised Hall fill.
- **Board:** Flap Black fill with Letter White text, for buttons that sit on a board.
- **Hover / Active / Disabled:** the fill shifts in 160ms on the `cubic-bezier(0.16, 1, 0.3, 1)` ease, and the button presses down 1px when active. Disabled buttons drop to 45% opacity. Focus is a 2px amber outline at a 2px offset.

### Segmented control and tabs
- **Segmented:** joined buttons inside one Steel Frame border. The pressed segment turns Steel Frame with amber text.
- **Tabs:** Oswald control type in Soft Ink. The selected tab turns Hall Ink with a 3px amber underline. An amber count badge can ride on a tab.

### Inputs / Fields
- **Style:** 40px tall, Raised Hall fill, 1px Hall Rule border, 4px corners. The label above is Barlow 600 14px, the help text below is Barlow 13px in Soft Ink.
- **Hover / Focus:** on hover the border darkens to Soft Ink. On focus the border is replaced by a 2px amber outline. Checkboxes and range sliders take amber as their accent.

### Notices
Flat Raised Hall strips with a 1px border and a 20px leading icon. **Error** notices use Brick Ink for border and text. **Warn** notices use an Amber Ink border and icon.

### Navigation
A sticky 64px Steel Frame top bar. The brand is "VIGIE" set in small flaps. Nav links use Oswald control type in Soft Letter. On hover they turn Letter White over a faint 6% white wash. The active link is amber. Under 720px the nav scrolls horizontally at 12px.

### Board and Board Table
The board is the house container: Board Black face, 6px Steel Frame, 6px corners, the hung shadow, and a Soft Letter label-type title row. Board tables separate their rows by 4px. Each row is a Flap Black strip with a Board Rule top edge and a Seam bottom edge. Clickable rows lighten to #222327 on hover. When a row holds flaps, those cells take Board Black so they stay distinct from the row. They are 24px, and the row tightens its vertical padding to 8px. Under 720px, the status column shows the status as plain Oswald text instead of flaps.

### Split-Flap Cell (signature)
Every number or status that changes is rendered as a row of fixed cells, one character per cell, right-aligned and padded with blank cells on the left. Each cell is a Flap Black tile with 3px corners and a seam across its middle. The seam is 2px at the medium and large sizes and 1px at the small size. When the value changes, only the changed cells flip: a 260ms `rotateX` from −90° with a slight 12° overshoot, staggered 45ms per cell. Under `prefers-reduced-motion`, each changed cell fades in over 200ms instead. There are three sizes (22px, 40px, 68px). The small size is raised to 24px inside board-table rows. Each row exposes its value as a single accessible label. When a row is too narrow for flaps (under 720px), it shows the value as plain Oswald text rather than shrinking the cells.

### Progress Cells
A row of 24 small Flap Black cells (12px tall, 2px corners) that light amber one by one as an analysis advances.

### Image Editor Overlay
Drawings sit on the video frame inside a framed board. Counting lines are Letter White over a black casing, and their direction is shown by a white IN arrow. The selected line turns amber. Queue zones are filled with amber 45° hatching and outlined in amber. The analysed zone is a white dashed outline, with everything outside it dimmed by 50% black. Labels are set in Oswald with a black stroke halo.

## Do's and Don'ts

### Do:
- **Do** put every number and status that changes on a board, in split-flap cells, with tabular figures.
- **Do** frame boards and video screens in 6px Steel Frame with the hung-board shadow, and keep their colours identical in both themes.
- **Do** reserve Departure Amber (#FFB000) for queued / running / attention states and the single primary action.
- **Do** draw chart series in Letter White (IN) then Steel Series (OUT), and use green / amber / red only to encode fluide / dense / bouché.
- **Do** set board text and controls in Oswald capitals with 0.08–0.16em tracking, and sentences in Barlow.
- **Do** honour `prefers-reduced-motion` by replacing the flap flip with a fade.
- **Do** keep flaps in board rows at 24px, and swap them for plain Oswald status text under 720px instead of shrinking them.

### Don't:
- **Don't** build the SaaS dashboard of white cards and neon numbers. Data lives on black boards hung in the hall.
- **Don't** use amber, red or green as decoration or as a generic accent.
- **Don't** add shadows to controls, notices or list items. Only hung boards cast one.
- **Don't** round corners beyond 6px, except for the count badge.
