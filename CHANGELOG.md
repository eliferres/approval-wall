# Changelog

All notable changes to this project are documented in this file. The format is based on [Keep a Changelog](https://keepachangelog.com/en/1.1.0/), and this project adheres to [Semantic Versioning](https://semver.org/spec/v2.0.0.html).

## [Unreleased]

### Added

- A body or a field with more than eight combining marks on one character is refused. The marks draw over the lines above and below, the reply lines included.
- A body is refused when it holds an HTML character reference that would break the frame once an HTML transport decodes it, such as `&#10;`. No row cuts a numeric reference in two, since the first part would decode to another character.
- A body or a field is refused when it holds what an HTML reader takes for a tag or a comment: `<` before a letter, `/`, `!` or `?`. An address such as `<sam@example.com>` or `<https://example.com/a>` passes.
- A run of flat strokes in a one-line field is refused, since it reads as the card's rule: four or more low lines, minus signs, letters such as U+3161 and the like, or eight or more hyphens. `______` in a subject is one. A body may still hold them, behind its gutter.
- Type hints ship with the package (`py.typed`).

### Changed

- A title, a sender, a recipient or a subject wider than the card is wrapped to its width, and every row after the first gets the gutter. Before, the line was sent whole and the phone wrapped it, so a long subject could show a second card above the real one. `Card.head()` returns the rows as they are shown.
- Checking a large text is four to ten times faster. Rendering a long body is faster too: about 1.6 times for English prose, less in other languages, and up to twelve times for short lines of plain ASCII. A short card with every field set takes 0.05 ms longer, for the checks above. Time grows in step with the size of the text, also for a text with a finding on every line or with thousands of different hidden characters.

### Fixed

- More characters that draw as nothing are refused: the blank Braille pattern, the object replacement character, the musical null notehead, the Egyptian blanks and the code points that are never characters. Format characters newer than the running Python's Unicode version are refused as well, on every Python.
- A fake rule line made of en dashes, one long dash, dashes mixed with box-drawing characters or other glyphs that join up is refused. So is one whose glyphs are parted by combining marks, U+FE0F or thin blanks, or drawn as strokes over blanks. Before, each of these passed.
- Reply words are found with markdown emphasis around them or inside them, as in `_yes 3f9a1c_` and `y**e**s 3f9a1c`.
- A sender's name and address are checked as the line they make together. Before, the name "Reply yes" and the address "7c2b9d" each passed and the card showed the reply.
- A capital whose small letter is on the look-alike list folds to Latin too, a tab or a line separator parts two words of a phrase as a space does, and a header is found after any kind of line break.
- An encoded word with spaces inside it is refused in a one-line field, since some mail clients decode it.
- "Invoice No. 104233" is no longer refused as a card's reply words. A "no" before plain digits passes, since a forged one can at worst drop a card.
- "Q&A" and "AT&T" are no longer refused as HTML character references. A field is refused only when HTML would decode something in it.
- A space mark typed into a body is wrapped like any other text. Before, a long one made a line wider than the card and a piece over the limit.
- A symbol in emoji style counts as two columns, and signs that fonts draw very wide, such as U+FDFD, as 5 to 13. Before, each counted as one, so a row of them could wrap past the gutter on a phone.
- The skeleton of a Korean text keeps its syllables whole. Before, it held their parts, so a compiled Korean pattern never matched.
- `Card.refusal()` answers for an id that is not text. Before, it raised a TypeError.
- A title or an expiry made only of blanks is refused.
- `render` refuses a JSON object that gives a field twice. Before, the last one was shown without a word.
- An output that is closed or cannot be written or encoded, and JSON nested too deep to read, end in one line on stderr and exit 2. A file name or a field name can no longer break that line or send control codes to the terminal.

## [0.1.0] - 2026-10-12

### Added

- `hidden_in` and `refusal`: find and refuse hidden and reordering characters, named by code point, never stripped.
- `skeleton` and `reads_as`: read a text as a person would, and tell whether it reads as a header, a comment marker, a card's reply words or a protected phrase.
- `Card`: an approval card with every body line wrapped to a width in columns (default 36, wide characters counting two) and a gutter on every shown line, a rule line no body may draw, runs of line-drawing characters refused, space runs shown with their count, and one-line fields that refuse line breaks, encoded words and character references.
- A release line split in two, and every footer line (author, expiry, release) refused when wider than the card's width, so no footer line wraps on a phone.
- `Card.render(limit)`: the card cut into pieces on UTF-16 units, never splitting a surrogate pair or the frame; `is_whole` says whether it fits.
- `Entry` and `label_lines`: write notes another program reads back, where every line outside an exact entry is labelled as the model's.
- `approval-wall check` and `approval-wall render`, with `--json` on `check`, `--limit` on `render`, a `width` field in the card JSON, and exit codes 0, 1 and 2.
- The original function names (`note_refusal`, `hidden_refusal`, `marked` and the rest) for code written against the module this package grew out of.
