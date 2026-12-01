# A second witness, and stage 2 as the trigger (30 Nov 2026)

Group `second-witness-2026-11-30` (E2's readings, cells LAB-PADDLE-HO-E2 and LAB-PADDLE-HB-E2). The local chain reaches
93 % of pages passing only because a judge reads every page; the judge is the cost. Stage 2, the free check against the
PDF's text layer, already decides which of Sonnet's pages a judge sees (72 % of the free corpus's served pages are judged:
49 % for a block stage 2 cannot check, 15 % suspicious, 8 % the random sample). Two experiments on the 60 first-stage
pages of the mini pilot and the held-out sets, measured against the judge's stored verdicts (18 of the 60 pages bad).
Chapter: [phase 4](../phase_04_local_readers.md).

## Comparison

**E1, a second witness for what stage 2 cannot check.** Qwen3-VL-30B reads every formula, table and uncheckable prose
region again, independently; where its reading and the first reader's agree, the block counts as confirmed. Agreement is
measured with the gold score's own instruments: a formula by its KaTeX tokens, a table by its cells (all in place, or the
same filled cells), a paragraph by its printed content in order (words and formula tokens), drawn text by its words.

| uncheckable block | confirmed by the witness |
|---|---|
| formula | 107 of 113 |
| paragraph with inline math | 69 of 110 |
| table | 12 of 48 |
| paragraph of drawn text | 7 of 15 |

Not one confirmed block is a block the judge named on a bad page. As a rule for which pages a judge sees:

| pages the judge sees, of 60 | judged | bad pages left unjudged |
|---|---|---|
| today: invalid, suspicious, or any block stage 2 cannot check | 59 | 0 |
| with the witness (strict agreement) | 56 | 0 |
| with the witness (content agreement) | 51 (50 with 70.a's table measure) | 0 |

These pages were chosen for their structure. Carried over to the mix of the free corpus's 1,773 served pages (an
estimate, the rates measured here applied to the kinds of block each page holds), the judge's share falls from 72 % to
about 63 %; with tables confirmed at 80 %, about 53 %; with drawn text at 90 % too, about 48 %; with inline math at 85 %
and figure text at 70 % as well, about 40 %. Tables are the largest kind in the corpus (1,202 blocks) and the weakest
confirmed here.

**E2, stage 2 as the trigger.** The prose regions stage 2 called suspect on sets A and B (12 regions, 8 pages) read again
by GLM-4.5V with no judge before it, then stage 2 run again:

| page | the judge before | stage 2 after | the judge after |
|---|---|---|---|
| finance p. 401 ("or example") | bad | clean | **ok** |
| carta p. 4 | ok | clean | ok |
| finance p. 433 | ok | clean | bad (a caption bound to the other panel; the first judge had passed the same binding) |
| deep walk-forward p. 10 | bad | clean | bad ("≥30%" for a printed "¿30%", a paper font's own glyph) |
| finance p. 436 | bad | still suspect | ok (the same text a judge passed in HB2) |
| deep walk-forward p. 34, finance p. 438, accounting p. 721 | bad, bad, ok | still suspect | |

Stage 2 found a misread prose word and the re-read mended it with no judge; but a page stage 2 calls clean after a
re-read is no certificate: a binding and a printed glyph are outside what it sees.

**Why the two readers' tables differ (70.a).** Every table block stage 2 cannot check, its first reading beside the
witness's, each difference sorted into the first cause that explains it (`tables_diag.py`; a few blocks count twice, since
stage 2 names them for two reasons):

| cause | tables |
|---|---|
| confirmed (every cell in place) | 9 |
| the same filled cells in another grid | 3 |
| the same print, other math notation or spacing | 4 |
| the same characters cut into other cells (T-accounts: "5,500 Jan. 10" in one cell or in two) | 11 |
| content differs | 25 |
| a currency sign one reader left out | 1 |
| cut at the token limit, or no table from the witness | 2 |

Only the third row is pure form, so only it was added to the content measure: a table now also counts as confirmed where
both readers' filled cells hold the same print (`printed_cells`). Cells cut differently stay unconfirmed, since there the
pairing of an amount with its date is at stake. Within "content", two patterns: on spreadsheet screenshots (finance
p. 213, 262, 339, 501 to 503, 589) the first reader writes the printed column letters and row numbers and the witness
leaves them out (up to 6 tables differ by that frame alone), so there the witness is the one wrong; and real misreadings
by one reader ("3.993" or "4.093", "4,665" or "500"). With the refined measure the judge sees 50 of the 60 pages (51
before), still no bad page left unjudged and no block the judge named confirmed; on the corpus's mix the estimate stays at
about 63 %, since 13 of 48 tables are confirmed instead of 12.

**The witness told to keep a spreadsheet's frame (70.c).** One sentence added to the witness's table prompt
(`witness/table-2`, a prototype): a spreadsheet screenshot keeps its printed column letters and row numbers. Qwen3-VL read
the 66 tables again with it; 44 came out otherwise. The spreadsheets now agree (finance p. 262, 339 and 502 confirmed or
alike but for the grid), while the frame cost tokens elsewhere (three tables cut instead of one), so the count of
confirmed tables stays at 16 of 55. What changed is what the disagreements mean: on the spreadsheets they are now real
misreadings, and the witness finds the first reader's (finance p. 503's column head read as the CJK character "一", the
fault the judge named, the witness reading "I"; "$301,470" against "$301,970" on p. 589). A disagreement is a signal
worth a judge's look, which is how the rule uses it.

**Qwen3.8-27B thinking as the table witness (70.b).** The best second reader of tables (221 of 224 against gold on the
mini pilot) read the 66 tables with the same prompt overnight: 5.5 hours against Qwen3-VL's 10 minutes, four tables cut
at 8,192 tokens and two left empty, the thinking having spent the budget. It confirms 19 of the 55 table cases (Qwen3-VL
16); the judge would see 48 of the 60 pages (50 with Qwen3-VL), still with no bad page left unjudged and no block the
judge named confirmed. On the corpus's mix the estimate stays at about 63 %: most pages there hold several tables, so a
better rate per table moves the chance that all of a page's tables agree only a little. The tables differ for real
reasons, and a stronger witness does not change that.

| table witness | prompt | tables confirmed of 55 | pages judged of 60 | the corpus estimate | time for 66 tables |
|---|---|---|---|---|---|
| Qwen3-VL-30B | `glm45v-second/table-1` | 16 | 50 | about 63 % | 4 min |
| Qwen3-VL-30B | `witness/table-2` (the frame kept) | 16 | 50 | about 63 % | 10 min |
| Qwen3.8-27B thinking | `witness/table-2` | 19 | 48 | about 63 % | 5.5 h |

**Stacked entries as rows of their own (70.d).** Where both readers read the same characters but the first put a
T-account's stacked entries into one cell (11 tables), a variant took the witness's finer cutting and the judge read the
five pages it touched: three stayed ok, accounting p. 279 stayed bad (now amounts in the wrong column), and accounting
p. 155 turned from ok to bad ("Bal. 1,200" on the wrong side). The same characters do not make the same table: in a
T-account the side and the line an amount stands on are content. So these tables rightly stay unconfirmed, and a
convention for stacked entries is not something a second reader's cutting can settle.

**Paragraphs read as printed (71.a, 1 Dec).** Why the witness confirmed only 7 of 15 paragraphs of drawn text, sorted by
cause as 70.a sorted tables (`drawn_diag.py`): mostly the measure. E1 compared the first reading's raw body, its LaTeX
included, with the witness's text with its math cut out, and counted an escaped "\$" against a "$". Read on both sides
as printed (an escape undone, a formula as the words its rendered tokens make, a sign kept with its number), 14 of the
17 blocks of drawn text (15 paragraphs, a caption, a table) agree word for word, 2 differ only in form (spaces lost inside a `\text{}`, a `\times` written outside math), and one had
no witness. Paragraphs with inline math, where the stream of characters and KaTeX tokens failed on form alone, are now
also confirmed where both readings print the same. Two safety rules came with it: the words must agree exactly, since at
0.98 one changed number in a long paragraph would pass; and the math symbols must agree in order, since the words keep
only tokens with a letter or a digit, which hid "↓30%" against "≥30%" on deep walk-forward p. 10, the very block the
judge named.

| pages the judge sees, of 60 | judged | bad pages left unjudged |
|---|---|---|
| with the witness (content agreement, 70.a's tables) | 50 | 0 |
| and paragraphs as printed (71.a) | 48 | 1 |

The bad page left unjudged is finance p. 445, and its fault is not in any block: a line of values written before its
header line, an order of two blocks. Stage 2 checks the order of words within a block, never of blocks across a page,
and a witness of single blocks cannot see it either; the page went to the judge before only because a drawn paragraph
happened to stay unconfirmed. One confirmed block is one the judge named, as a minor binding (a paragraph marked as a
caption, finance p. 503), which a witness of words cannot see either. On the corpus's mix the estimate falls to about
61 % with these rates, and to about 60 % with held-out set C's pooled in (its own document:
[heldout-c-2026-12-01.md](heldout-c-2026-12-01.md)).

## Performance

FiniexCompute, 30 Nov, 18:02 to 18:17: Qwen3-VL-30B-A3B read 322 regions (196 formulas and tables, 126 prose) in about
11 minutes, under 1 s a formula and about 2 s a table; two tables of a thousand cells reached the 8,192-token limit.
GLM-4.5V read 17 prose regions in 2 minutes. The judge: 4 pages, one agent.

## Course

Stage 2 was run first on the 60 pages beside the stored verdicts (68.d): it calls 9 of the 18 bad pages suspicious, but
57 of 58 valid pages hold a block it cannot check, chiefly formulas, inline math and tables. So E1 asked a witness for
those blocks; inline math was added once the count showed it as the largest kind on these pages. A first, strict measure
of agreement (every inline formula alike) failed on notation alone (a variable set as math by one reader, as text by
the other; `\overset` for `\stackrel`), so a content measure was added beside it, and both are reported. E2 was measured
on sets A and B only: the mini pilot's first stage is an assembly that takes no re-read text.

## Models and settings

| role | model | settings |
|---|---|---|
| witness (E1) | Qwen3-VL-30B-A3B Q4_K_M | llama.cpp, every layer on the GPU, 32k context; prompts `local_qwen3vl_formula_reread.txt`, `local_second_table_region.txt`, `local_second_text_region.txt`; 8,192 tokens |
| re-reader (E2) | GLM-4.5V Q4_K_M | as V9, without thinking; `glm45v-second/text-1` |
| assembly | `paddle-blocks-to-page1/9` (set A), `/10` (set B) | parameter sets `paddleocr-vl-glm45v/13` and `/14` |
