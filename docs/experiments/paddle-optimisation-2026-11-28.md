# PaddleOCR-VL optimised (28–29 Nov 2026)

Group `paddle-optimisation-2026-11-28` (V3 to V17 on the mini pilot's 20 pages). Starting from the pipeline (group
`paddle-pipeline-2026-11-28`), each variant changes one thing: the reader's settings, the assembly (numbered /5 to /10,
each doing all the ones before it do), or a second reader on chosen regions. Chapter: [phase 4](../phase_04_local_readers.md).

## Comparison

Publisher gold on 14 pages; the judge on all 20 (a page's text the judge has seen keeps its verdict; every new text was
judged).

| variant | what changed | formulas of 112 | cells of 224 | valid | judge ok / bad |
|---|---|---|---|---|---|
| V3, V4 | formula crops larger; a repetition penalty | 89 | 221 | | |
| V5 | the form repaired in the assembly (/5) | 100 | 221 | 19 | |
| V7 | Qwen3-VL reads the formulas a judge flagged again | 101 | 221 | 19 | 15 / 5 |
| V8 | GLM-4.5V instead, thinking | 100 | 221 | 19 | 14 / 6 |
| **V9** | **GLM-4.5V without thinking** | 100 | 221 | 19 | **16 / 4** |
| V10 | GLM-4.5V thinking, 4,096 tokens | 100 | 221 | 19 | 15 / 5 |
| V11, V12 | Qwen3.8-27B Q8, without and with thinking | 100 | 221 | 19 | 15 / 5 |
| V13 | the layout stage's faults mended (/7): order, gaps, overlapping regions, cell breaks | 100 | **224** | **20** | 19 / 1 |
| V14 | and the flagged table read again by GLM-4.5V | 100 | 224 | 20 | 19 / 1 |
| V15 | the formulas' form mended as gold showed it (/8) | **107** | 224 | 20 | 19 / 1 |
| V16 | code written as code (/9) | 107 | 224 | 20 | 19 / 1 |
| **V17** | **the flagged table read by Qwen3.8-27B thinking** | **107** | **224** | **20** | **20 / 0** |

Second readers on all 17 tables (65.b), against the first reader's 224: Qwen3-VL 220, GLM-4.5V 215 (thinking 216,
the crop enlarged 215), Qwen3.8 216, Qwen3.8 thinking 221. None reads tables better than the first reader; Qwen3.8
thinking reads a flagged one best.

## Performance

| step | where | time |
|---|---|---|
| the pipeline, 20 pages | GPU, 2.6 GiB | 197 s |
| Qwen3-VL-30B-A3B, a region | GPU | 0–2 s, about 100 tokens a second |
| GLM-4.5V Q4 without thinking, a region | experts of 38 layers in the CPU's memory, up to 43 GB | 3–17 s (tables 15–63 s), 6–10 tokens a second |
| GLM-4.5V thinking, a region | the same | 23–200 s (tables up to 586 s) |
| Qwen3.8-27B Q8, a region | 52 of 65 layers on the GPU | 6–44 s; thinking 23–506 s (tables up to 492 s) |

## Course

Iteration 1 (settings) gained nothing. Iteration 2 mended the form; its first version paired dollar signs wrongly and
was replaced by /5 and /6. Iteration 3 sent regions to a second reader; formulas KaTeX could not render were a useless
trigger (all rendered), the judge's findings a good one. Six levers were tested for feasibility (parallel slots and a
smaller cache change answers; a smaller crop costs nothing; a loop stop works; vLLM needs Docker). GLM-4.5V without
thinking became the second reader. Iteration 4 looked at the four pages left on the page image and found the layout
stage's own faults; 65.a looked at every formula gold still missed (three of them our own repair's); 66.a followed the
operator's look at an R page. Every rule was written on these 20 pages; how far they carry is measured on held-out sets
(groups `heldout-2026-11-28`, `heldout-b-2026-11-29`).

## Models and settings

| stage | model | settings |
|---|---|---|
| layout and first reading | PP-DocLayoutV3, PaddleOCR-VL-1.6 | the vendor's defaults, transformers on the GPU |
| figures, flagged formulas and prose, gaps, overlapping regions | GLM-4.5V Q4_K_M (llama.cpp 9fa7a33) | `--n-cpu-moe 38 --load-mode none -t 20 -c 16384 --reasoning off`, temperature 0 |
| a flagged table | Qwen3.8-27B Q8_0 | `-ngl 52 -c 16384 --reasoning on`, 8,192 tokens |
| assembly | `paddle-blocks-to-page1/5` to `/10` | |

The prompts are registered as prototypes (`glm45v-second/figure-1`, `formula-1`, `text-1`, `table-1`,
`qwen38-second/table-1`); the parameter sets `paddleocr-vl-pipeline/3` to `/8`, `paddleocr-vl-qwen/9` and `/10`,
`paddleocr-vl-glm45v/1` to `/9`, `paddleocr-vl-qwen38/1` and `/2`.
