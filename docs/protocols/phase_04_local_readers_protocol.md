# Protocol: phase 4, local readers on a bench machine

The record of how this phase came about, mistakes included.

## 2026-11-26/27, the night

- **The machine.** ROCm 7.1.1 from the Ubuntu archive (109 packages, 0.95 GB) found the GPU as gfx1100, 25.75 GB. llama.cpp
  was built with HIP for gfx1100 in four minutes. PyTorch 2.15.0 has ROCm builds for Python 3.14, so no older Python was
  needed. The weights came at about 9.4 MB/s, 26.5 GB in all.
- **Only free pages.** The mini pilot's 20 pages, rendered by the pipeline's own renderer at the tier Sonnet got, with
  `page/1` and each page's user turn byte for byte.
- **Mistake in our script, not the model:** PaddleOCR-VL's first run failed on all 20 pages. Its card's line
  `image_processor.min_pixels` no longer exists in transformers 5.24.1, which keeps sizes in `size`, whose default is
  already the card's 1280·28·28. Fixed once, read again.
- **A gap in the night's chain:** that first run's smoke test passed although its one page had failed, because the script
  recorded the error and exited normally. A run whose every page fails now exits with an error, so the chain stops there.
- **A claim corrected:** the night's log said Qwen's boxes lie on a 0–1000 scale. Mostly true: on 5 of the 20 pages one box
  or more was written in pixels, the footer at a height up to 2,140. The import rescales only a box wholly on the scale and
  counts the others.
- **GLM-OCR in its text mode left a page's table out** (finance p. 298); it has a mode of its own for tables. A finding for
  the comparison, not something the converter repairs.

## 2026-11-27, the import

- **Test cells and the Lab.** Four test cells, nothing buys them; their readings are found by their label, since no
  pipeline cell asks their question (Qwen's system prompt is `page/1`, but its mode, `local`, is no pipeline cell's).
- **Checked:** 80 stored, a second import stored nothing; the free export lists the four beside the served reading on
  every page, the served one unchanged; the free shelf's counts are unchanged to the page.
- **Not repaired on purpose:** inline `$…$` stays as written. Turning it into `\( \)` would be a guess on finance pages,
  where most dollar signs are money.

## 2026-11-27, prompts and verdicts

- **The agents' prompts had no fixed text.** Of the 87 reader agents' prompts sent from 19 to 26 Nov, 2 lines stood in
  every one: each run's prompt had been written anew, with notes for that run. A template version per prompt
  would have been one version per call. All 145 agent prompts of those days were saved locally on 27 Nov, before the
  transcripts' cleanup; tying each to the readings and verdicts it made is the backfill still to do. **→ now** (the same
  day): done, see below. From now on code renders the prompt from a registered template (decision 22.a).
- **The prompts' authors from the transcripts:** the transcripts left reach back to 30 Oct and show who wrote
  `page/1`, `judge/1` to `judge/3`, `classcheck/1` and `correction/1`; for `page/2`, `page/3`, `judge/4` and
  `correction/2` they show nothing, and those origins stay null.
- **Mistake found by the first run:** the session judge named a page's folder by its work and page, so four test cells on
  the same 20 pages wanted one set of folders and three found it taken. A test reading's folder now carries its cell.
- **The judge's plan for test cells is its own.** The check flow's plan keeps one reading per page across the cells it is
  given and adds its keys to the pipeline's kept sample; the Lab's plan takes each test cell alone, judges every reading
  the parser can cut into blocks, malformed ones included, and leaves the sample alone. 79 requests: 20 per model, 19 for
  PaddleOCR-VL, whose looped page has no page to judge.

## 2026-11-27, a review and the backfill

- **An independent review of the three commits** (an agent given the code, not our conclusions) found five faults, each
  reproduced, and each now fixed with a test:
  - a promoted page was marked protected, but the commands that read pages again asked only the verdicts, so a re-read
    could replace the person's choice;
  - an accept naming a Lab reading served it past the promotion and its reason;
  - accepting a promoted reading undid the promotion;
  - a reading promoted again after a reset stayed discarded;
  - the view's "standing" counted notes, and so could differ from the verdict the page is served by.
  Smaller: the pipeline's own plan now refuses a test cell, and a time without a zone no longer stops an export.
- **Still open, a design question:** a reset of a promoted page serves the pipeline's reading the person had replaced,
  not the text layer. An accepted page behaved the same way before this work.
- **The backfill, and a mistake in it:** the first pass tied only 1,005 of 2,322 session readings. The batch files a
  reader's prompt names had been reused by later runs, so they listed other pages. The first pass also read only the
  sessions' own transcripts, not the agents' own, and took an agent's kind from how its prompt began, which the first
  nights' prompts did not match. Each agent's own transcript names the prompt it was started with and every folder it
  wrote into. Taken from there, 2,293 of the 2,322 session readings and all 1,334 session verdicts are tied to the exact
  prompt that made them. 29 readings and 57 calibration verdicts point at the entry without text.
- **The reader agents too:** `night_run batch` now writes each batch's agent prompt from `reader-agent/1` beside the
  batch file (`batch_NN.prompt.md`); every page of the batch names it, and the reading stored from it keeps it. A
  licensed run's note is added by code, a run's own note with `--notes`.

## 2026-11-28, the pages looked at, and the verdict

- **The operator looked at the test readings in the Lab** (#18's form, page by page, each reading with its judgement
  beneath). On finance p. 343 MinerU's formula showed "(11.26)" drawn into the fraction. Nobody had flagged it: not the
  validator, not the converter, not the judge, and gold only as a low score (1 of 5 formulas exact) that nobody had
  opened. The cause was ours: MinerU wrote `\tag{11.26}`, LaTeX's own place for an equation number, and the converter
  passed it into the formula instead of `label=`. The served readings never held one; the default reader writes `label=`.
- **Why the judge missed it:** the number is printed and stands in the reading, only in the wrong field. That is form,
  not content, and form belongs to a check by code, which runs on every reading and before any model. Hence validator
  `page/1.5` (49.a), not a line in the judge's prompt.
- **Not imported again (48.b):** with the verdict below, a fairer MinerU score changes no decision; the gap is written into
  the report as a limit of the measurement.
- **The verdict (50.a):** none of the four is strong enough for the pipeline. MinerU, nearest on formulas and tables,
  loses currency signs; the two small document models lose tables; Qwen breaks the format and fills the GPU. The
  bake-off is parked until stronger local readers exist.
- **A mistake of ours, found the same day:** asked whether a larger GPU would help, we compared the night's numbers with
  OmniDocBench v1.6, where PaddleOCR-VL-1.6 scores 96.34 and the leaders are all small (0.8 to 1.2B). PaddleOCR-VL had
  found 21 of 224 table cells here. The night had given PaddleOCR-VL and GLM-OCR the whole page with a single OCR prompt;
  both are built as a layout model that cuts the page into regions, each then read with its own task prompt (text,
  table, formula). They never got their table prompt, and the boxes the layout stage gives were never there to keep.
  MinerU, the one model run in its own pipeline, came out best. The verdict above is therefore unfair to those two; the
  report says so, and a second measurement in their own pipelines is the operator's to decide.
- **The second measurement (51), the same afternoon, cut to save the week's tokens:** an independent review of the plan
  first (an agent given the code and the vendor's sources, not our conclusions). Its three critical findings held where
  we could check them: the vendor ships the whole pipeline without PaddlePaddle on the GPU; that pipeline strips every
  `$` from a block with math (seen in the installed code); the night had shown the page at 868×1120 and our importer had
  turned tables into prose. On the machine: Python 3.13 through uv (PaddlePaddle has no 3.14 wheels), OpenCV's headless
  build (no libGL on the server; the run script answers PaddleX's check for the desktop build's name). Table cells rose
  from 21 to 221 of 224, the default reader's own count. The review of the finished script (56.a), the judge on 17 more
  pages and the view wait until the tokens are back.
- **The optimisation (61.a), the same afternoon, in iterations on the 20 gold pages, the GPU one job at a time:**
  iteration 1 changed the reader's settings and gained nothing (formulas 89 either way), so the vendor's defaults stayed.
  Iteration 2 mended the form in the assembly (a bare `$` in a formula, `$…$` math in prose): 100 of 112, 19 of 20
  valid. Its first version paired dollars wrongly and turned a table head's "Value ($)" into math (finance p. 405); the
  judge's verdict on that page led us to it, and the fix pairs them from the left, as new assemblies (/5, /6) beside the
  old ones, two pages judged again. Iteration 3 sent regions to Qwen3-VL as a second reader: first every formula KaTeX
  could not render, which was useless, since every formula rendered; then the formulas a judge's finding names, which
  fixed 3 of 3 pages. Qwen's figure description invented an axis label.
- **A slip while registering:** a parameter set already named by readings was edited (its list of cells); reverted at
  once, so its content stayed byte for byte, and the rule that a set named by a reading never changes held.
- **Six levers tested for feasibility (63.a), on hints from a side session:** crop size halved kept every gold score and ran
  28 % faster; a loop stop cut the night's 221 s page to 6 s with the same text up to the stop; parallel slots and a
  smaller KV cache each changed answers, so both belong in the parameter set if used; vLLM was not installable (a CUDA
  wheel; AMD's route is Docker, which the machine lacks); GLM-4.5V is supported by our llama.cpp.
- **GLM-4.5V as the second stage (lever 6), the same evening:** the download was first started throttled, against the
  operator's standing word (downloads at full speed unless they say otherwise), and restarted at full speed. With the
  model file mapped, memory filled and a request ran past the 10-minute timeout; our script wrote its answers only at the
  end and lost them. Fixed with `--load-mode none` (the flag `--no-mmap` no longer exists), a 30-minute timeout and every
  answer written as it comes. A `pkill -f` matched its own ssh command once; processes are now stopped by pid. A test of
  Qwen3.8-27B was first started outside the machine's lock and restarted under it.
- **Counting verdicts by text identity, two mistakes of our scripts:** the first count assembled every variant from V6's
  folder, so V8 to V12 got V6's verdicts; and a score passed `second=False`, so the second reader's answers were left
  out. Both found by numbers that did not move between variants, and fixed before anything was reported.
- **Thinking or not (V9 to V12):** GLM-4.5V without thinking was the best second stage, 16 ok and 4 bad over the 20
  pages; with thinking it dropped printed row labels and braces, so thinking stays off for transcription.
- **Iteration 4, the layout stage's own faults (V13, V14):** the four pages left were none of them formulas or figures.
  Looked at on the page image: a printed line no region covered, two regions over one line, the vendor's reading order,
  and a journal printed as tall cells. Order, gaps and unions were mended by code (the gap finder and the union rule
  each found exactly the one case on 20 pages), the regions read by GLM-4.5V; the judge's minor finding on p. 393 (an
  equation number as its own paragraph) did not recur. Reading every table again by GLM-4.5V lost cells against gold
  (215 of 224 against 221), and in looking for why, the first reader's own three missing cells turned out to be ours: a
  line break written as `\n`, kept by the vendor's converter; written as `<br>`, every table cell is right (224). So
  only the table the judge flagged is taken from GLM. Result: 19 ok, 1 bad, where the bad page's journal went from three
  findings to one. The gap finder's thresholds were set on these pages, and the table prompt was written after seeing
  the journal; both are said in the parameter set's limits.
- **The formulas gold still missed (65.a), the same evening:** each of the 12 looked at against its page. Three were
  ours: the form repair of iteration 2 had taken "$5.91 \times 10 = $59.10" for math and dropped both dollar signs.
  One was a reader's error the judge had passed: an equation number read as a power of an amount. Three were one
  derivation cut into a region per line. Three rules by code (assembly /8) brought 100 to 107; the four changed pages were
  judged, all ok. Writing the money rule, a Python script passed through a shell heredoc lost its backslashes once more
  (the known trap); it was rewritten with the editor and the tests caught nothing left of it.
- **Code as code (66.a):** the operator compared V13 with the served reading on finance p. 446 and found the R lines as
  paragraphs. The judge had passed them, since every word was right; the class is what a quote of a listing needs. Before
  the fifth flag the assembly became one number; every stored reading was rebuilt from its stored answer to show the
  change moved nothing (191 of 191 the same). On the operator's word, the next step is a held-out set: new hard free
  pages no rule was written on.
- **Tables by a second reader (65.b), the same night:** six readers on all 17 tables; none beat the first reader over
  all of them, Qwen3.8 thinking came nearest (221 of 224) and alone with Qwen3-VL read the hard journal completely. So
  the first reader keeps its tables and Qwen3.8 thinking reads a flagged one; with it the last bad page passed (V17:
  20 of 20). Two slips of ours: the run script's error line split a file name at a space (harmless, its fallback held),
  and a judge left a stray file in its base folder, which we looked at and deleted.
- **The held-out set:** chosen before any of its pages was read, by a rule written down first; publisher gold turned out
  to exist for the mini pilot's pages only, so the served readings became the reference and the gold condition was
  dropped from the rule before it ran. The instrument was checked on the mini pilot first. The result is the plainest
  one of the day: what was a general fault (the cell breaks, the missed lines) carried over; what was fitted to two R
  pages (the code rule) did not. The held-out set is now spent: a rule written after seeing it is measured on new pages.
- **HO2:** the flagged regions of the held-out set read again by the chosen second readers; 7 of the 8 bad pages passed.
  The judge's prompt files were handed to two agents of four and two of ten pages, the same text with the folders split,
  since one agent for twenty pages with tables of up to 988 cells would have run out of room.
- **Code rule v2 and set B (67.a, 29 Nov):** the rule was trained on set A and frozen before set B was chosen; a test
  caught it taking a section heading after code for output, and an extra rule (a heading counts only without a word)
  went in before the freeze. On set B it found 3 of 10 code lines against 8 on set A: the misses are this book's print
  (a space before the bracket, a prompt without a space), and a third version is left until there are fresh code pages to
  test it on. Two slips: the code rule's first draft dropped printed spaces (LaTeX ignores them, the page does not),
  caught on set A before the freeze; and one short machine run was started before its booked window, the line in the
  plan corrected to the true time. A fault of ours found by the judge: a joined formula named only its first region.
- **The code review (56.a, 30 Nov):** run as planned on 28 Nov, after the fact, since the week's tokens had struck it
  then; an independent agent given the code and the frame. Of its 17 findings 16 held when checked; one recommendation
  was declined with its reason (counting verdicts only). Two slips of ours while mending: the import first recorded a
  test's readings into the real pipeline database (two rows of a test's keys; the database backed up, the rows removed,
  the table's delete guard put back in the same transaction, and the import now writes only for the real store); and a
  first dollar rule took an inequality's `<` for a table cell's edge, caught by comparing /10 with /11 on all 60 pages.
  A shell heredoc twice more turned an escape into a control character; every Python file was then scanned for them.
- **A second witness (69.a, 30 Nov):** chosen by the operator from three options to lower the judge's share (the
  operator's aim: 50 to 70 %, later 40 %). The witness was Qwen3-VL rather than GLM-4.5V, since it read tables nearly as
  well (220 of 224) at a fiftieth of the time. Inline math was added to the witness's work after the count of uncheckable
  blocks showed it the largest kind; the strict agreement measure failed on notation, so a content measure was added and
  both are reported. A run began three minutes before its booked window; the plan says so. The judge on E2's pages was
  uneven once more: it called a caption binding wrong that the judge before it had passed.
- **Why tables differ (70.a, 30 Nov evening, held by the operator until 21:31 for the token limit):** every uncheckable
  table sorted by cause before the measure was touched; only the one cause that is pure form (the same print in other
  math notation or spacing) was accepted, and cells cut differently were left unconfirmed on purpose. The finding is
  that the tables differ for real reasons, so the next lever is the witness's reading of tables (a stronger reader, or
  its prompt keeping a spreadsheet's printed frame), not the measure.
- **70.b to 70.d, the same night (the operator: "kannst du alles mal probieren"):** 70.c and 70.d measured first, 70.b
  (Qwen3.8 thinking on the 66 tables) left running into the night with its booking extended. 70.c's identical counts
  looked like a fault of the analysis and were checked: the tables had changed (44 of 66), different ones agreed, and the
  sum happened to stay at 16. 70.d was the one experiment of the night that made a page worse, which is what it was
  there to find out.
- **70.b, overnight:** Qwen3.8 thinking ran 5.5 hours and seven minutes past its extended window (the plan says so). The
  operator asked for the bench machine to be switched off once done; a remote poweroff needs a password line 1 does not
  hold, so it was left on, the booking line corrected after it had first claimed the switch-off.
- **71.a to 74.a (1 Dec):** the operator chose all four recommendations at once and switched the bench machine on for
  set C. The set was chosen by its rule before any page was read, and the criterion written first; the machine ran 12
  minutes and was switched off when its work was done, on the operator's word, by the procedure now kept for it. The
  drawn-text analysis showed the earlier measure unfair to the witness, and the fairer one was then made safe twice
  over by cases: exact words (a similarity threshold would let a changed number pass) and math symbols compared too,
  after the first fair version confirmed a block the judge had named (deep walk-forward p. 10). The paragraph measure was
  refined while set C's disagreements were read, after a first count of 90 %, and the set is said to be not fully held
  out for it. With the fairer measure one bad page of the 60 is no longer judged (finance p. 445, an order of blocks):
  it was judged before by chance, and it is reported, not hidden. The table judge's first pairing of crops and
  transcriptions went by cell content and mixed up a page's identical empty ledger forms; one look at a crop caught it,
  and pairing now goes by the served reading's own boxes. Slips: a shell heredoc once more turned a regex escape into a
  control character (mended with the editor), and a helper named like a local variable crashed one run.
- **76.b and 77.a (5 Dec):** the operator asked for both after reading the report. The table judge's second version
  changed one line only, so its measure stays comparable: the first version's 127 verdicts were set aside in the same
  folders and the same agents' prompts ran again. The page judge's prototype could not be gated in the session before:
  the session's calibration knew only the active version, so `session_judge calibrate` and `score` took a `--version`,
  with a prototype's folders and report apart from the active one's. Asked about the order fault of finance p. 445, the
  stored first stage was checked again: its order came from assembly /6, and /7 on already sorts by position, so the
  fault was the assembly's and is mended; what stays open is that no free check looks at the order of blocks.
- **75.a, 79.a, 81.a and a control run (5 Dec, the operator: "alles deine Empfehlungen"):** the order check was measured
  before it was built: the first rule flagged 38 served pages, and looking at ten of them showed nearly all to be section
  headings matched to the running head, so headings and the page's top band were left out before anything entered stage 2;
  the remaining flags were each looked at, and one of them is a fault the judge had passed. An existing test said a block
  written elsewhere than the layer is no error; its point (a float may move) was kept and its example changed from two
  paragraphs to a footnote. The prototype judge's targeted measure was found to have no pages to measure on, so only the
  control run of the active judge was started, to show how far two of its runs differ. The title rule of the work search
  was first set at half the title's words, which would have let one word such as "trading" name every two-word title; it
  was set to more than half before anything was committed.
- **83.a, step 2 (5 Dec, the operator: "mach selbstorchestriert weiter, du hast die Ressourcen um zu judgen"):** the book
  first proposed for the test turned out to be a kept edition that serves nothing, so another one was taken. The witness
  looked weak (half its answers disagreeing, a fifth not rendering) until its failing answers were read: narration with the
  LaTeX at the end, recovered in the analysis, not in a new run; the judge sample had been drawn on the first count and was
  read again under the second, which is stated beside the numbers. Found on the way, and mended the same hour: today's
  title rule had named held works as examples in a test and a docstring, and today's chapters had given counts of the
  private holdings; the release check caught the first, a reading of rule 251.a the second. The example titles reached the
  public history in one commit; whether to rewrite it is the operator's.
- **18.a, 1.a, 2.a and 21.b (5–6 Dec, the operator: "deine Empfehlung", then "baue eigenorchestriert"):** the first whole
  licensed book was read by the local chain and judged in the session; its control failed the criterion written before
  the run. Its cause was found by code, not by the judge: the book's text layer drops accented letters, /12 had copied the
  shortened word over the reader's right one, and stage 2, checking against the same layer, could not see it. Assembly /14
  refuses such a swap; to keep the judge's verdicts, only the pages whose text /14 changes were stored again and judged
  again, which made the rest keep their /13 readings and verdicts. Judging the rule's remaining pages was stopped (2.a).
  What a local reading serves was decided after this result, not before: the first recommendation (serve where the judge
  passed or the rule never sent the page to it) was withdrawn once a fifth of the judged rule pages proved bad, for judged
  pages only (21.b). Counting it, the first export served fewer pages than the judged-ok readings: three pages held a newer
  reading with byte-identical text the judge had not seen, so the rule now takes a twin's verdict as the views already
  showed it; two pages the judge passed fail today's validator and stay on the text layer. The two sessions' counts
  differed by exactly those pages until each was named.
- **22.a (6 Dec, the same word):** the formula-box measure's first run called 68 boxes cut and 701 display formulas
  unboxed. Neither was believed before the pages were looked at with the boxes drawn on them: the cut signs were large
  brackets whose font box reaches above their ink (glyph-accurate boxes since), the unboxed formulas were references with
  years, then the pieces a text layer cuts a sentence into around an inline fraction (pieces joined into rows since), then
  equation numbers wrapped below their boxed formula or cited at a line's end (numbers count only for two-in-one since).
  Each refinement removed a false alarm on pages looked at; none was made to lower a count on a page not looked at. What
  stays counted as unboxed includes short numbered conditions the reader wrote as paragraphs, said beside the number.
- **26.a, 27.a, 28.a (6 Dec, the operator, after a payoff table read as a formula):** a glyph witness per block first,
  then a loop that reads a marked formula again (at most three rounds, a second local reader with more context from the
  second round), an outside model only as a comparison where the local ones fail; the loop is adopted only if a held-out
  set improves. Before the witness was built, the case it was built for turned out to be flagged already: stage 2 had
  called the page suspicious, the second witness had not confirmed the two tables, and the rule had sent the page to the
  judge, which had not reached it before the plan ended. Said in the chat as "the chain missed it" and corrected there.
  What the chain lacked is narrower: stage 2 never checks a formula body. The witness's first run marked 45 paragraphs;
  each refinement came from a marked block looked at (small capitals, a dotless i, a math-italic font naming Greek
  capitals as digits, an accent raised into the block above, then one fix of that fix: a composed letter's accent had
  been moved too, and a text font's full-height glyph boxes sent a lone accent one line down, so an accent now counts on
  the character that follows it in its line, and only an accent alone in its line is placed by geometry). Two of the
  judge's bad pages the witness first missed were turned pages, now set aside as not witnessed. The judge itself missed
  real faults on pages it passed, which the local reading now serves (21.b): the question goes to the operator.
- **29.a, 30.a (6 Dec, the operator):** the pages the judge passed and the witness marks are no longer served; the
  witness writes which reading it saw (key and text hash) per page, and the export serves a local reading only where that
  text was seen and left unmarked. Strict by choice: a text the witness never saw is treated as a marked one, since a
  fallback to the text layer costs little and a wrong quote costs the project's promise. Counted after the rebuild: the
  pages taken back are exactly the marked ones; no work left or joined the shelf. 30.a fixes how the loop of 27.a is
  measured before it is adopted: the marked blocks of this book as the exercise set, a held-out set of formula pages of a
  second born-digital book read by the same chain, the criterion written before that run.
- **31.a, 32.a, 33.a (6 Dec, the operator; 32.a and 33.a on "ok deine entscheidung"):** /15 mends the text words of a
  prose block with inline math, which /14 kept whole. Its first form was assembled over the book before anything was
  stored, and it would have changed 107 pages: of its 230 word changes 219 were wrong. A footnote's mark or a formula's
  index is printed raised in the text's own font without a space (the same Times, about two thirds of its size, its
  baseline a third of a line higher, read from the PDF's characters), and the layer cuts words at spaces only, so the
  mark sticks to its word; three more were a math letter's text-font tail ("-period" of "T-period" with the T in math
  italic). 32.a takes a pair beside math only where its letters differ and its first letter agrees as printed: 11 changes
  on 8 pages remain, none of the wrong ones. Cutting the layer's words at a raised glyph was simulated as well: it removed
  every stuck mark, but added one word to /15, and it would change stage 2 on every page, so it stays its own question.
  Two simulations went wrong first, each found by its counts (a distance measured across overlapping boxes, object ids
  reused across pages in the script). The rule's known limit: a raised "a" before a word beginning with "a" passes it,
  pinned by a test. 33.a: the operator asked for "never correct on your own, always the original" in the reader's
  instructions; it stands there already (page/1, the second text reader, the formula re-reader, the judge's 147.a), and
  the local reader takes only its vendor's task prompt, so the code enforces it on born-digital pages through the layer,
  and the loop's prompts (27.a) carry the sentence.
  Then stored (only the 8 changed pages), witnessed (47 marked blocks before, 42 after, none newly marked), judged by
  one Sonnet agent (6 ok, 2 bad, both still marked by the witness) and rebuilt: 5 more pages serve their local
  reading; one changed page stays withheld for a block the witness still marks. No work left or joined the shelf.
