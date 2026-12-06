# Phase 4: local readers on a bench machine, measured as test readings in the Lab

Issue #17 (and #6, whose reader this is). The view's side is issue #18.

## Plan

**What.** A page reader that runs on our own hardware: no provider's filter, no API cost, and a night's run that needs nobody
awake. A second machine with a 24 GB GPU (an AMD RX 7900 XTX, ROCm) joined the app park as the bench machine. Four open
models are compared on the same pages, and the best one becomes a reader of its own, for the pages no provider will read
and for runs the API budget cannot carry.

**Technique.** A bake-off against publisher gold (the mini pilot's 20 free pages, 13 with exact truth from the publisher's
own web edition, phase 1), every reading also judged by the pipeline's judge. The models:

| model | size | way in | prompt |
|---|---|---|---|
| Qwen3-VL-30B-A3B-Instruct, Q4_K_M | 19.6 GB | llama.cpp's server (HIP for gfx1100) | `page/1`, byte for byte as Sonnet got it |
| PaddleOCR-VL-1.6 | 0.9 B | transformers on PyTorch for ROCm | its vendor's `OCR:` |
| MinerU2.5-Pro (2605) | 1.2 B | mineru-vl-utils, two-step extraction | the package's own |
| GLM-OCR | 0.9 B | transformers on PyTorch for ROCm | its vendor's `Text Recognition:` |

**Test readings, the Lab.** A reading made beside the pipeline is a test reading. It is stored like any reading, with its key,
image, prompts, parameters, seconds and GPU memory, and it stands in the Lab: never chosen, checked or served, so nothing a
client sees changes. A test cell is a cell nothing buys (`reading_cells.TEST_READING_CELLS`); its readings are imported
(`backend.conversion.reading.local_reader`) and found by their cell's label. The export lists them beside the pipeline,
marked `prototype` and `test_reading`, as it lists a reader prototype's (phase 2).

**Into page/1 by code, never by hand.** Qwen answers in `page/1`. Its boxes lie on its own 0–1000 scale, mostly: a box
wholly on that scale is rescaled to the image's pixels, any other is kept as written, and the record counts both. The
document models answer in Markdown, and a converter (`markdown-to-page1/1`) makes `page/1` blocks of it: display formulas,
HTML and pipe tables, headings and paragraphs. Each block gets a box over the whole page, since these models give none, and
the front matter they cannot know is filled and named as filled. Dollar signs stay text: on a finance page `$` is money, so
`$…$` is never turned into math by guess. The model's own answer is kept beside the reading, by its sha256. A reading's key
covers the image, the prompts, the parameters, the model's answer and the converter, so an import run twice stores nothing
new.

**Every prompt traced to its origin.** Every version in `prompt_versions.json` names who wrote it: a person, a model or a
vendor, on which day, from which source, and how that is known. The past is filled in only with what is certain: the
session transcripts left on 27 Nov show who wrote most prompt files; where they show nothing, the origin stays null
and says so. An origin that names a model as an author is kept on this machine only, and the registry says so. The local models' own prompts are registered as their vendors' (`OCR:`, `Text Recognition:`); MinerU's
are its package's and were not copied, so its entry has no file. The prompts that start a Claude Code session's agents were
written anew for each run until 26 Nov; from now on they are rendered by code from a registered template
(`judge-agent/1`, `reader-agent/1`) with the run's details, kept by their sha256, and every request and verdict names the
prompt that asked for it. An agent whose prompt is lost points at an entry without text that keeps what is still known.

**What a person's verdict answered.** A person's verdict records the judge's record it answered; one given before that
was recorded is assigned the judgement that counted on its reading when it was given, marked as derived. The export says
which verdict stands: the latest counting judgement of the served reading, and of a person's verdicts the latest on each
block. Every reason has a short label beside its sentence.

**Promote.** A person makes a Lab reading the page's reading (`human_verdict promote`, and the view's button): a reason
from a fixed list (`better`, `served wrong`, `only one`, `other` with a note), appended to `promotions` and never changed.
The export pins the promoted reading as it pins a reading a person accepted, the later of the two acts standing; the page is
protected, its route says "promoted from the Lab by a person", and the person's act stands over the judge's finding, as an
accept does. Only a valid `page/1` reading of that page's Lab can be promoted, and only by a person, never by a session on
the operator's delegation.

**Gates, written before any score:**
- Every test reading is listed in the Lab and in no page's choice: the free shelf's counts stay exactly as they were.
- The images the models read are the images the pipeline read (sha256 equal on every page).
- The report sets each model beside the default reader on the same pages: publisher gold (formulas exact, table cells,
  words), the judge's verdicts, seconds per page, GPU memory, and how many answers needed no repair to fit `page/1`.

## Report

**The night of 26–27 Nov 2026** (the bench machine, 80 minutes from the first package to the last page; each model alone on
the GPU, one page at a time, greedy decoding):

| model | pages | seconds per page, median (range) | GPU memory | stopped by |
|---|---|---|---|---|
| Qwen3-VL-30B-A3B Q4_K_M | 20 / 20 | 17.3 (13.0–29.1) | 23.1 GiB, with a 32k context | 20 stop |
| MinerU2.5-Pro | 20 / 20 | 13.6 (5.9–34.4) | 2.5 GiB at peak | the two-step extraction |
| GLM-OCR | 20 / 20 | 10.0 (4.6–36.2) | 3.0 GiB at peak | 20 stop |
| PaddleOCR-VL-1.6 | 20 / 20 | 17.9 (6.4–221.0) | 1.9 GiB at peak | 19 stop, 1 at its token limit |

PaddleOCR-VL's 221 seconds are one page whose table row of fifteen equal coupons it kept writing until its limit (672 times);
greedy decoding without a repetition limit allows that. The three document models ran through plain transformers; their
cards recommend vLLM, so these speeds are a floor, not their best.

**Imported (27 Nov):** 80 test readings, 20 per model, found again by a second import as already stored. The images are the
pipeline's (20 of 20 equal), and the free shelf's counts are unchanged (1,822 read, 1,814 passed, 4,096 served, 1,779 from
readings). How many answers fit `page/1` without repair:

| model | valid | malformed | why |
|---|---|---|---|
| MinerU2.5-Pro | 19 | 1 | a `\times` outside math |
| PaddleOCR-VL-1.6 | 15 | 4, and 1 truncated | formulas written without math delimiters |
| Qwen3-VL-30B-A3B | 12 | 8 | inline math as `$…$`, although `page/1` asks for `\( \)` |
| GLM-OCR | 11 | 9 | inline math as `$…$`, and dollar signs inside formulas |

Qwen was given the rule and did not keep it; the document models were never given it. Their answers are stored as they
came, and the count is a measurement of its own: how much repair a model needs before its output fits the contract.

**The comparison (27–28 Nov).** Publisher gold on the 14 pages that have it, over every reading that parses; the session's
judge (judge/1, `judge-agent/1`) on every reading that parses, malformed ones included, its verdicts never counted
(`python -m backend.conversion.reading.local_reader report`):

| | default reader | MinerU2.5-Pro | PaddleOCR-VL-1.6 | GLM-OCR | Qwen3-VL-30B-A3B |
|---|---|---|---|---|---|
| formulas exact, of 112 | 112 | 93 | 69 | 41 | 30 |
| table cells exact, of 224 | 221 | 218 | 21 | 44 | 217 |
| prose similarity, median | 1.00 | 0.94 | 0.85 | 0.93 | 0.96 |
| judge: ok / bad | 17 / 0, 3 not judged | 12 / 8 | 11 / 8, 1 not judged | 10 / 10 | 20 / 0 |

Qwen's 30 formulas become 69 when its `$…$` inline math is read as math. What the pages showed, looked at in the view's
Lab by the operator:

- MinerU reads the dollar sign as `\mathbb{S}` and drops it from formulas (finance p. 343: the judge's four findings, all
  real). In a finance corpus a lost currency sign changes what a quote says.
- PaddleOCR-VL and GLM-OCR lose tables (accounting p. 192: the body of Table 3.18 is missing). **→ now (28 Nov):** both
  were given the whole page with one prompt ("OCR:", "Text Recognition:"), without the layout stage they are built on and
  without their table and formula prompts; only MinerU ran in its own two-step pipeline. Their table losses measure our
  harness as much as the models, and PaddleOCR-VL scores 96.34 on OmniDocBench v1.6.
- Qwen keeps the content and breaks the format.
- The judge was uneven: Qwen 20 ok with 8 of its readings malformed, MinerU 8 bad with the best gold scores. The judge
  weighs content against the page; form is the validator's.
- The three document models give no coordinates; the converter gives each of their blocks the whole page as its box.

**A known limit of the measurement:** MinerU writes an equation's printed number the way LaTeX does, `\tag{11.26}`, on 11
of its 20 pages. The converter (`markdown-to-page1/1`) passed it into the formula instead of `label=`, so gold counts those
formulas as wrong and the view drew the number into the fraction. MinerU's 93 is a floor. The readings were not imported
again, since the verdict below makes the measurement final as it stands.

**Validator `page/1.5`** (the operator, 49.a): an equation number inside a formula's LaTeX is an error; it belongs in
`label=`. It slipped past the validator, the converter and the judge. Before the rule, every stored reading of both
knowledge bases was searched: 12 held one, all of them test readings (11 of MinerU's, 1 of PaddleOCR-VL's), none a
reading of the pipeline; under `page/1.5` those 12 count as malformed.

**Groups and a registry of parameters (28 Nov, the tables' basis; the view follows):** a run is kept as a reading group
(two append-only tables of the pipeline database; `python -m backend.conversion.store.reading_groups`), and where and how
a reader ran is registered in `conversion/models_and_parameters.json`: the host, the model with its weights, and every
parameter as a versioned set, with the limits known while running. The export names each reading's groups and parameter
set; the night's four sets are registered as retired, PaddleOCR-VL's with its two limits.

**PaddleOCR-VL in its own pipeline (28 Nov, decision 51):** the vendor's pipeline (PaddleOCR 3.7, v1.6, engine
transformers on ROCm: the layout model, then each region read with its own prompt), the same 20 pages, the parameter set
`paddleocr-vl-pipeline/1`, the test cell `LAB-PADDLE-PIPE-MP`, the group `paddle-pipeline-2026-11-28`. Each block's raw
answer was taken before the pipeline removes `$` from blocks with math (`pipeline.py` 579–593, confirmed in the installed
code), and tables were made HTML from that raw answer by the vendor's own converter. The converter into page/1
(`paddle-blocks-to-page1/1`) was built on the 6 pages without gold and committed (d5da55d) before the 14 were scored.

| | default reader | PaddleOCR-VL, night (whole page) | PaddleOCR-VL, own pipeline |
|---|---|---|---|
| formulas exact, of 112 | 112 | 69 | 86 |
| table cells exact, of 224 | 221 | 21 | 221 |
| prose similarity, median | 1.00 | 0.85 | 0.99 |
| pages clean against gold, of 14 | 13 | 0 | 5 |
| valid without repair, of 20 | 20 | 15 | 12 |
| seconds per page, median | | 17.9 | 8.5 |
| GPU memory | | 1.9 GiB | 2.6 GiB |

The 8 malformed readings are the model's own form (a bare `$` inside a formula, inline math as `$…$`), counted raw.
The judge on all 20: **12 ok, 8 bad**, as many as MinerU's in the night. Of the 8, one is our converter's: on
carta-conversano p. 5 it bound equation numbers to the wrong formulas, where several formulas stand close one above the
other (row overlap alone decides badly there). The other 7 are the model's or its pipeline's: formulas that do not
render (broken braces, a bare `$`), a journal table whose rows merged and lost two dates, a sentence read twice, a code
output's line order, a dropped line, a missing word and missing dollar signs.

**The converter's binding fixed, and the form repaired (the same afternoon, 60.a):** `paddle-blocks-to-page1/2` binds an
equation number to the formula just before it in reading order where they share a row, as the vendor's pipeline does,
and falls back to the most-shared row only where that one does not (parameter set `paddleocr-vl-pipeline/2`, the same
raw answers assembled again, stored beside v1). It changed 2 of the 20 pages; both judged again, both ok, carta p. 5
among them. The judge stands at 13 ok and 7 bad: the 18 unchanged readings are the same text as v1's and keep its
verdicts. The form repair is a score apart, never a stored reading (the review's I7): a bare `$` in a formula made `\$`,
`$…$` math in prose made `\( \)`.

| PaddleOCR-VL, own pipeline | v1 raw | v2 raw | v2, form repaired | default reader |
|---|---|---|---|---|
| formulas exact, of 112 | 86 | 91 | 99 | 112 |
| valid, of 20 | 12 | 12 | 18 | 20 |
| pages clean against gold, of 14 | 5 | 5 | 7 | 13 |
| table cells exact, of 224 | 221 | 221 | 221 | 221 |

**An optimisation in three iterations (decision 61.a, the same afternoon; group `paddle-optimisation-2026-11-28`).** A
step was kept only where it gained at least two formulas or one clean page and lost nothing; every variant stands here.

| variant | formulas exact, of 112 | valid, of 20 | clean, of 14 | judge ok / bad |
|---|---|---|---|---|
| v2: the vendor's defaults, our assembly | 91 | 12 | 5 | 13 / 7 |
| V3: formula crops upscaled 4× | 89 | 12 | 4 | |
| V4: V3 and a repetition penalty of 1.05 | 89 | 12 | 4 | |
| V5: v2 with the form repaired in the assembly | 100 | 19 | 7 | |
| V6: V5 and Qwen describing figure regions | 100 | 19 | 7 | |
| V7: V6 and Qwen reading again the formulas a judge flagged | 101 | 19 | 7 or 8 | **15 / 5** |
| default reader | 112 | 20 | 13 | 17 / 0, 3 not judged |

- **Iteration 1 gained nothing:** larger formula crops lost two formulas; the vendor's defaults stay.
- **Iteration 2, the form repair,** made 7 more readings valid and 9 more formulas exact. The first repair paired dollars
  wrongly and turned a table head's "Value ($)" into math (finance p. 405); found when a second repair changed a
  repaired page, fixed (assemblies /5 and /6), and the two pages it had touched judged again.
- **Iteration 3, Qwen as a second stage:** KaTeX renders every formula the first reader wrote, broken ones included
  (an exponent that swallows `= $1,000 x` is valid LaTeX), so it cannot choose them; the formulas a judge flagged were
  read again instead, a re-injection. All three pages so read are now ok (finance p. 179, 204, 486; all three were bad).
  Qwen's one figure description invented an axis label (finance p. 405, bad): describing figures is not trusted yet.
- The 5 pages still bad are the first reader's: a journal table's rows merged, a sentence read twice, a code output's
  order, a dropped line, and Qwen's description. Judged by text identity: a page whose text did not change keeps the
  verdict of the reading with the same text.

**Six software levers tried for feasibility (the same afternoon; hints from a side session, each tested here):**

| lever | test | result |
|---|---|---|
| parallel slots | Qwen's 7 regions one by one, then four at once | wall time 6.4 s → 2.9 s; one answer of 7 changed (a figure's description) |
| a smaller KV cache | Qwen with 16k context, flash attention, q8_0 cache, against the night's settings | GPU memory 22.1 → 19.9 GiB; 2 answers of 7 changed even one by one |
| crop size | the pipeline with half the maximum pixels for text and table crops | the same gold scores on every measure; median 8.5 → 6.1 s per page, the run 197 → 141 s |
| a loop stop | the night's looping page with a stop when 24 tokens repeat four times | 221 s and 4,096 tokens → 6 s and 156; the text up to the stop equals the night's |
| vLLM | what PyPI would install | a CUDA build replacing the ROCm one; AMD's route is its Docker image, and the machine has no Docker |
| a larger second reader | llama.cpp and the weights | our build reads GLM-4.5V's vision part (`tools/mtmd/models/glm4v.cpp`); `ggml-org/GLM-4.5V-GGUF` Q4_K_M is 59.3 GiB with a 0.9 GiB projector; 184 GB free on the models volume; not downloaded |

**GLM-4.5V as the second stage (lever 6, the same evening; V8, set `paddleocr-vl-glm45v/1`):** downloaded at full speed
(61 GB, 90 min), served with the experts of 38 of its layers in the CPU's memory. With the file mapped, memory filled
and one request ran past 10 minutes; with `--load-mode none` it read 40 to 76 image tokens and 13 output tokens a second,
23 to 83 s a region. It thinks before it answers: on one formula the thinking used the whole budget of 1,024 tokens and
the answer stayed empty (Paddle's formula stayed). On the same 7 regions as Qwen, judged on the 4 pages they touch:

| page | Qwen3-VL 30B (V7) | GLM-4.5V (V8) |
|---|---|---|
| finance p. 405, the figure's description | bad: invented an axis label | **ok**: the axes as printed, the unlabelled one said so |
| finance p. 179, two formulas | ok | ok |
| finance p. 204, three formulas | **ok** | bad: an exponent without braces, the row labels "3 years:" dropped |
| finance p. 486, one formula | **ok** | bad: no answer (its thinking ran out) |
| formulas exact against gold | 101 of 112 | 100 of 112 |

The two complement each other: Qwen reads formulas again better, GLM describes a figure without inventing. Taking
each page's better text (every one of them already judged): **16 ok, 4 bad**; the 4 are the first reader's.

**Thinking or not, and a dense Qwen in 8 bit (the same evening, the operator's free hand).** The same 7 regions, the same
prompts; each variant judged over all 20 pages by text identity (a page's text that a judge has seen keeps its verdict;
every new text was judged):

| second stage (V) | thinking | budget | seconds a region | judge over 20 pages | formulas exact |
|---|---|---|---|---|---|
| Qwen3-VL-30B-A3B Q4 (V7) | no | 400 / 1,024 | 0.5–1.8 | 15 ok / 5 bad | 101 |
| GLM-4.5V Q4 (V8) | yes | 400 / 1,024 | 23–83 | 14 / 6 | 100 |
| **GLM-4.5V Q4 (V9)** | **no** | 400 / 1,024 | 6–17 | **16 / 4** | 100 |
| GLM-4.5V Q4 (V10) | yes | 4,096 | 23–200 | 15 / 5 | 100 |
| Qwen3.8-27B Q8 (V11) | no | 400 / 1,024 | 6–44 | 15 / 5 | 100 |
| Qwen3.8-27B Q8 (V12) | yes | 4,096 | 23–506 | 15 / 5 | 100 |

- **Thinking hurts a transcription.** GLM-4.5V thinking dropped the printed row labels ("3 years:") and an exponent's
  braces on finance p. 204, with 1,024 tokens and with 4,096 alike; without thinking it wrote them as printed, and five to
  ten times faster. Qwen3.8 thinking ran out of 4,096 tokens on two formulas.
- **8 bit alone did not lift Qwen3.8 above GLM:** without thinking it kept the content but wrapped formulas in `$$…$$`
  or mixed `$…$` into a label, against the prompt, and missed finance p. 486.
- **The best single second stage is GLM-4.5V without thinking: 16 ok, 4 bad.** The 4 are the first reader's own errors
  outside formulas and figures (a journal table's rows merged, a sentence read twice, a code output's order, a dropped
  line), which no second stage was asked to read.

**Iteration 4: the layout stage's own faults (the same evening; V13 and V14, assembly `paddle-blocks-to-page1/7`).** None
of the four pages V9 left bad was a formula or a figure. Looked at on the page image:

| page | the judge's finding | the cause |
|---|---|---|
| finance p. 446 | the "1" of R's output missing | no layout region covers that line |
| finance p. 393 | a sentence read twice and cut off | two text regions over the same line; the second read it again |
| finance p. 445 | R's values before their head | the vendor's reading order |
| accounting p. 455 | a journal's dated rows merged into one | the journal prints each column as one tall cell |

What was done, each on every page alike:

- **Order:** a block the vendor's order puts after one it stands entirely above, in the same column, moves up past it.
  Two pages on 20: finance p. 445, and accounting p. 767, where item 2 stood before item 1 and the judge had passed it.
- **Gaps:** ink no region covers, found on the page image by code (a 3×3 grey span over 60, regions grown by 8 px, long
  straight runs taken out as rules and box edges). On the 20 pages exactly one finding, the missing "1", read by
  GLM-4.5V without thinking (`glm45v-second/text-1`) and placed after the block above it in its column.
- **Unions:** two prose regions sharing at least half the smaller one's area are read once, as one region over both. One
  pair on 20 pages (finance p. 393), read word for word with its inline formula.
- **Cell breaks:** PaddleOCR-VL's table answer writes a line break in a cell as the two characters `\n`, and the vendor's
  converter keeps them; written as `<br>` outside math (finance p. 393's three head cells, which also made the page
  invalid).
- **Tables by GLM-4.5V** (`glm45v-second/table-1`): all 17 tables read again as HTML scored 215 of 224 cells, against the
  first reader's 221 (224 with the cell breaks). So only a table a judge's finding names is taken (V14: accounting p. 455).

| | V9 | V13: layout mended | V14: and the flagged table |
|---|---|---|---|
| formulas exact | 100 / 112 | 100 | 100 |
| table cells exact | 221 / 224 | **224** | 224 |
| valid | 19 / 20 | **20** | 20 |
| judge over 20 pages | 16 ok / 4 bad | **19 / 1** | 19 / 1 |

The judge was asked on the 5 changed pages only; every other page keeps its text, and so its verdict. V14's journal went
from three findings (dates, merged rows, the page's header) to one: the CR amount beside account 106 is missing, since
GLM wrote both accounts in one row. 19 regions took 8 minutes on the bench machine (3 to 63 s each). Limits: the gap
finder's thresholds were set on these 20 pages, where it finds nothing else, and are untested on others; the table
prompt's sentence on dated entries was written after looking at accounting p. 455.

**The formulas gold still missed (65.a; V15, assembly `paddle-blocks-to-page1/8`, no model run of its own).** Of V14's
12 formulas not exact against gold, looked at one by one:

| what | formulas | pages | done |
|---|---|---|---|
| our form repair made money around math into math and dropped both `$` ("$5.91 × 10 = $59.10") | 3 | finance p. 457 | money kept: `\(\$5.91 \times 10 = \$59.10\)` |
| an equation number read as a power ("\$16,000^{16.2}"), which the judge had passed | 1 | finance p. 486 | an amount with thousands separators raised to a dotted power: the power is the label |
| one derivation cut into one region per line | 3 | finance p. 204 (twice), p. 343 | joined into one aligned block, as page/1 asks, its one label on the whole |
| prose lines the layout stage took for formulas | 3 | finance p. 457 | open: a second reader could read them as text |
| an equation number the reader left out (11.27) | 1 | finance p. 343 | open |
| a scoring artefact: two inline formulas where gold has one | 1 | carta p. 5 | none needed |

V15: **formulas 107 of 112** (V14: 100), clean against gold 9 of 14 (7), valid 20 of 20, tables 224 of 224, judge
**19 ok / 1 bad** (the four changed pages judged, all ok). Each rule was written for a fault gold showed on these pages;
none is tested on others.

**Code as code (66.a; V16, assembly `paddle-blocks-to-page1/9`).** The operator saw it on finance p. 446: the default
reader writes R's lines as `code` (kind `repl`, `console`), V13 wrote each line as a paragraph, its spacing collapsed.
The content was right, so the judge passed it, but a listing loses its lines and a Python listing its indentation.
PP-DocLayoutV3 has no code label: it calls some R lines `algorithm`, others `text`. Code is now told by that label, by a
console prompt at the start of a one-line region, or as a short output line right after code at its left edge; its lines
are kept, and the form repair leaves its dollars alone. Against the default reader's code on the 20 pages: **29 of 29
code lines as code, none extra**; only the two R pages changed, both judged ok. From here on the assembly is named by
its number (2, 5 to 9), each doing all the ones before it do; every stored reading of /2 to /8 was built again from its
stored answer, byte for byte the same.

**Which second reader reads a table best (65.b).** Six second readers, the same prompt, all 17 tables, against
publisher gold (the first reader, with its cell breaks mended: 224 of 224):

| second reader | cells exact | the journal (accounting p. 455) complete | seconds, 17 tables |
|---|---|---|---|
| Qwen3-VL-30B-A3B Q4 | 220 | yes (but tabs in its HTML, refused) | 52 |
| GLM-4.5V Q4 | 215 | no: the row of account 106 merged | 515 |
| GLM-4.5V Q4, the crop enlarged twice | 215 | no | 679 |
| GLM-4.5V Q4, thinking | 216 | no | 2,315 |
| Qwen3.8-27B Q8 | 216 | yes | 835 |
| **Qwen3.8-27B Q8, thinking** | **221** | **yes** | 2,313 |

None reads tables better than the first reader, which keeps them; a table a judge flags is read again by Qwen3.8 with
thinking (V17). With it accounting p. 455 passed: **V17, 20 of 20 pages ok**, formulas 107 of 112, cells 224 of 224,
20 valid. Thinking hurt GLM's transcriptions, yet helped Qwen3.8's tables: a setting is measured per reader and task.
One more finding for the judge's calibration: it called the first reader's journal "rows merged", where the default
reader's served journal has the same one-row form and was passed; the first reader's real faults there were omissions.

**The held-out set (the operator's word: "nimm ein paar neue schwere Leseseiten").** Every rule above was written on
the 20 pages it was measured on. So 20 new free pages were chosen by a fixed rule before any was read (the most formulas,
table cells, code lines and figures among pages whose served reading the judge passed; `reading/heldout_pages.json`):
tables of up to 988 cells, pages of up to 67 formulas, R and spreadsheet code, two-column papers. They have no publisher
gold, so a reading is measured against the served one with the gold score's own instruments (formulas by their KaTeX
tokens, cells by its row alignment, code lines, prose words); on the mini pilot that instrument gives V16 163 of 182
formulas, 391 of 419 cells, 29 of 29 code lines. On the held-out set:

| against the served reading | the pipeline alone (/5) | HO1: assembly /9, GLM on figures, gaps, unions |
|---|---|---|
| valid | 16 of 20 | **18** |
| formulas | 198 of 231 | 198 |
| table cells | 3,026 of 3,105 | 3,030 |
| code lines | 0 of 10 | 1 |
| judge | | **12 ok, 8 bad** |

What carried over: the cell breaks (two pages valid), the gap finder (2 found, both real: a boxed section number and a
spreadsheet line). What did not: the code rule (1 of 10 lines: the new pages hold spreadsheet formulas and an R console
the layout stage calls headings and formulas), and the formula rules gained nothing here. Of the 8 bad pages, 7 are the
first reader's errors (a slashed zero read as ∅, a column head read as a CJK character, "For example" as "or example")
and one is ours: GLM invented a figure's description.

**HO2: the judge's flagged regions read again, as on the mini pilot.** Every region a finding names on the 8 bad pages,
read by the reader chosen for its kind (formulas and prose by GLM-4.5V, tables by Qwen3.8 thinking; the invented
description dropped, being derived): 6 regions by GLM in 7 to 13 s, 5 tables by Qwen3.8 in 2.5 to 11.5 minutes. The 8
pages judged again: **HO2, 19 ok and 1 bad** (HO1: 12 and 8). The one left, finance p. 503, misses the text of a dialog
printed as a screenshot, which the default reader writes out and our chain only describes. Against the served readings
HO2 holds 199 of 231 formulas and 3,001 of 3,105 cells; Qwen3.8's re-read tables matched the served ones less well
while the judge passed it.

What the day shows, in short: the first reader alone passes about 12 pages in 20, on the pages the rules were written
on and on new ones alike; the deterministic repairs and the second readers for gaps, figures and flagged regions bring
both sets to 19 or 20. The loop that gets there needs a judge on every page first, which a local reader does not
replace: on these 40 pages the judge, not the reader, was the cost.

**The code rule's second version, and held-out set B (67.a, 29 Nov).** Set A, now spent, served as training: code told
by what it says, whatever the layout stage called it (a region every line of which calls a spreadsheet function, the
LaTeX a reader wrapped around it taken off; a short output line after code, centred under it as well; a heading only
where it holds no word, since a test caught a section title after code taken for output). Assembly /10, frozen in
f02556f; then set B was chosen by its own rule, 8 of its 20 pages for code (`reading/heldout_pages_b.json`):

| code lines against the served reading | /9 | /10 |
|---|---|---|
| mini pilot (the rule's first ground) | 29 of 29 | 29 of 29 |
| set A (training for /10) | 1 of 10 | 8 of 10 |
| **set B (held out for /10)** | 0 of 10 | **3 of 10** |

One more was found but misread by the first reader ("θ" for "0"). The misses on set B are mostly this book's print: a
space before the bracket ("=NPER (rate…"), a prompt without a space and wrapped (">plot(…"). A third version for those
would be fitted to set B, and the free corpus holds few code pages left to test it on. Set B elsewhere: valid 17 → 20 of
20 (the cell breaks), and the judge 14 ok, 6 bad at first; its 6 are the first reader's misreadings ("($15,000.00)" as
"(S15,000.00)", "9,367.7" as "9.367", IRR as "RVR").

The flagged regions read again (HB2) brought set B to **17 ok, 3 bad**. On the way a fault of ours showed: a derivation
joined from several regions (assembly /8) named only its first region, so a finding on its third line had the first
read again (finance p. 219). The joined block now names every region (`joined_regions` in the conversion notes, the
reading's text unchanged), and the flagged regions are read from there; with the other three lines read, p. 219 passed.
The three left: a printed "¿30%" read as "¡30%" by both readers (deep walk-forward p. 10, a paper font's own glyphs); a
note and a tooltip left out (finance p. 213, the first judge had not named them); an Excel sheet whose cell references
the second judge doubted on small print (finance p. 501).

| | first stage | after the flagged regions |
|---|---|---|
| mini pilot (the rules' ground) | 12 ok of 20 (V2) | **20** (V17) |
| set A (held out, 28 Nov) | 12 | **19** |
| set B (held out, 29 Nov) | 14 | **17** |

**The code review (56.a, 30 Nov).** An independent review (an agent given the code and the project's frame, not our
conclusions) found 17 faults; each was checked against the code and the data before it was acted on:

- **The bookkeeping (F1):** a variant whose answer equals an earlier one's shares that reading's key, stored once under
  the earlier cell's label, so selected by label V7 and V9 held 3 of their 20 pages, V10 none. The key stays what was
  asked and answered; a cell's readings are now recorded as it imports them (`test_cell_readings`, append-only), and
  the export names every cell that produced a reading. Every figure reported here came from the runs' folders and from
  text identity, so none moved.
- **The instrument (F6):** `against_served.py` paired tables in order and counted code lines as a set. Paired by best
  fit, as the gold score does, the cells against the served readings rise (set A 3,026, 3,030 and 3,001 of 3,105; set
  B 1,485, 1,489 and 1,435 of 1,517); formulas and code lines are unchanged, and so is the finding that a flagged table
  read again matches the served one less well.
- **The converter (F3, F4, F5, F9, F11 to F13, F16):** each a case none of the stored readings holds: two numbered lines
  joined into one formula, a dollar pair across a sentence or a table cell, a derivation's line "= E(R_p) − R_f" taken
  for a spreadsheet formula with its number lost, a second reader's answer dropped where the first read nothing, a power
  below 1 taken for an equation number, `\&` in code, cell breaks inside `$…$`, a number bound across columns. Mended
  as **assembly /11**, so /5 to /10 keep their stored behaviour; a test now builds every stored reading again from its
  stored answer and compares it byte for byte (F17). A first version of the dollar rule took `<` in "0 ≤ f < 1" for a
  table cell's edge; the comparison of /10 with /11 on all 60 pages caught it before anything was stored.
- **The run scripts (F8, F14, F15):** overlapping regions are joined by connected component, a finding the code voided
  triggers no re-read, and an endless loop over two boxes of no height is gone. The report compares the mini pilot's
  cells only (F2). Not taken: reading only "counting" verdicts (the session judge's verdicts on test readings are kept
  out of what is served by design, and they are the measurement here).
- **Two limits stated, not mended:** a held-out page may stand next to a page a rule was written on (set B's finance
  p. 436 and 439 beside set A's p. 438; F7); the next set leaves out three pages either side of every page used before.
  A stage's seconds in a chain's results are the first reader's alone (F10); the second readers' stand in their own
  files and in the group documents.

**Can the free check stand in for the judge? (68.d, 30 Nov).** The loop above needs the judge on every page, and the judge
is the cost. Stage 2 checks a reading against the PDF's text layer by code, at no cost. Run on the 60 first-stage pages
(the mini pilot's V9, set A's HO1, set B's HB1) beside the judge's stored verdicts:

| | pages |
|---|---|
| the judge's bad pages | 18 of 60 |
| of them stage 2 calls suspicious | 9 (and 2 more are invalid, so judged anyway) |
| of those, stage 2 names the very block the judge named | 7 |
| ok pages stage 2 calls suspicious | 8 of 42 |
| pages holding a block stage 2 cannot check (a formula drawn as paths, a table, a figure), which go to the judge (83.a) | 57 of 58 valid |

Stage 2 finds the misread words ("or example", "platykuric", a column head's CJK character) and usually names their
block, so it can send a block to the second reader without the judge. It cannot see the faults that stand in what it
cannot check (a journal's rows, a slashed zero inside a formula, an order). On these pages, chosen for their structure,
the rule "judge what stage 2 cannot check" would send nearly every page to the judge; the corpus as a whole holds far
more plain prose.

**A second witness, and stage 2 as the trigger (69.a, 30 Nov; group `second-witness-2026-11-30`).** E1: Qwen3-VL reads
every formula, table and uncheckable prose region again, independently; where it agrees with the first reader, the block
counts as confirmed. It confirms 107 of 113 formulas, 69 of 110 paragraphs with inline math, 12 of 48 tables, and never
a block the judge named on a bad page; the pages a judge would see fall from 59 to 51 of 60 with no bad page left
unjudged. Carried over to the free corpus's mix of blocks, the judge's share would fall from 72 % to about 63 %, and to
about 40 % if tables, drawn text and inline math were confirmed far more often (tables are the corpus's largest kind of
uncheckable block). E2: the prose regions stage 2 called suspect, read again with no judge before it, mended a misread
word on one bad page; on two pages stage 2 was clean afterwards while the judge still found a fault it cannot see (a
caption's binding, a font's own glyph), so a clean stage 2 after a re-read is no certificate. Why the two readers' tables
differ (70.a): mostly not form. Of the tables not confirmed, 11 hold the same characters cut into other cells (a
T-account's stacked entries in one cell or in several), 25 differ in content (on spreadsheet screenshots the witness
leaves out the printed column letters and row numbers; and real misreadings by one reader), and only 4 differ in math
notation or spacing alone, which the measure now accepts; the estimate stays at about 63 %. Told to keep a
spreadsheet's printed frame (70.c), the witness agrees on the spreadsheets and its remaining disagreements turn into
real misreadings, some of them the first reader's that the judge had named; taking the witness's finer cutting of
T-accounts (70.d) made one page of five worse, since a stacked amount's side and line are content; Qwen3.8 thinking as
the table witness (70.b) confirmed 19 table cases against 16 in 5.5 hours against 10 minutes, and the corpus estimate
stays at about 63 %. The tables differ for real reasons. The group document holds
the tables: [docs/experiments/second-witness-2026-11-30.md](experiments/second-witness-2026-11-30.md).

**Paragraphs as printed, held-out set C, and a judge of one table (71.a to 74.a, 1 Dec; group `heldout-c-2026-12-01`).**
Why the witness disagreed on drawn text (71.a): mostly the measure, which compared one reading's raw LaTeX and escaped
"\$" with the other's plain text. Read on both sides as printed (escapes undone, a formula as the words its rendered
tokens make), 14 of 17 blocks of drawn text agree word for word, and paragraphs with inline math agree far more often
too. Two safety rules came with it, each found by a case: the words must agree exactly (at 0.98 a changed number would
pass), and so must the math symbols in order (the words alone hid "↓30%" against "≥30%", a block the judge had named).
On the 60 pages the judge then sees 48, but one bad page is left unjudged: finance p. 445, whose fault is the order of two
blocks, which neither stage 2 nor a witness of single blocks can see. Held-out set C (73.a), 20 harder pages chosen
before any was read (half of them OpenStax Accounting's tables and drawn text), every page judged: the judge would see
16 of 20 (80 %) with no bad page left unjudged, inside the criterion written before the run (at most about 85 %, none
missed); the paragraph measure was refined while this set's disagreements were read, so for it set C is not fully held
out. On the free corpus's mix the judge's share would fall from 72 % to about 60 %. The witness read set C's tables with
the stacked-entries convention (74.a: entries printed one below another in one ruled cell stay one cell, one per line,
as the default reader writes them; `witness/table-3`). A judge of one table (72.a, `judge-table/1`, a prototype: the
table cut from the page by the layout model's box, its transcription and a grid that names each cell) passed its gate:
49 of 49 planted errors caught with their place named, 0 of 29 clean tables flagged. On set C's 49 first-stage tables it
agreed with the page judge 46 times and found nothing the page judge missed; the three it missed are the page's
structure (a table out of order, a title bar split off outside the crop, two printed tables merged into one grid, which
its instructions do not name). It costs about 4 thousand agent tokens a table against about 14 thousand a page, so its
gain is cost, not quality, and only beside a check of the page's bindings. `judge-table/2` (76.b, 5 Dec) adds one line:
two printed tables written as one, or one written as two, is a structure error however the cells are filled. It holds
the same gate (49 of 49, 0 of 29) and on set C agrees with the page judge on 47 of the 49 tables, the merged trial
balance now caught; the two left are a table's place in the page's order and a title bar outside the layout model's box,
which a judge of one table cannot see. The page judge's prototype for 74.a (`judge/5`: `judge/1` and the sentence that
stacked entries in one cell are the convention; 77.a) did not pass its gate in the session: 44 of 48 planted errors, 1 of
8 clean pages flagged, where `judge/1`'s own session run had 46 of 49 and 0 of 8. A control run of `judge/1` on the same
set scored the same (46 of 49, 0 of 8) and differed from its first run on 2 of 57 pages, the judge's own noise; `judge/5`
differs from both runs on 3 more (two word swaps called minor, a clean table page flagged for its title). Its sentence
changes the judge beyond its aim, and its aim barely exists: across both knowledge bases' stored verdicts, three findings
call a table's rows merged where stacked entries could be meant. It stays a prototype and is not made active; the
convention lives in the readers' and the table judge's prompts.

**An EPUB's images read locally (83.a, step 2, 5 Dec).** An EPUB holds its formulas, charts and drawn tables as images,
which the search only marks as an image. One licensed EPUB rich in formulas was read on the bench machine: Qwen3-VL
sorted every image by kind (`epub-image/kind-1`; nearly all of them formulas) and read each by its kind, a formula to
LaTeX (a small one enlarged to 120 pixels first), a chart or diagram to a description, a drawn table to HTML; 99 % of
the formula readings render. GLM-4.5V read a seeded sample of the formulas again as a witness, and a judge of one formula
(`judge-formula/1`, a prototype: the image beside the reading rendered) read 90 of them. The witness first seemed to
disagree on half the formulas, until its answers that did not render turned out to be narration with the LaTeX after the
last colon; read so, the two agree on 87 %. Of the judged formulas the two agreed on, 1 in 82 was wrong (a capital
subscript both read small); of those they differed on, 3 of 8. About 94 % of the readings are right, and a judge reading
only the disagreements finds three faults of four. The whole book took about 85 minutes of the machine and nothing else.
Its readings are not served yet. The group document stays with the licensed working data.

**→ now (the same evening): measured against the publisher's own formulas.** The book keeps each formula image's MathML
in a comment beside it, which the EPUB review found, so every reading can be held to the formula itself by KaTeX's
canonical tokens, phase 1's instrument. The first reader set 86.9 % of the formulas exactly, not the 94 % estimated
from 90 judged ones. Where the two readers agree, 97.7 % are exact; where they differ, 46 %. The judge never failed a
right reading and passed a third of the wrong ones it saw. Most faults are the one the judge named, a capital subscript
read small. That book's formulas are now served from its MathML instead (phase 3, the EPUB route's `LOADER_VERSION` 5),
so its readings stay for its charts, and the rule of agreement and judge for books that ship no MathML.

**A second book's formula images, served where two readers agree (3.a, the operator, 5 Dec).** A book with no MathML had
its 393 images read the same way: Qwen3-VL sorted them (314 formulas, the rest tables and charts) and read each formula
in 9 minutes; GLM-4.5V read every formula again as the witness, about 18 s each, two hours in all. Here the two agree
on only 53 % (166 of 314), against 87 % on the first book: its formulas are long displayed ones, several lines, with
accents a reader can take for one another (σ̃, σ̄, σ̂), and each image carries its formula's name, which one reader writes
as text and the other leaves out (set aside when comparing, it mends 17 of the 164 disagreements). The 166 confirmed
formulas are served in place of their images (the EPUB route's loader 8, phase 3). The formula judge (`judge-formula/1`,
five Sonnet agents in the session, 13.a) then saw the 147 the readers read differently: 73 right, 66 wrong, 8 it could
not tell (an accent cut off at the image's edge). The 73 are served too, 239 formulas in all; the 74 others stay images,
and so do the tables and charts. Where two local readers disagree, the first reading is wrong about half the time.

**Stage 2 sees an order of blocks (75.a, 5 Dec).** Finance p. 445's fault came from assembly /6, which kept the layout
model's order of regions; /7 on sorts by position, so the reading is mended, but nothing short of the judge looked at an
order of blocks. Stage 2 already knows where each block's words stand in the PDF's text layer, so it now flags two
consecutive blocks of the main text whose words stand the other way round in the same column (`block_order`, a suspect).
Floats are left out, and so are headings, whose words a running head repeats: a first version without that rule flagged
38 of the free corpus's 1,766 served pages, 30 of them a heading matched to the page's top line. As built, it flags 2
served pages (both passed by the judge: a phrase the page repeats) and 3 of the 80 test pages: finance p. 445, accounting
p. 767 (a numbered list read "2." before "1.", which the judge had passed), and one repeated phrase. With it the second
witness's rule judges 49 of the 60 earlier pages and leaves no bad page unjudged. Documents:
[docs/experiments/heldout-c-2026-12-01.md](experiments/heldout-c-2026-12-01.md), and 71.a in the second witness's.

**One free work read whole (pilot 7.a, 5 Dec; group `pilot-eu565-2026-12-05`).** Set C's chain read all 83 pages of an
EU regulation no held-out set drew on (legal text, lists, five table pages, no formula) in 22 minutes of the machine,
every page judged, and was measured against the work's served API readings, the criterion and a seeded ten-page sample
written before any result. All 83 readings are valid; the judge calls 11 bad, single words changed or a label misread,
where the API readings have 1 bad on the 59 pages both sides were judged on. The witness rule sends 44 pages (53 %) to the
judge and misses no bad page, and every bad page was already among stage 2's 39 suspects: on a born-digital work the
text layer is the net. Three of the criterion's four counts hold; the fourth, at most the API's bad pages plus three,
does not. The ten-page sample held one bad page and would have let the work go, while the whole work has 13 %: ten pages
cannot tell 2 % from 40 %. Document: [docs/experiments/pilot-eu565-2026-12-05.md](experiments/pilot-eu565-2026-12-05.md).
**→ now (16.a, 19.a):** judged on all 83 pages, the API readings have 1 bad page. The chain's faults on this born-digital
work are single words, so assembly /12 takes a prose block's words from the text layer where at most 3 differ (the reader
stays image-only, structure stays its own; `prose_from_layer`): 4 bad pages remain (two footnotes written as `other`, two
table pages), no good page turned bad, and the witness rule judges 46 %. Assembly /13 (20.a) also takes the layer's
words for footnotes written as `other` and, one word for one inside a cell, for table cells (never a number, the grid
or the order): no bad page is left of 83, against the API readings' one, and the rule judges 40 %.

**A licensed book read whole (18.a, 5–6 Dec).** The same chain with /13 read every page of a licensed born-digital book of
formulas and prose: 99 % valid; the witness rule sends 61 % to the judge; and of the rule's pages judged before the plan
ended (half of them, in a seeded order) 22 % are bad, more than half of them formula pages, which /13 never touches. The
criterion written before the run fails: a seeded control of the pages the rule leaves held a bad page (one in twenty).
Its cause is new: the book's text layer loses accented letters; /12 copied the shortened word over the model's right one;
and stage 2, checking against the same layer, saw nothing. Pages not judged are reported as not judged.
**→ now (1.a, 6 Dec):** assembly /14 takes no layer word that lacks a letter outside ASCII the reader's word has
(`prose_from_layer.loses_a_letter`, in prose and in a table's cells; /12 and /13 unchanged). On this book it changes one
page in forty, and the judge passes all of them: every bad page of this kind, the control's one included, and pages the
rule had left unjudged where /13 had taken such a word. The control now holds no bad page, and 20 % of the judged rule
pages are bad, mostly formulas and inline math, then tables and contents pages, which no text layer mends. The guard was
built after the measurement, from its own failure, so this second result is not the pre-registered one.
**What a local reading serves (21.b, the operator, 6 Dec):** a page no pipeline reading stands for serves its local reading
only where the judge passed the page's latest valid reading, or a reading of the same page with byte-identical text
(`reading_cells.SERVES_WHEN_JUDGED`, `reading_export.judged_lab_pages`); every other page keeps its text layer, and an API
reading always comes first. The route says it ("vision reading, local (…): read on the local machine, served because the
judge passed it"), a noted route. On this book that is about a third of its pages. With a fifth of the judged rule pages
bad, a page no judge saw is not served, and the rule's pages left unjudged stay on the text layer.
**→ now (29.a, the operator, 6 Dec):** and only where the glyph witness (26.a, below) saw that very text and marked no
block in it; a page whose text runs sideways, which it cannot see, stands on the judge alone, and a text it never saw
keeps the text layer as a marked one does. The export carries its word on every reading of such a cell
(`glyph_witness`: clean, marked with the blocks, turned, or not witnessed). It took back about one in fifteen of the
pages the judge had passed, each holding a fault the judge missed.
**→ now (31.a, 32.a, the operator, 6 Dec): assembly /15** also mends the text words of a prose block that holds inline
math, which /14 kept whole: the math is blanked for the comparison and never touched, only one word is taken for one,
and a change repeated in a block counts once. Its first form, assembled over the book before anything was stored, would
have changed about a quarter of the pages, and nineteen of twenty of its changes were wrong: a footnote's mark or a
formula's index is printed raised in the text's own font without a space, and a text layer cuts words at spaces only, so
the mark sticks to its word. Beside math a pair is now taken only where its letters differ and its first letter agrees
as printed. It changes one page in fifty; the glyph witness marks about a ninth fewer blocks and no block newly; the
judge passes three in four of the changed pages, and five more pages serve their local reading. Half of the faults it
mends are a printed misspelling the local reader had set right (33.a): its instructions cannot say "as printed", since it
takes only its vendor's task prompt, so the layer says it on born-digital pages.

**Can a formula be cut out of its page? (22.a, 6 Dec)** The judge's bad pages are mostly formulas, so the next step would
read a formula again from its own crop; that only works if the layout model's boxes hold their formulas. Measured with no
model against the born-digital text layer, whose math fonts say where every sign stands
(`conversion/measurement/formula_boxes.py`): on the licensed book read whole, 96 % of the formula boxes enclose their
formula cleanly; 2 % leave a sign outside, most by touching the box's edge; under 1 % hold two numbered formulas; 2 % hold
prose, mostly a payoff table the layout model took for a formula; and about one display formula in forty has no box of its
own, written into a paragraph. The crops are good enough to read a formula again by itself. The measure was refined four
times by looking at its worst pages before this result, each time against a false alarm, never against a fault: a large
bracket's font box reaching a line above its ink, a year in a reference taken for an equation's number, a sentence's
inline fraction taken for a display formula, and a reference "(10.12)" at a line's end.

**A glyph witness per block (26.a, the operator, 6 Dec).** Stage 2 aligns a reading with the text layer in order, and so
leaves every formula body unverified: a fraction, a subscript or a matrix stands in the layer in another order than in
LaTeX. Found on a payoff table the layout model took for a formula: the reader wrote it as an array and lost the last
entry of three rows, and only a judge would have seen it. The witness counts without order
(`conversion/measurement/glyph_witness.py`): per block, the letters, digits and accents the layer prints inside its box
against those of the block's text, inline math and formula as KaTeX renders them; a glyph printed more often than read
is a deficit, the block's mark. Measured on the licensed book read whole, against the page judge's verdicts on the very
texts, the pages whose text runs sideways set aside (3 %): it marks 77 % of the pages the judge calls bad, and the rest
are what it does not count by design (a punctuation mark changed, a letter or a page number added: a surplus, which a
layer's own losses make too noisy to mark). Every page it marks was looked at: of the marked pages the judge passed, all
but one hold a real fault the judge missed (a zero read as the letter O, a dropped "s", a printed typo silently
corrected, a number left out), the last a glyph the eye cannot tell (l or I); of the marked pages no judge has seen,
most are real faults, a few unclear; no clear false alarm is left. Four refinements came before this result, each
against a false alarm found by looking: small capitals in running heads, TeX's dotless i under an accent, a math-italic
font whose Greek capitals the layer names as digits, and an accent raised over a line's first letter, counted in the
block above until an accent was given the letter it stands over. It runs over a whole book in under half a minute.

**A work's free facts, before any local read (14.a, 5 Dec).** The pilot round's first step (12.a) counts what a PDF's
own objects say about how its pages must be read, per work, with no model (`conversion/reading/work_facts.py`, kept
by the file's name, time and size; the shelf gives each PDF's row its `facts`): pages a `/Rotate` turns, scans (a page
that is one image of itself) with and without a text layer, pages whose text layer is empty, pages with formula signs
(math lines or drawn glyphs, as the free rules count them) and pages with drawn charts or ruled tables. Over both bases'
PDFs, about one page in seven is a scan, some whole books are scans without any text layer, so for them a local read is
the only own route to their words, and under one page in a hundred carries a `/Rotate`. The table finders, the slowest
of the free rules, are left out: a ruled table counts as a drawn cluster.

The night's settings are reproducible: the same server settings gave every answer byte for byte again. Any change to
the server's numerics changes some answers, so it belongs in the parameter set. A loop stop must allow a table's
honestly repeated rows (that page prints fifteen equal coupons); four repeats is a test, not a setting.

Not yet: the group's document.

**The verdict** (the operator, 28 Nov 2026): none of the four is strong enough for the pipeline; the bake-off is parked
until stronger local readers exist. The bench machine keeps its other uses (embeddings, small models, the IDE's
benchmarks), and the 80 test readings stay in the Lab as the record of this measurement. **→ now (28 Nov, the same
day):** the verdict rests on an unfair measurement for PaddleOCR-VL and GLM-OCR (above); whether they are measured again
in their own pipelines is open with the operator.
