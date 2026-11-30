# PaddleOCR-VL in its own pipeline (28 Nov 2026)

Group `paddle-pipeline-2026-11-28` (40 test readings). PaddleOCR-VL-1.6 measured again, fairly (decision 51): in its
vendor's pipeline, where a layout model (PP-DocLayoutV3) cuts the page into labelled regions and the VLM reads each with
its own task prompt. Our assembly turns the regions into `page/1` with real boxes. Chapter: [phase 4](../phase_04_local_readers.md).

## Comparison

The mini pilot's 20 pages; publisher gold on 14; the judge on all 20.

| | the night (whole page, "OCR:") | the pipeline, converter /1 | the pipeline, converter /2 | default reader |
|---|---|---|---|---|
| formulas exact, of 112 | 69 | 86 | 91 (99 with the form repaired) | 112 |
| table cells exact, of 224 | 21 | 221 | 221 | 221 |
| prose similarity, median | 0.85 | 0.99 | 0.99 | 1.00 |
| valid as answered | 15 | 12 | 12 (18 repaired) | 20 |
| judge: ok / bad | 11 / 8 | 12 / 8 | 13 / 7 | 17 / 0 |

Converter /1 bound equation numbers to formulas by row overlap alone and gave carta-conversano p. 5 the wrong numbers;
/2 binds a number to the formula before it in reading order, as the vendor does. The two changed pages passed.

## Performance

20 pages in 197 s on the GPU, 8.5 s a page (4.5–18.2), the GPU's peak 2.6 GiB: the layout and every region read through
transformers. Against the night's 634 s, the pipeline is three times faster and reads each region at full resolution.

## Course

An independent review of the plan first (an agent given the code and the vendor's sources): the vendor ships the pipeline
without PaddlePaddle on the GPU; the pipeline strips every `$` from a block with math before it writes its own Markdown;
the night had shown the page at 868×1120. So each region's raw model output is caught before that step, and tables are
made HTML by the vendor's own converter from their raw answer. On the machine: Python 3.13 through uv, OpenCV's headless
build. The converter was frozen before scoring; the judge's verdict on carta p. 5 found its one fault.

## Models and settings

| stage | model | parameter set |
|---|---|---|
| layout | PP-DocLayoutV3 | as `paddleocr-vl-pipeline/1` |
| read each region | PaddleOCR-VL-1.6 (transformers, the vendor's defaults) | `paddleocr-vl-pipeline/1`, `/2` |
| assemble | `paddle-blocks-to-page1/1`, `/2` | |
