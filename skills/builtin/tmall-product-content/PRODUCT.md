# Product

<!-- impeccable:product-schema 1 -->

Scope: the conversion page only, `转化与改写方案.html`, written by `scripts/tmall_page.py advice`. Not the rest of this repository, and not the skill's other pages. The owner confirmed this record on 2026-11-05 (issue 27); issue 28 changed the colours, the names and the repeats.

## Platform

web

## Users

The owner, on a desktop PC, approving the Chinese wording for one product's five main images and its detail screens before any image is drawn. Sometimes he checks it on a phone.

## Product Purpose

He reads each of our lines beside what the leading competitors wrote in the same place (the same main-image position, or the detail screen doing the same job), and says yes or what to change. Success is that he can do this row by row without hunting for the words among notes.

## Operating Context

- One HTML file opened from the local drive; links on it open capture files and knowledge-base files on the same drive.
- He names a part in a ruling by its plain name (主图1, 详情第2屏, a card by its own words); the codes stay in the file and in the page's attributes, never in what he reads (issue 28). The page is rebuilt after a ruling with each changed part carrying one small plain mark, and no list of what changed.
- The page is regenerated from the checked advice file each time; nothing on it is reworded.

## Capabilities and Constraints

- What must be first: the words to approve, ours beside the competitors', at a size he can read; one row per image or screen, using the full width of the screen.
- What folds away: English source quotes, file paths, rule notes, production notes, diagnosis and the other sections; closed by default, opened by a click.
- Every piece of information the advice file carries stays on the page; it moves and folds, nothing is dropped. Each fact is said in one place: no heading, label, headline or section repeats what a row already shows (issue 28).
- Chinese first. It must work for every brand and every product: no brand's colours, names or facts are built into the page. The colours come from the brand's own profile, by the roles and shares it gives; a profile without colours gets a quiet neutral set (issue 28).
- No internal code or long number is shown: parts, cards, fixes, listings and files are named in plain Chinese; a brand with two listings is told apart as 第1款, 第2款. Competitors' own words are shown as written.
- A picture link opens in a window on the page, closed by its button, Esc or a click outside.
- No hosted font or other outside file the page cannot render without.

## Evidence on Hand

The advice file (`conversion-advice.json`) in each product folder, and the stand-in advice file the tests use (`tests/tmall_fixture_advice.py`). No real brand data lives in this repository.

## Product Principles

- The words being approved lead; everything that explains them waits one click away.
- Ours and theirs are read in the same row, at the same position or job, never on separate parts of the page.
- One row per image or screen, full width, in Tmall order.
- Nothing dropped, nothing reworded: the page shows the advice file as written.

## Accessibility & Inclusion

Text colour pairs meet 4.5 to 1. Nothing scrolls sideways at phone width. Every fold opens with a click or the keyboard.
