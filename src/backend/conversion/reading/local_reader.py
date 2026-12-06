"""Test readings by local models (#17): what a model on the bench machine read of free pages, imported into the reading
store under the test cells. Nothing is bought, and nothing imported is ever chosen, checked or served: it stands in the Lab.

A run folder under `_work/free/local_readers/<run>/` holds `gold/` (each page image as the pipeline renders it, the page/1
system prompt, each page's user turn, `manifest.json`), `results/<model>/` (one answer per page and `results.jsonl` with the
seconds, tokens and GPU memory of each), `logs/` and `scripts/`. Each answer becomes one reading:

- Qwen3-VL answered in page/1. Its boxes lie on its own 0-1000 scale, mostly: a box wholly on that scale is rescaled to the
  image's pixels, any other is kept as written, and the record counts both (the night of 26 Nov: 5 of 20 pages held a box in
  pixels, mostly the footer). A box under 1000 that was meant as pixels cannot be told apart; a box is the model's claim.
- The document models answered in Markdown. `markdown_page` turns it into page/1 blocks by code (`CONVERTER`): display
  formulas, HTML and pipe tables, headings, paragraphs, each with a box over the whole page since these models give none,
  and front matter the converter fills. The record names both. Dollar signs stay text: on a finance page `$` is money.

The model's own answer is kept as an input of the store, its sha256 in the record; the reading's text is the page/1 file.
A reading's key covers the image, the prompts, the parameters, the model's answer and the converter, so an import run twice
stores nothing new, and a changed converter stores new readings beside the old ones.

    python -m backend.conversion.reading.local_reader import --run night_2026-11-26

Why own code: docling-core reads Markdown into its document model, but that model is not the page/1 contract, and its
round trip into page/1 would be the same conversion with one more dependency in between (checked 27 Nov: the mini pilot's
readings are page/1 files, which no maintained library writes).
"""

import argparse
import json
import re
import sys
from collections import Counter
from html import escape
from pathlib import Path

from backend.configuration import data_paths
from backend.conversion.reading import parameter_sets, prose_from_layer, reader_requests, reading_cells, vision_batches
from backend.conversion.store import pipeline_db
from backend.conversion.store.reading_store import open_store

RUNS = data_paths.FREE_WORKING / 'local_readers'
RUNS_BY_BASE = {'free': RUNS, 'licensed': data_paths.LICENSED_WORKING / 'local_readers'}  # 18.a: a licensed run stays there
MIRROR = 'free'  # the mini pilot's pages are free; a test reading of a licensed page needs its own decision
PROVIDER = 'local'
DEVIATION = 'a test reading by a local model, never served'
CONVERTER = 'markdown-to-page1/1'
QWEN_SCALE = 1000
# What each model of a run was, by its results folder: its test cell, how it was asked, and the shape of its answer. The
# document models' prompts are their vendors' task prompts, as their model cards give them; MinerU's two-step extraction
# asks with the package's own prompts, which were not copied off the bench machine, so its prompt is None.
MODELS = {
    'qwen3-vl-30b-a3b-q4km': {'cell': 'LAB-QWEN3VL-MP', 'adapter': 'llama.cpp server', 'answer': 'page1', 'prompt': None,
                              'parameter_set': 'qwen3vl-llamacpp/1'},
    'paddleocr-vl-1.6': {'cell': 'LAB-PADDLE-MP', 'adapter': 'transformers', 'answer': 'markdown', 'prompt': 'OCR:',
                         'parameter_set': 'paddleocr-vl-page/1'},
    'mineru2.5-pro-2605': {'cell': 'LAB-MINERU-MP', 'adapter': 'mineru-vl-utils on transformers', 'answer': 'markdown',
                           'prompt': None, 'parameter_set': 'mineru-two-step/1'},
    'glm-ocr': {'cell': 'LAB-GLMOCR-MP', 'adapter': 'transformers', 'answer': 'markdown', 'prompt': 'Text Recognition:',
                'parameter_set': 'glm-ocr-page/1'},
    # decision 51: the vendor's pipeline; its answer is the blocks with their raw model output (`blocks_page`)
    'paddleocr-vl-pipeline': {'cell': 'LAB-PADDLE-PIPE-MP', 'adapter': 'PaddleOCR 3.7 pipeline v1.6 (transformers)',
                              'answer': 'blocks', 'prompt': None, 'parameter_set': 'paddleocr-vl-pipeline/2'},
    # decision 61.a: the optimisation's variants of the reader's settings (iteration 1)
    'paddleocr-vl-v3': {'cell': 'LAB-PADDLE-V3-MP', 'adapter': 'PaddleOCR 3.7 pipeline v1.6 (transformers)',
                        'answer': 'blocks', 'prompt': None, 'parameter_set': 'paddleocr-vl-pipeline/3'},
    'paddleocr-vl-v4': {'cell': 'LAB-PADDLE-V4-MP', 'adapter': 'PaddleOCR 3.7 pipeline v1.6 (transformers)',
                        'answer': 'blocks', 'prompt': None, 'parameter_set': 'paddleocr-vl-pipeline/4'},
    # iteration 2: the vendor's defaults (iteration 1 gained nothing), the form repaired in the assembly
    'paddleocr-vl-v5': {'cell': 'LAB-PADDLE-V5-MP', 'adapter': 'PaddleOCR 3.7 pipeline v1.6 (transformers)',
                        'answer': 'blocks', 'prompt': None, 'parameter_set': 'paddleocr-vl-pipeline/8',
                        'folder': 'paddleocr-vl-pipeline', 'assembly': 5},
    # iteration 3: Qwen3-VL as a second stage on V5: figures described (V6), and formulas a judge flagged read again (V7)
    'paddleocr-vl-v6': {'cell': 'LAB-PADDLE-V6-MP', 'adapter': 'PaddleOCR 3.7 pipeline v1.6, then Qwen3-VL (llama.cpp)',
                        'answer': 'blocks', 'prompt': None, 'parameter_set': 'paddleocr-vl-qwen/9',
                        'assembly': 6},
    'paddleocr-vl-v7': {'cell': 'LAB-PADDLE-V7-MP', 'adapter': 'PaddleOCR 3.7 pipeline v1.6, then Qwen3-VL (llama.cpp)',
                        'answer': 'blocks', 'prompt': None, 'parameter_set': 'paddleocr-vl-qwen/10',
                        'assembly': 6},
    # lever 6 (28 Nov): GLM-4.5V in Qwen's place as the second stage, on the same regions with the same prompts
    'paddleocr-vl-v8': {'cell': 'LAB-PADDLE-V8-MP', 'adapter': 'PaddleOCR 3.7 pipeline v1.6, then GLM-4.5V (llama.cpp)',
                        'answer': 'blocks', 'prompt': None, 'parameter_set': 'paddleocr-vl-glm45v/1',
                        'assembly': 6},
    # the second stage's next iterations (28 Nov evening): GLM-4.5V without thinking (V9) and with thinking and a larger
    # budget (V10); Qwen3.8-27B in 8 bit without thinking (V11) and with it (V12)
    **{f'paddleocr-vl-v{number}': {'cell': f'LAB-PADDLE-V{number}-MP', 'answer': 'blocks', 'prompt': None,
                                   'adapter': f'PaddleOCR 3.7 pipeline v1.6, then {reader} (llama.cpp)',
                                   'parameter_set': version, 'assembly': 6}
       for number, reader, version in ((9, 'GLM-4.5V', 'paddleocr-vl-glm45v/2'), (10, 'GLM-4.5V', 'paddleocr-vl-glm45v/3'),
                                       (11, 'Qwen3.8-27B', 'paddleocr-vl-qwen38/1'), (12, 'Qwen3.8-27B', 'paddleocr-vl-qwen38/2'))},
    # iteration 4 (28 Nov): V9 with the layout stage's faults mended (`laid_out`): its order, a line no region covered and
    # two regions over the same lines read by GLM-4.5V (V13); and every table read again by it as HTML (V14)
    **{f'paddleocr-vl-v{number}': {'cell': f'LAB-PADDLE-V{number}-MP', 'answer': 'blocks', 'prompt': None,
                                   'adapter': 'PaddleOCR 3.7 pipeline v1.6, then GLM-4.5V (llama.cpp)',
                                   'parameter_set': version, 'assembly': 7}
       for number, version in ((13, 'paddleocr-vl-glm45v/4'), (14, 'paddleocr-vl-glm45v/5'))},
    # 65.a (28 Nov): V14's blocks with the formulas' form mended as gold showed it (assembly /8)
    'paddleocr-vl-v15': {'cell': 'LAB-PADDLE-V15-MP', 'answer': 'blocks', 'prompt': None, 'folder': 'paddleocr-vl-v14',
                         'adapter': 'PaddleOCR 3.7 pipeline v1.6, then GLM-4.5V (llama.cpp)',
                         'parameter_set': 'paddleocr-vl-glm45v/6', 'assembly': 8},
    # 66.a (28 Nov): V15 with code written as code: an `algorithm` region, a line after a console prompt, and the short
    # output lines after code (assembly /9)
    'paddleocr-vl-v16': {'cell': 'LAB-PADDLE-V16-MP', 'answer': 'blocks', 'prompt': None, 'folder': 'paddleocr-vl-v14',
                         'adapter': 'PaddleOCR 3.7 pipeline v1.6, then GLM-4.5V (llama.cpp)',
                         'parameter_set': 'paddleocr-vl-glm45v/7', 'assembly': 9},
    # 65.b (28 Nov): the table a judge flagged read again by the best second reader of tables, Qwen3.8-27B thinking
    # (221 of 224 cells over all 17 tables, the journal complete), in GLM-4.5V's place for that table (V17)
    'paddleocr-vl-v17': {'cell': 'LAB-PADDLE-V17-MP', 'answer': 'blocks', 'prompt': None,
                         'adapter': 'PaddleOCR 3.7 pipeline v1.6, then GLM-4.5V and Qwen3.8-27B (llama.cpp)',
                         'parameter_set': 'paddleocr-vl-glm45v/9', 'assembly': 9},
    # the held-out set (28 Nov): the optimised chain on 20 new pages, its run folder `heldout_2026-11-28`
    'paddleocr-vl-ho1': {'cell': 'LAB-PADDLE-HO1', 'answer': 'blocks', 'prompt': None,
                         'adapter': 'PaddleOCR 3.7 pipeline v1.6, then GLM-4.5V (llama.cpp)',
                         'parameter_set': 'paddleocr-vl-glm45v/8', 'assembly': 9},
    'paddleocr-vl-ho2': {'cell': 'LAB-PADDLE-HO2', 'answer': 'blocks', 'prompt': None,
                         'adapter': 'PaddleOCR 3.7 pipeline v1.6, then GLM-4.5V and Qwen3.8-27B (llama.cpp)',
                         'parameter_set': 'paddleocr-vl-glm45v/10', 'assembly': 9},
    # held-out set B (67.a, 29 Nov): as HO1 and HO2 with assembly /10, its run folder `heldout_b_2026-11-29`
    'paddleocr-vl-hb1': {'cell': 'LAB-PADDLE-HB1', 'answer': 'blocks', 'prompt': None,
                         'adapter': 'PaddleOCR 3.7 pipeline v1.6, then GLM-4.5V (llama.cpp)',
                         'parameter_set': 'paddleocr-vl-glm45v/11', 'assembly': 10},
    'paddleocr-vl-hb2': {'cell': 'LAB-PADDLE-HB2', 'answer': 'blocks', 'prompt': None,
                         'adapter': 'PaddleOCR 3.7 pipeline v1.6, then GLM-4.5V and Qwen3.8-27B (llama.cpp)',
                         'parameter_set': 'paddleocr-vl-glm45v/12', 'assembly': 10},
    # 69.a, E2 (30 Nov): stage 2 as the trigger, on HO1's and HB1's blocks (their run folders hold the -e2 copies)
    'paddleocr-vl-ho1-e2': {'cell': 'LAB-PADDLE-HO-E2', 'answer': 'blocks', 'prompt': None,
                            'adapter': 'PaddleOCR 3.7 pipeline v1.6, then GLM-4.5V (llama.cpp)',
                            'parameter_set': 'paddleocr-vl-glm45v/13', 'assembly': 9},
    'paddleocr-vl-hb1-e2': {'cell': 'LAB-PADDLE-HB-E2', 'answer': 'blocks', 'prompt': None,
                            'adapter': 'PaddleOCR 3.7 pipeline v1.6, then GLM-4.5V (llama.cpp)',
                            'parameter_set': 'paddleocr-vl-glm45v/14', 'assembly': 10},
    # 70.d (30 Nov): stacked entries as rows of their own, on HO1's and HB1's blocks (the -split copies)
    'paddleocr-vl-ho1-split': {'cell': 'LAB-PADDLE-HO-SPLIT', 'answer': 'blocks', 'prompt': None,
                               'adapter': 'PaddleOCR 3.7 pipeline v1.6, then GLM-4.5V and Qwen3-VL (llama.cpp)',
                               'parameter_set': 'paddleocr-vl-glm45v/15', 'assembly': 9},
    'paddleocr-vl-hb1-split': {'cell': 'LAB-PADDLE-HB-SPLIT', 'answer': 'blocks', 'prompt': None,
                               'adapter': 'PaddleOCR 3.7 pipeline v1.6, then GLM-4.5V and Qwen3-VL (llama.cpp)',
                               'parameter_set': 'paddleocr-vl-glm45v/16', 'assembly': 10},
    # held-out set C (73.a, 1 Dec): as HB1 with assembly /11, its run folder `heldout_c_2026-12-01`
    'paddleocr-vl-hc1': {'cell': 'LAB-PADDLE-HC1', 'answer': 'blocks', 'prompt': None,
                         'adapter': 'PaddleOCR 3.7 pipeline v1.6, then GLM-4.5V (llama.cpp)',
                         'parameter_set': 'paddleocr-vl-glm45v/17', 'assembly': 11},
    # pilot 7.a (5 Dec): HC1's chain and settings on one whole free work, its run folder `pilot_eu565_2026-12-05`
    'paddleocr-vl-p1': {'cell': 'LAB-PADDLE-P1', 'answer': 'blocks', 'prompt': None,
                        'adapter': 'PaddleOCR 3.7 pipeline v1.6, then GLM-4.5V (llama.cpp)',
                        'parameter_set': 'paddleocr-vl-glm45v/18', 'assembly': 11},
    # 16.a (5 Dec): the same answers with assembly /12, prose words from the born-digital text layer
    'paddleocr-vl-p1-layer': {'cell': 'LAB-PADDLE-P1-L', 'folder': 'paddleocr-vl-p1', 'answer': 'blocks', 'prompt': None,
                              'adapter': 'PaddleOCR 3.7 pipeline v1.6, then GLM-4.5V (llama.cpp)',
                              'parameter_set': 'paddleocr-vl-glm45v/19', 'assembly': 12},
    # 20.a (5 Dec): /13, footnotes written as other and the words of table cells from the layer too
    'paddleocr-vl-p1-layer-tables': {'cell': 'LAB-PADDLE-P1-LT', 'folder': 'paddleocr-vl-p1', 'answer': 'blocks',
                                     'prompt': None, 'adapter': 'PaddleOCR 3.7 pipeline v1.6, then GLM-4.5V (llama.cpp)',
                                     'parameter_set': 'paddleocr-vl-glm45v/20', 'assembly': 13},
    # 18.a (5 Dec): the chain with /13 on a licensed book read whole, its run folder under _work/licensed/local_readers/
    'paddleocr-vl-lw1': {'cell': 'LAB-PADDLE-LW1', 'answer': 'blocks', 'prompt': None,
                         'adapter': 'PaddleOCR 3.7 pipeline v1.6, then GLM-4.5V (llama.cpp)',
                         'parameter_set': 'paddleocr-vl-glm45v/21', 'assembly': 13},
    # 1.a (6 Dec): the same answers with /14, no layer word that lacks a letter outside ASCII the reader's word has. Stored
    # only where its text differs from the page's latest reading of the cell (`only_changed`): a new converter changes
    # every key, and a page /14 leaves the same keeps its reading and that reading's verdict
    'paddleocr-vl-lw1-letters': {'cell': 'LAB-PADDLE-LW1', 'folder': 'paddleocr-vl-lw1', 'answer': 'blocks', 'prompt': None,
                                 'adapter': 'PaddleOCR 3.7 pipeline v1.6, then GLM-4.5V (llama.cpp)',
                                 'parameter_set': 'paddleocr-vl-glm45v/22', 'assembly': 14, 'only_changed': True},
    # 30.a (6 Dec): LW1's chain with /14 on the formula loop's held-out set, round 1; its run folder under
    # _work/licensed/local_readers/
    'paddleocr-vl-hol1': {'cell': 'LAB-PADDLE-HOL1', 'answer': 'blocks', 'prompt': None,
                          'adapter': 'PaddleOCR 3.7 pipeline v1.6, then GLM-4.5V (llama.cpp)',
                          'parameter_set': 'paddleocr-vl-glm45v/23', 'assembly': 14},
    # 31.a (6 Dec): LW1's same answers with /15, the words of a paragraph with inline math mended from the layer one for
    # one, its math never touched; stored only where the text changes, as /14's were
    'paddleocr-vl-lw1-math-text': {'cell': 'LAB-PADDLE-LW1', 'folder': 'paddleocr-vl-lw1', 'answer': 'blocks', 'prompt': None,
                                   'adapter': 'PaddleOCR 3.7 pipeline v1.6, then GLM-4.5V (llama.cpp)',
                                   'parameter_set': 'paddleocr-vl-glm45v/24', 'assembly': 15, 'only_changed': True},
    # 12.a, 14.a (6 Dec): LW1's chain with /15 on a new licensed work's ten pilot pages; its run folder under
    # _work/licensed/local_readers/
    'paddleocr-vl-lp1': {'cell': 'LAB-PADDLE-LP1', 'answer': 'blocks', 'prompt': None,
                         'adapter': 'PaddleOCR 3.7 pipeline v1.6, then GLM-4.5V (llama.cpp)',
                         'parameter_set': 'paddleocr-vl-glm45v/25', 'assembly': 15},
}
STOP_REASONS = {'stop': 'end_turn', 'length': 'max_tokens', None: 'end_turn'}
BOX = re.compile(r'bbox="(\d+) (\d+) (\d+) (\d+)"')


# ---------------------------------------------------------------- the answers into page/1

def rescale_boxes(text: str, width: int, height: int) -> tuple[str, dict]:
    """Qwen's boxes from its 0-1000 scale to the image's pixels; a box with a value above the scale is kept as written."""
    counts = Counter()

    def scaled(match: re.Match) -> str:
        x0, y0, x1, y1 = (int(value) for value in match.groups())
        if max(x0, y0, x1, y1) > QWEN_SCALE:
            counts['kept'] += 1
            return match.group(0)
        counts['rescaled'] += 1
        return (f'bbox="{round(x0 * width / QWEN_SCALE)} {round(y0 * height / QWEN_SCALE)} '
                f'{round(x1 * width / QWEN_SCALE)} {round(y1 * height / QWEN_SCALE)}"')

    return BOX.sub(scaled, text), {'boxes_rescaled': counts['rescaled'], 'boxes_kept': counts['kept']}


def _chunks(raw: str) -> list[str]:
    """The answer cut at blank lines, a display formula or a table that spans one kept whole."""
    pieces = [piece.strip() for piece in re.split(r'\n[ \t]*\n', raw.replace('\r\n', '\n').strip()) if piece.strip()]
    merged: list[str] = []
    for piece in pieces:
        if merged and _open(merged[-1]):
            merged[-1] += '\n\n' + piece
        else:
            merged.append(piece)
    return merged


def _open(chunk: str) -> bool:
    """Whether a display formula or a table begun in the chunk is still open at its end."""
    if chunk.startswith('$$'):
        return chunk.count('$$') % 2 == 1
    if chunk.startswith('\\['):
        return '\\]' not in chunk
    if chunk.lower().startswith('<table'):
        return '</table>' not in chunk.lower()
    return False


PIPE_RULE = re.compile(r'^\|?\s*:?-{2,}:?\s*(\|\s*:?-{2,}:?\s*)*\|?$')


def _pipe_table(chunk: str) -> str | None:
    """A Markdown pipe table as page/1's HTML table, its first row the head where a rule line follows it; None for any
    other chunk."""
    lines = [line.strip() for line in chunk.split('\n')]
    if len(lines) < 2 or not all(line.startswith('|') for line in lines):
        return None
    rows = [[escape(cell.strip(), quote=False) for cell in line.strip('|').split('|')] for line in lines
            if not PIPE_RULE.match(line)]
    head = rows[0] if len(lines) > 1 and PIPE_RULE.match(lines[1]) else None
    body = rows[1:] if head is not None else rows
    html = ['<table>']
    if head is not None:
        html.append('<thead><tr>' + ''.join(f'<th>{cell}</th>' for cell in head) + '</tr></thead>')
    html.append('<tbody>')
    html += ['<tr>' + ''.join(f'<td>{cell}</td>' for cell in row) + '</tr>' for row in body]
    html += ['</tbody>', '</table>']
    return '\n'.join(html)


def _block(chunk: str) -> tuple[str, str] | None:
    """One chunk as (page/1 class, body), None for a chunk with nothing to read (an image reference)."""
    if chunk.startswith('$$') and chunk.endswith('$$') and len(chunk) > 4:
        return 'formula', chunk[2:-2].strip()
    if chunk.startswith('\\[') and chunk.endswith('\\]'):
        return 'formula', chunk[2:-2].strip()
    if chunk.lower().startswith('<table') and chunk.lower().endswith('</table>'):
        return 'table', chunk
    table = _pipe_table(chunk)
    if table is not None:
        return 'table', table
    if re.fullmatch(r'!\[[^\]]*\]\([^)]*\)', chunk):
        return None
    heading = re.match(r'^#{1,6}\s+(.*)$', chunk, re.S)
    if heading:
        return 'heading', ' '.join(heading.group(1).split())
    return 'paragraph', ' '.join(line.strip() for line in chunk.split('\n') if line.strip())


def markdown_page(raw: str, page: dict) -> tuple[str, dict]:
    """A document model's Markdown as a page/1 file: front matter the converter fills (the printed label unknown, the
    page taken as a body page), then one block per chunk, each with a box over the whole page."""
    width, height = page['width'], page['height']
    front = ['---', 'contract: page/1', f"work: {page['work']}", f"pdf_page: {page['pdf_page']}",
             f'image_size: "{width}x{height}"', 'printed_label: null', 'page_kind: body', '---', '']
    blocks, dropped, counts = [], 0, Counter()
    for chunk in _chunks(raw):
        found = _block(chunk)
        if found is None:
            dropped += 1
            continue
        cls, body = found
        counts[cls] += 1
        fence = ':' * max(3, 1 + max((len(run) for run in re.findall(r'^(:{3,})', body, re.M)), default=0))
        blocks.append(f'{fence} {{#b{len(blocks) + 1:02d} .{cls} bbox="0 0 {width} {height}"}}\n{body}\n{fence}\n')
    notes = {'converter': CONVERTER, 'boxes': 'the whole page: the model gives none',
             'front_filled': ['printed_label', 'page_kind'], 'blocks': dict(counts), 'images_dropped': dropped}
    return '\n'.join(front) + '\n'.join(blocks), notes


# ---------------------------------------------------------------- a pipeline's blocks into page/1 (51, 28 Nov)

BLOCKS_CONVERTER = 'paddle-blocks-to-page1/2'  # /1 on 28 Nov: equation numbers by row overlap alone
# The optimisation's assemblies (61.a): /3 mends the form (`form_repaired`, declared as a repair); /4 also takes what a
# second reader added to the blocks: a figure's description (`qwen_description`, derived, never quoted) and a formula read
# again where KaTeX could not render the first reader's (`qwen_latex`).
# /3 and /4 (28 Nov) paired dollars wrongly and turned a table head's "Value ($)" into math (finance p. 405); /5 and /6
# pair them from the left (`DOLLAR_PAIR`). /7 (iteration 4) also mends the layout stage's own faults (`laid_out`): a block
# the vendor's order puts after one it stands above, a printed line no region covered, two prose regions over the same
# lines; it writes a cell's line break the table converter kept as `\n` as <br> (`_cell_breaks`); and it takes a table the
# second reader read again as HTML (`second_html`). /8 (65.a) also mends the formulas' form, each fault found against gold:
# a derivation the layout stage cut into one region per line joined into one aligned block (`_joined_lines`), as page/1
# asks; an equation number read as a power of an amount taken out as the label (`AMOUNT_POWER`); money around math in
# prose kept as money (`MONEY_PAIR`). /9 (66.a) writes code as code (`_code_kinds`). Each assembly does all that the
# ones before it do; a model names its number (`assembly` in MODELS), 2 when it names none.
# /11 (30 Nov) mends what the review of 56.a found, none of it seen in the stored readings: two numbered lines never
# joined (F3), a dollar pair never across a sentence or a cell (F4), a spreadsheet function of two letters at least and
# no LaTeX left, never a numbered formula (F5), a second reader's table or formula kept where the first read nothing
# (F9), a power taken for a number only where it is one (F11), `\&` in code (F12), cell breaks outside `$…$` and
# `\[…\]` too (F13), an equation number never bound across columns (F16).
# /12 (the operator's 16.a, 5 Dec): on a born-digital page a prose block's words are taken from the text layer where the
# two differ in a few words (`prose_from_layer`), each change listed in the notes; structure stays as read.
# /13 (20.a, 5 Dec): also a footnote written as `other` (layout label footnote) and the words of a table's cells, one for
# one inside a cell, never a number, the grid or the order (`prose_from_layer.mend_table`).
# /14 (1.a, 6 Dec): no layer word taken that lacks a letter outside ASCII the reader's word has, in prose and in cells
# (`prose_from_layer.loses_a_letter`): a licensed book's layer cut words at an accented letter.
# /15 (31.a, 6 Dec): a prose block with inline math has its text's words mended one for one, its math blanked and never
# touched; one change repeated counts once (`prose_from_layer.mend`, `math_text`). Found by the glyph witness (26.a).
# 32.a: beside the math a pair only where its letters differ and its first letter agrees (a raised mark sticks to a word).
ASSEMBLIES = {number: f'paddle-blocks-to-page1/{number}' for number in (2, 5, 6, 7, 8, 9, 10, 11, 12, 13, 14, 15)}
# The layout model's labels as page/1 classes. Read as text: every label the vendor reads with "OCR:". A label not listed
# becomes `other`, its label said in why=, so nothing is dropped unseen.
PROSE_LABELS = {'text', 'content', 'abstract', 'reference', 'reference_content', 'algorithm', 'vertical_text', 'aside_text',
                'vision_footnote'}
HEADING_LABELS = {'doc_title', 'paragraph_title'}
FORMULA_LABELS = {'display_formula', 'formula', 'inline_formula'}
FLOAT_LABELS = {'image': 'photo', 'chart': 'chart', 'figure': 'diagram', 'seal': 'other'}
CAPTION_LABELS = {'figure_title', 'table_title', 'chart_title'}
FURNITURE = {'header': 'page_header', 'footer': 'page_footer', 'number': 'page_number'}
DECORATION_LABELS = {'header_image', 'footer_image'}
TAG = re.compile(r'\\tag\*?\s*\{([^{}]*)\}')
MARKER = re.compile(r'^\s*(\d{1,3}|[*†‡§¶])\s+')


def _strip_display(raw: str) -> str:
    text = raw.strip()
    for opener, closer in (('\\[', '\\]'), ('$$', '$$')):
        if text.startswith(opener) and text.endswith(closer) and len(text) > len(opener) + len(closer):
            return text[len(opener):-len(closer)].strip()
    return text


def _overlap(a: list[float], b: list[float]) -> float:
    """How far two boxes share their height, in pixels: an equation number stands on its formula's row."""
    return max(0.0, min(a[3], b[3]) - max(a[1], b[1]))


def _box(box: list[float], width: int, height: int) -> str:
    x0, y0, x1, y1 = (round(value) for value in box)
    x0, x1 = max(0, min(x0, width)), max(0, min(x1, width))
    y0, y1 = max(0, min(y0, height)), max(0, min(y1, height))
    return f'{x0} {y0} {max(x1, x0 + 1)} {max(y1, y0 + 1)}'


def _same_column(a: dict, b: dict) -> bool:
    """Two blocks share more than half the narrower one's width: one stands above the other, not beside it."""
    across = min(a['box'][2], b['box'][2]) - max(a['box'][0], b['box'][0])
    return across > 0.5 * min(a['box'][2] - a['box'][0], b['box'][2] - b['box'][0])


FENCE = re.compile(r'^```[a-z]*\s*\n(.*?)\n?```\s*$', re.S)
INLINE_MATH = re.compile(r'\\\(.*?\\\)', re.S)
ANY_MATH = re.compile(r'\\\(.*?\\\)|\\\[.*?\\\]|(?<!\\)\$[^$]*?(?<!\\)\$', re.S)  # /11: every math a cell may hold


def _cell_breaks(html: str, strict: bool = False) -> str:
    """A line break the first reader wrote inside a table cell as the two characters `\\n`, which its OTSL answer and the
    vendor's converter keep as they are, as page/1's <br>; outside math only, where `\\neq` or `\\nu` is a command
    (finance p. 393: "Column 1\\nx" in three head cells, each scored wrong and the page invalid)."""
    pieces, at = [], 0
    for math in (ANY_MATH if strict else INLINE_MATH).finditer(html):
        pieces += [html[at:math.start()].replace('\\n', '<br>'), math.group(0)]
        at = math.end()
    return ''.join(pieces) + html[at:].replace('\\n', '<br>')


def _unfenced(text: str) -> str:
    """A second reader's answer without the code fence a chat model may wrap it in."""
    text = (text or '').strip()
    found = FENCE.match(text)
    return found.group(1).strip() if found else text


def laid_out(blocks: list[dict], counts: Counter) -> list[dict]:
    """The blocks in reading order with the layout stage's faults mended (assembly /7). A region the second reader read
    over two overlapping prose regions (`added: union`) stands where the first of them stood, and they go; a region over
    ink no region covered (`added: gap`) stands after the block nearest above it in its column. Then a block the vendor's
    order puts after one it stands entirely above, in the same column, moves up past it (finance p. 445, R's values before
    their head; accounting p. 767, item 2 before item 1). Each swap undoes one such inversion, so the loop ends."""
    added = {block['index']: block for block in blocks if block.get('added')}
    order, placed = [], set()
    for block in blocks:
        if block.get('added'):
            continue
        union = added.get(block.get('merged_into'))
        if union is None:
            order.append(block)
        elif id(union) not in placed:
            order.append(union)
            placed.add(id(union))
            counts['regions merged'] += len(union.get('merges') or [])
    for gap in (block for block in blocks if block.get('added') == 'gap'):
        above = [at for at, block in enumerate(order) if _same_column(block, gap) and block['box'][3] <= gap['box'][1] + 4]
        below = [at for at, block in enumerate(order) if _same_column(block, gap)]
        at = max(above, key=lambda at: order[at]['box'][3]) + 1 if above else (min(below) if below else len(order))
        order.insert(at, gap)
        counts['regions added'] += 1
    moved = True
    while moved:
        moved = False
        for at in range(len(order) - 1):
            first, then = order[at], order[at + 1]
            if then['box'][3] <= first['box'][1] and then['box'][1] < first['box'][1] and _same_column(first, then):
                order[at], order[at + 1] = then, first
                counts['order mended'] += 1
                moved = True
    return order


# An amount written with thousands separators raised to a dotted power is an equation number the reader took into the
# formula: no amount of money is raised to the power 16.2 (finance p. 486, "\$16,000^{16.2}", which the judge passed).
AMOUNT_POWER = re.compile(r'((?:\\\$)?\d{1,3}(?:(?:,|\{,\})\d{3})+(?:\.\d+)?)\^\{(\d{1,2}\.\d{1,3})\}')
AMOUNT_POWER_STRICT = re.compile(r'((?:\\\$)?\d{1,3}(?:(?:,|\{,\})\d{3})+(?:\.\d+)?)\^\{([1-9]\d?\.\d{1,3})\}'
                                 r'(?=\s*(?:=|\\\\|$))')  # /11: a number of at least 1, at a line's end or before =
LINE_GAP = 20  # px between two formula regions of one derivation, cut by the layout stage line by line (finance p. 204: 7)


def _formula_body(block: dict, second: bool) -> str:
    again = (block.get('qwen_latex') or '').strip() if second else ''
    return _strip_display(again or (block.get('raw') or '').strip())


def _joined_lines(blocks: list[dict], labels: dict[int, str], second: bool, counts: Counter,
                  strict: bool = False) -> list[dict]:
    """Formula regions that follow each other in one column, under LINE_GAP apart, with at most one label among them and
    none an environment of its own: one derivation the layout stage cut line by line (finance p. 204, the 3, 10 and 50
    years; p. 343, 11.26's two lines), joined into one aligned block as page/1 asks, the one label on the whole."""
    out: list[dict] = []
    for block in blocks:
        last = out[-1] if out else None
        lines = (last.get('_lines') or [_formula_body(last, second)]) if last is not None else []
        if (last is not None and block['label'] in FORMULA_LABELS and last['label'] in FORMULA_LABELS
                and 0 <= block['box'][1] - last['box'][3] <= LINE_GAP and _same_column(last, block)
                and not (id(last) in labels and id(block) in labels)
                and not (strict and sum(bool(id(member) in labels or TAG.search(_formula_body(member, second)))
                                        for member in (last, block)) > 1)  # /11: two numbers, two formulas
                and not any('\\begin' in line for line in lines + [_formula_body(block, second)])):
            joined = {**last, 'label': 'display_formula', '_lines': lines + [_formula_body(block, second)],
                      'box': [min(last['box'][0], block['box'][0]), last['box'][1], max(last['box'][2], block['box'][2]),
                              block['box'][3]], 'qwen_latex': None,
                      '_members': last.get('_members', [last.get('index')]) + [block.get('index')]}
            joined['raw'] = '\\begin{aligned}' + ' \\\\ '.join(joined['_lines']) + '\\end{aligned}'
            for member in (last, block):
                if id(member) in labels:
                    labels[id(joined)] = labels.pop(id(member))
            out[-1] = joined
            counts['formula lines joined'] += 1
        else:
            out.append(block)
    return out


# /9 (66.a): PP-DocLayoutV3 has no label for code. It calls some program lines `algorithm` and others `text` (finance
# p. 446: "> predict(model, a)"), and both became paragraphs, one line each, their spacing collapsed. Code is told by the
# label, by a console prompt at the start of a one-line region, or as a short output line right after code at its left
# edge; its kind as the default reader writes it: repl after a prompt, console for output, listing otherwise.
PROMPT = re.compile(r'^(?:>{1,3}|\$|In \[\d*\]:)\s')
ONE_LINE = 0.025  # a region no taller than this share of the page is one printed line (OpenStax: 33 px of 2,184)
OUTPUT_WORDS = 4  # an output line after code has at most this many words and ends no sentence


def _code_kinds(blocks: list[dict], height: int) -> dict[int, str]:
    """Which blocks are code, by id, and their kind (assembly /9)."""
    kinds: dict[int, str] = {}
    last = None
    for block in blocks:
        text = ((block.get('second_text') or block.get('raw') or '')).strip()
        one_line = block['box'][3] - block['box'][1] <= ONE_LINE * height and '\n' not in text
        prompt = bool(PROMPT.match(text))
        after_code = last is not None and id(last) in kinds
        if block['label'] == 'algorithm' or (block['label'] in PROSE_LABELS and one_line and prompt):
            kinds[id(block)] = 'repl' if prompt else ('console' if after_code else 'listing')
        elif (block['label'] in PROSE_LABELS and one_line and after_code and abs(block['box'][0] - last['box'][0]) <= 12
              and 0 < len(text.split()) <= OUTPUT_WORDS and not text.endswith('.')):
            kinds[id(block)] = 'console'
        last = block
    return kinds


# /10 (67.a): code told by what it says, whatever the layout stage called it. On the held-out set /9 found 1 of 10 code
# lines: spreadsheet formulas ("=NORM.DIST(…)") were labelled headings and display formulas and read as LaTeX, and R's
# output ("[1] 31") a heading. A region every line of which, with the LaTeX a reader wrapped around it taken off, calls a
# spreadsheet function is code; so is a short output line after code standing at the code's left edge or centred under
# it, labelled prose, or a heading that holds no word (a test caught "Most Calculations" after code taken for output).
SPREADSHEET = re.compile(r'^=\s*[A-Z][A-Z0-9.]*\(')
TEXT_COMMAND = re.compile(r'(\\text\{[^{}]*\})')
MATH_SPACE = re.compile(r'\\[,;:!]|\\q?quad\b')
MATH_ESCAPE = re.compile(r'\\([_$%&#{}])')
CODE_LABELS = PROSE_LABELS | HEADING_LABELS | FORMULA_LABELS
SPREADSHEET_STRICT = re.compile(r'^=\s*[A-Z][A-Z0-9.]+\(')  # /11: a function's name of two letters at least
LATEX_LEFT = re.compile(r'\\[A-Za-z]|[\^{}]')  # /11: a line still holding LaTeX is a formula, not a spreadsheet's
WORD = re.compile(r'[A-Za-z]{3,}')  # a heading after code is output only where it holds no word: a section title holds one


def _plain_code(text: str, strict: bool = False) -> str:
    """A region's text as plain lines, the LaTeX a reader wrapped around code taken off: delimiters, environments,
    \\left and \\right, alignment marks, \\text{…}; every run of spaces, \\ , ~ and spacing commands one space, and none
    after a line's leading `=`. Spaces are kept, not dropped as LaTeX would: a second reader writes the printed space after
    "CORREL(C3:C14,B3:B14):" as a plain one (finance p. 438)."""
    text = _strip_display(text.strip())
    if text.startswith('\\(') and text.endswith('\\)'):
        text = text[2:-2]
    text = re.sub(r'\\(?:begin|end)\{[a-z*]+\}', '', text)
    out = []
    for part in TEXT_COMMAND.split(text):
        if part.startswith('\\text{'):
            out.append(MATH_ESCAPE.sub(r'\1', part[6:-1]))
            continue
        part = part.replace('\\\\', '\n').replace('\\&', '\x01' if strict else '\\&').replace('&', '').replace('\x01', '&')
        part = re.sub(r'\\(?:left|right)\b', '', part)
        part = MATH_SPACE.sub(' ', part.replace('\\ ', ' ').replace('~', ' '))
        out.append(MATH_ESCAPE.sub(r'\1', part))
    lines = (re.sub(r'^=\s+', '=', re.sub(r'[ \t]+', ' ', line).strip()) for line in ''.join(out).split('\n'))
    return '\n'.join(line for line in lines if line)


def _code_kinds_by_content(blocks: list[dict], height: int, second: bool, labels: dict[int, str] | None = None,
                           strict: bool = False) -> dict[int, tuple[str, str | None]]:
    """Which blocks are code, by id: their kind and, where the reader wrote LaTeX, the plain lines (assembly /10). The
    rules of /9 hold; the two above are added."""
    kinds: dict[int, tuple[str, str | None]] = {}
    last = None
    for block in blocks:
        written = ((block.get('qwen_latex') if second and block['label'] in FORMULA_LABELS else None)
                   or block.get('second_text') or block.get('raw') or '').strip()
        latex = block['label'] in FORMULA_LABELS or written.startswith(('\\(', '\\[', '$'))
        plain = _plain_code(written, strict) if latex else written
        one_line = block['box'][3] - block['box'][1] <= ONE_LINE * height and '\n' not in plain
        prompt = bool(PROMPT.match(plain))
        after_code = last is not None and id(last) in kinds
        lines = [line for line in plain.split('\n') if line.strip()]
        beside = after_code and (abs(block['box'][0] - last['box'][0]) <= 12
                                 or abs((block['box'][0] + block['box'][2]) - (last['box'][0] + last['box'][2])) <= 24)
        if block['label'] == 'algorithm' or (block['label'] in PROSE_LABELS | HEADING_LABELS and one_line and prompt):
            kinds[id(block)] = ('repl' if prompt else ('console' if after_code else 'listing'), plain if latex else None)
        elif (block['label'] in CODE_LABELS and lines
              and (all(SPREADSHEET_STRICT.match(line) and not LATEX_LEFT.search(line) for line in lines)
                   and id(block) not in (labels or {}) if strict else all(SPREADSHEET.match(line) for line in lines))):
            kinds[id(block)] = ('console', plain)
        elif (one_line and beside and 0 < len(plain.split()) <= OUTPUT_WORDS and not plain.endswith('.')
              and (block['label'] in PROSE_LABELS
                   or block['label'] in HEADING_LABELS and not WORD.search(plain))):  # "[1] 31", never "Most Calculations"
            kinds[id(block)] = ('console', plain if latex else None)
        last = block
    return kinds


def blocks_page(result: dict, page: dict, assembly: int = 2) -> tuple[str, dict]:
    """A document pipeline's blocks, in its reading order, as a page/1 file (`BLOCKS_CONVERTER`): each block's raw model
    output, its box as the layout model drew it, its label as a page/1 class. An equation number joins the formula just
    before it in reading order where the two share a row, as the vendor's own pipeline joins them; only where that one
    does not, the free formula whose row it shares most (v2, 28 Nov: v1 took the most-shared row alone and, with formulas
    close one above the other, bound (6) to the formula printed as (10), carta-conversano p. 5). As label= without
    brackets; a \\tag{…} inside a formula's LaTeX is taken out the same way. A caption names the float nearest above or
    below it; the page's number becomes the printed label. A table is its raw OTSL answer made HTML by the vendor's own
    converter, never the pipeline's HTML, which lost its `$` first. `assembly` names the optimisation's assembly
    (`ASSEMBLIES`): from /5 the form mended, from /6 a second reader's descriptions and formulas taken in, from /7 the
    layout stage's faults mended with the regions and tables the second reader read again (`laid_out`), from /8 the
    formulas' form, from /9 code written as code."""
    if assembly not in ASSEMBLIES:
        raise ValueError(f'no assembly /{assembly}: {sorted(ASSEMBLIES)}')
    repair, second, layout, formulas, code, by_content, strict = (assembly >= floor for floor in (5, 6, 7, 8, 9, 10, 11))
    width, height = page['width'], page['height']
    counts = Counter()
    layer, layer_said, from_layer = (*prose_from_layer.layer_for(page), {}) if assembly >= 12 else (None, None, {})
    blocks = [block for block in result['blocks'] if (block.get('raw') or '').strip() or block['label'] in FLOAT_LABELS
              or block['label'] in DECORATION_LABELS or (layout and (block.get('second_text') or '').strip())
              or (strict and ((block.get('second_html') or '').strip() or (block.get('qwen_latex') or '').strip()))]
    if layout:
        blocks = laid_out(blocks, counts)
    labels: dict[int, str] = {}
    bound: set[int] = set()
    for at, number in enumerate(blocks):
        if number['label'] != 'formula_number':
            continue
        beside = (lambda block: block['box'][0] <= number['box'][0]) if strict else (lambda block: True)  # /11: F16
        before = next((block for block in reversed(blocks[:at]) if block['label'] in FORMULA_LABELS and beside(block)), None)
        free = [block for block in blocks if block['label'] in FORMULA_LABELS and id(block) not in labels and beside(block)]
        if before is not None and id(before) not in labels and _overlap(number['box'], before['box']) > 0:
            chosen = before
        else:
            sharing = sorted((block for block in free if _overlap(number['box'], block['box']) > 0),
                             key=lambda block: -_overlap(number['box'], block['box']))
            chosen = sharing[0] if sharing else None
        if chosen is not None:
            labels[id(chosen)] = number['raw'].strip().strip('()').strip()
            bound.add(id(number))
    if formulas:  # the bound numbers left out first: one may stand between two lines of its derivation
        blocks = _joined_lines([block for block in blocks if id(block) not in bound], labels, second, counts, strict)
    unbound = [block for block in blocks if id(block) not in bound]
    kinds = (_code_kinds_by_content(unbound, height, second, labels, strict) if by_content
             else {key: (kind, None) for key, kind in _code_kinds(unbound, height).items()} if code else {})
    floats = [block for block in blocks if block['label'] in FLOAT_LABELS or block['label'] == 'table']
    printed, position, out = None, 'none', []
    written = []
    for block in blocks:
        if id(block) in bound:  # a bound number lives on in its formula's label
            continue
        written.append(block)
        if second and block['label'] in FLOAT_LABELS and (block.get('qwen_description') or '').strip():
            written.append({'label': '_description', 'of': block, 'raw': block['qwen_description'], 'box': block['box']})
    ids = {id(block): f'b{at:02d}' for at, block in enumerate(written, 1)}
    for block in written:
        label, raw, bid = block['label'], (block.get('raw') or '').strip(), ids[id(block)]
        if layout and (block.get('second_text') or '').strip():  # a region the second reader read (`laid_out`)
            raw = _unfenced(block['second_text'])
        attrs, body = [], raw
        if label == '_description':  # a second reader's words about a figure: derived, never quoted (OC-9.a)
            cls, body = 'description', ' '.join(raw.split())
            attrs += [f"of={ids[id(block['of'])]}", 'form=prose']
            counts[cls] += 1
            out.append(f"::: {{#{bid} .description {' '.join(attrs)}}}\n{body}\n:::\n")
            continue
        if label in FURNITURE:
            cls = FURNITURE[label]
            if label == 'number':
                printed, position = raw, 'header' if block['box'][1] < height / 2 else 'footer'
        elif id(block) in kinds:  # code, its lines and spacing as read (/9), or as plain lines from LaTeX (/10)
            kind, plain = kinds[id(block)]
            cls, body = 'code', plain if plain is not None else '\n'.join(line.rstrip() for line in raw.split('\n')).strip('\n')
            attrs.append(f'kind={kind}')
        elif label in HEADING_LABELS:
            cls, body = 'heading', re.sub(r'^#+\s*', '', ' '.join(raw.split()))
        elif label in PROSE_LABELS:
            cls, body = 'paragraph', ' '.join(raw.split())
        elif label in FORMULA_LABELS:
            again = (block.get('qwen_latex') or '').strip() if second else ''
            cls, body = 'formula', _strip_display(again or raw)
            if again:
                counts['formula read again'] += 1
            tag = TAG.search(body)
            if tag:
                labels.setdefault(id(block), tag.group(1).strip().strip('()').strip())
                body = TAG.sub('', body).strip()
            power = AMOUNT_POWER_STRICT if strict else AMOUNT_POWER
            powers = power.findall(body) if formulas and id(block) not in labels else []
            if len(powers) == 1:  # an equation number read as a power of an amount (/8)
                body = power.sub(r'\1', body)
                labels[id(block)] = powers[0][1]
                counts['number taken out of a power'] += 1
            if id(block) in labels:
                attrs.append(f'label="{labels[id(block)]}"')
        elif label == 'formula_number':  # one no formula's row took: kept as text, never lost
            cls, body = 'paragraph', raw
        elif label == 'table':  # the vendor's OTSL converter run on the raw answer (`html_from_raw`, tables_from_raw.py)
            content = (block.get('html_from_raw') or '').strip()
            if layout and '\\n' in content:
                content = _cell_breaks(content, strict)
                counts['cell breaks mended'] += 1
            again = _unfenced(block.get('second_html')) if layout else ''
            if again.lower().startswith('<table') and again.lower().endswith('</table>'):  # read again as HTML (/7)
                content = again
                counts['table read again'] += 1
            cls, body = ('table', content) if content.lower().startswith('<table') else ('other', raw)
            if cls == 'other':
                attrs.append('why="a table the pipeline could not convert"')
        elif label in FLOAT_LABELS:
            cls, body = 'figure', ''
            attrs.append(f'kind={FLOAT_LABELS[label]}')
        elif label in CAPTION_LABELS and floats:
            nearest = min(floats, key=lambda other: min(abs(other['box'][1] - block['box'][3]),
                                                        abs(block['box'][1] - other['box'][3])))
            cls, body = 'caption', ' '.join(raw.split())
            attrs.append(f'of={ids[id(nearest)]}')
        elif label == 'footnote' and MARKER.match(raw):
            marker = MARKER.match(raw).group(1)
            cls, body = 'footnote', MARKER.sub('', raw, count=1).strip()
            attrs.append(f'marker="{marker}"')
        elif label in DECORATION_LABELS:
            cls, body = 'decoration', ''
            attrs.append('kind=logo')
        else:
            cls, body = 'other', ' '.join(raw.split())
            attrs.append(f'why="layout label {label}"')
        said = None
        if layer is not None and body and (cls in prose_from_layer.PROSE_CLASSES  # /12: 16.a
                                           or (assembly >= 13 and cls == 'other' and label == 'footnote')):  # /13: 20.a
            body, attrs, said = prose_from_layer.mend(body, attrs, block['box'], layer, keep_letters=assembly >= 14,
                                                      math_text=assembly >= 15)  # /15: 31.a
        elif layer is not None and body and assembly >= 13 and cls == 'table':  # /13: a table's words (20.a)
            body, said = prose_from_layer.mend_table(body, block['box'], layer, keep_letters=assembly >= 14)  # /14: 1.a
        if said is not None:
            if isinstance(said, list):
                from_layer[bid] = said
            kind = 'table' if cls == 'table' else 'prose'
            counts[f'{kind} {said.split(":")[0] if isinstance(said, str) else "words from the layer"}'] += 1
        counts[cls] += 1
        fence = ':' * max(3, 1 + max((len(run) for run in re.findall(r'^(:{3,})', body, re.M)), default=0))
        head = ' '.join([f'#{bid}', f'.{cls}', *attrs, f'bbox="{_box(block["box"], width, height)}"'])
        out.append(f'{fence} {{{head}}}\n{body}\n{fence}\n' if body else f'{fence} {{{head}}}\n{fence}\n')
    front = ['---', 'contract: page/1', f"work: {page['work']}", f"pdf_page: {page['pdf_page']}",
             f'image_size: "{width}x{height}"', f'printed_label: "{printed}"' if printed else 'printed_label: null',
             f'label_position: {position}', 'page_kind: body', '---', '']
    notes = {'converter': ASSEMBLIES[assembly], 'boxes': "the layout model's", 'front_filled': ['page_kind'],
             'blocks': dict(counts), 'numbers_bound': len(bound), 'layout_labels': dict(Counter(b['label'] for b in blocks)),
             # each written block's region in the pipeline's answer, so a judge's finding on a block finds its region
             'source_index': {ids[id(block)]: block.get('index') for block in written if block['label'] != '_description'},
             # a derivation joined from several regions (/8) names them all, so a finding on it reaches the line it names
             # (held-out set B, finance p. 219: the error stood in the third of four regions, and only the first was read again)
             **({'joined_regions': joined} if (joined := {ids[id(block)]: block['_members'] for block in written
                                                         if block.get('_members')}) else {}),
             **({'repaired': 'the form mended: a bare $ in a formula, $…$ math in prose'} if repair else {}),
             # /12 (16.a): whether the page's layer was taken as the print's text, and each block's words as read and as taken
             **({'layer': layer_said, 'prose_from_layer': from_layer} if assembly >= 12 else {})}
    text = '\n'.join(front) + '\n'.join(out)
    return (form_repaired(text, money=formulas, code_as_read=code, bounded=strict) if repair else text), notes


# ---------------------------------------------------------------- a run into the store

def answers(model_dir: Path, suffix: str = '.md') -> dict[str, dict]:
    """Each page's latest answered record of a model's run, by page id: a failed attempt or a load line is no answer. A
    Markdown answer's line counts its characters; a pipeline's blocks (`.json`) are an answer by their file alone."""
    found = {}
    log = model_dir / 'results.jsonl'
    for line in log.read_text(encoding='utf-8').splitlines() if log.exists() else []:
        record = json.loads(line)
        if record.get('id') and not record.get('error') and (record.get('chars') is not None or suffix == '.json') \
                and (model_dir / f"{record['id']}{suffix}").exists():
            found[record['id']] = record
    return found


def reading_spec(*, image_sha: str, model: str, adapter: str, system_sha: str | None, user_sha: str | None,
                 max_tokens: int, answer_sha: str, converter: str | None) -> dict:
    """Everything a test reading asked and answered, as hashes and parameters: the input of its key."""
    return {'inputs': {'image': image_sha, 'answer': answer_sha}, 'model': model, 'adapter': adapter, 'provider': PROVIDER,
            'prompt': {'system': system_sha, 'user': user_sha, 'form': 'markdown', 'schema': None},
            'params': {'max_tokens': max_tokens, 'decoding': 'greedy', 'replicate': 0, 'attempt': 0},
            'mode': reading_cells.LOCAL, 'converter': converter}


def mirror_of(file_name: str) -> str:
    """The knowledge base a run's page lies in, by its file (18.a, 5 Dec: the first licensed book read whole); a file in
    neither archive, as a test's invented one, is taken as free, as every run was before."""
    try:
        return reading_cells.source_of(file_name)[0]
    except FileNotFoundError:
        return MIRROR


def import_run(run: Path, store=None) -> Counter:
    """Every answer of a run as a test reading; an answer stored before is left as it is. The run's knowledge base comes
    from its pages' files, so a licensed run's readings go to the licensed store and its pipeline database. A model marked
    `only_changed` (1.a) stores a reading only where its text differs from the page's latest reading of its cell."""
    gold = run / 'gold'
    manifest = {page['id']: page for page in json.loads((gold / 'manifest.json').read_text(encoding='utf-8'))['pages']}
    mirrors = {mirror_of(page['file']) for page in manifest.values()}
    if len(mirrors) != 1:
        raise ValueError(f'{run.name}: pages of one knowledge base only, not {sorted(mirrors)}')
    mirror = mirrors.pop()
    store = store or open_store(mirror)
    system_text = (gold / 'system_page1_markdown.txt').read_bytes().decode('utf-8')
    if reader_requests.sha256_text(system_text) != reader_requests.sha256_text(reader_requests.system_prompt('markdown')):
        raise ValueError(f'{gold.name}: the system prompt differs from page/1 as the pipeline holds it')
    listed_in: dict[Path, dict] = {}  # each cell's own page list: the mini pilot's, or the held-out set's

    def listed_pages(source: Path) -> dict:
        if source not in listed_in:
            listed_in[source] = {f"{page['work']}_p{page['pdf_page']:04d}": page
                                 for page in json.loads(Path(source).read_text(encoding='utf-8'))['pages']}
        return listed_in[source]
    outcome = Counter()
    produced: dict[str, list[str]] = {}  # each cell's keys, stored now or before under another cell's label (F1)
    standing_in: dict[str, dict] = {}  # each cell's latest reading per page, for a model stored only where changed

    def standing(cell_name: str) -> dict:
        if cell_name not in standing_in:
            latest = {}
            for record in sorted(vision_batches.readings_of([cell_name], store),
                                 key=lambda found: found.get('stored_at') or ''):
                latest[(record['work'], record['pdf_page'])] = record
            standing_in[cell_name] = latest
        return standing_in[cell_name]
    for folder, model in MODELS.items():
        model_dir = run / 'results' / model.get('folder', folder)  # a variant may assemble another's answers
        if not model_dir.is_dir():
            continue
        cell = reading_cells.TEST_READING_CELLS[model['cell']]
        parameters = parameter_sets.require(model['parameter_set'])  # refused before anything is stored (53.a)
        suffix = '.json' if model['answer'] == 'blocks' else '.md'
        for page_id, said in sorted(answers(model_dir, suffix).items()):
            page, listed = manifest[page_id], listed_pages(cell.page_source)[page_id]
            raw = (model_dir / f'{page_id}{suffix}').read_bytes().decode('utf-8')
            image_sha = store.put_input((gold / f'{page_id}.png').read_bytes(), '.png')
            if image_sha != page['image_sha256']:
                raise ValueError(f'{page_id}: the stored image is not the one the manifest names')
            answer_sha = store.put_input(raw.encode('utf-8'), suffix)
            if model['answer'] == 'blocks':
                text, notes = blocks_page(json.loads(raw), page, model.get('assembly', 2))
                system_sha = user_sha = None
                converter = notes['converter']
            elif model['answer'] == 'page1':
                text, notes = rescale_boxes(raw, page['width'], page['height'])
                system_sha = store.put_prompt(system_text)
                user_sha = store.put_prompt((gold / f'{page_id}.user.txt').read_bytes().decode('utf-8'))
                converter = None
            else:
                text, notes = markdown_page(raw, page)
                system_sha = None
                user_sha = store.put_prompt(model['prompt']) if model['prompt'] else None
                converter = CONVERTER
            key = reader_requests.reading_key(reading_spec(
                image_sha=image_sha, model=cell.model, adapter=model['adapter'], system_sha=system_sha, user_sha=user_sha,
                max_tokens=cell.max_tokens, answer_sha=answer_sha, converter=converter))
            if model.get('only_changed') and store.reading(key) is None:  # 1.a: the same text keeps its reading and verdict
                latest = standing(cell.name).get((listed['work'], listed['pdf_page']))
                if latest is not None and latest.get('text_sha256') == reader_requests.sha256_text(text):
                    outcome["the same text as the page's latest reading"] += 1
                    continue
            produced.setdefault(cell.name, []).append(key)
            if store.reading(key) is not None:
                outcome['already stored'] += 1
                continue
            entry = {'reading_key': key, 'custom_id': reader_requests.custom_id(key), 'cell': cell.name,
                     'page_id': f"{listed['work']}:p{listed['pdf_page']:04d}", 'file': listed['file'],
                     'pdf_page': listed['pdf_page'], 'work': listed['work'], 'mirror': mirror, 'model': cell.model,
                     'resolution': cell.resolution, 'form': cell.form, 'replicate': 0, 'attempt': 0,
                     'max_tokens': cell.max_tokens, 'image_sha256': image_sha, 'image_size': [page['width'], page['height']],
                     'system_sha256': system_sha, 'user_sha256': user_sha, 'mode': cell.mode, 'retry_of': None}
            stop_reason = STOP_REASONS.get(said.get('finish'), 'end_turn')
            result_class, checked = vision_batches.check_reading(entry, text, stop_reason)
            record = {**entry, 'kind': 'reading', 'adapter': model['adapter'], 'provider': PROVIDER, 'deviation': DEVIATION,
                      'stored_at': vision_batches.now(), 'sdk': model['adapter'], 'result_type': 'succeeded',
                      'error_type': None, 'error_message': None, 'stop_reason': stop_reason, 'finish': said.get('finish'),
                      'usage': said.get('usage') or {key_: said[key_] for key_ in ('input_tokens', 'output_tokens')
                                                         if key_ in said},
                      'cost_usd': 0.0, 'seconds': said.get('seconds'), 'vram_used_mib': said.get('vram_used_mib'),
                      'torch_peak_mib': said.get('torch_peak_mib') or said.get('peak_mib'), 'run': run.name,
                      'answer_sha256': answer_sha, 'parameter_set': parameters, 'device': said.get('device'),
                      'conversion': notes, 'result_class': result_class,
                      'text_sha256': reader_requests.sha256_text(text), 'text_chars': len(text), 'contract': checked}
            store.save_reading(key, record, text)
            outcome[f"{cell.name} {result_class}"] += 1
    if getattr(store, 'mirror', None) == mirror:  # a test's store writes into no pipeline database (found 30 Nov: two did)
        for name, keys in produced.items():
            outcome[f'{name} recorded'] += pipeline_db.record_cell_readings(mirror, name, keys, run.name)
    return outcome


# ---------------------------------------------------------------- the judge's requests on them

JUDGEABLE = ('ok', 'malformed')  # judged on what it says; the format check is a measure of its own in the Lab (#17)


def judge_plan(cell_name: str, store=None, pages: set[str] | None = None) -> dict:
    """The judge's requests on a test cell's readings: each page's latest that the page/1 parser cuts into blocks, valid or
    malformed. A reading with a stray `$` is still judged on what it says, and its format is counted apart. Written as the
    check flow's plan for the cell, which the session judge reads (`session_judge prepare --cells <cell>`); a test cell is
    planned alone, since a plan keeps one reading per page. Stage 2 and the pipeline's kept sample are left alone. `pages`
    (`work:p0009`) limits the plan to those pages (the operator, 28 Nov: three pages while the week's tokens run short)."""
    from backend.conversion.checks import check_run
    from backend.conversion.contract.page_contract import Expected, parse
    from backend.conversion.judge import page_judge

    if not reading_cells.is_test_cell(cell_name):
        raise ValueError(f'{cell_name} is no test cell: the pipeline plans its own (`check_run plan`)')
    store = store or check_run.store_of([cell_name])  # the cell's own knowledge base, by its pages (18.a)
    skipped, entries = Counter(), []
    newest_first = sorted(vision_batches.readings_of([cell_name], store), key=lambda record: record.get('stored_at') or '',
                          reverse=True)  # every test reading is attempt 0: of two on a page (a new converter) the newer stands
    records = check_run.latest_per_page(newest_first,
                                        valid=lambda record: vision_batches.current_class(record, store) in JUDGEABLE)
    for record in sorted(records, key=lambda record: (record['file'], record['pdf_page'])):
        if pages is not None and f"{record['work']}:p{record['pdf_page']:04d}" not in pages:
            skipped['not chosen'] += 1
            continue
        result_class = vision_batches.current_class(record, store)
        if result_class not in JUDGEABLE:
            skipped[result_class] += 1
            continue
        parsed = parse(store.reading_text(record['reading_key']) or '', record['form'],
                       Expected(record['work'], record['pdf_page'], tuple(record['image_size'])))
        if not parsed.blocks:
            skipped['no blocks'] += 1
            continue
        # the reading's cell travels with the request, so the session judge keeps four models' folders of one page apart
        entries.append({**page_judge.entry_for(record, parsed, check_run.JUDGE_MODEL), 'target_cell': cell_name})
    plan = {'cells': [cell_name], 'judge': check_run.JUDGE_MODEL, 'lab': True, 'suspicious': [], 'sampled': [],
            'entries': entries, 'skipped': dict(skipped), 'estimate_usd': sum(entry['estimate_usd'] for entry in entries)}
    store.write_report(check_run._plan_name([cell_name]), plan)
    return plan


# ---------------------------------------------------------------- the comparison

REPORT = 'local_readers_report.json'
REFERENCE = 'served'  # the reading each page serves today: Sonnet's page/1, judged, the bar a local reader must reach


OPENER = re.compile(r'^(:{3,})\s*\{[^}\n]*\.([a-z_]+)')
BARE_DOLLAR_IN_MATH = re.compile(r'(?<!\\)\$')
# Dollars taken pairwise from the left, so the stretch between two pairs is never read as math: `$f$ … \(g_x\) … $f$` once
# had its middle made math on a second pass (carta-conversano p. 5, 28 Nov). A pair is math by the validator's own test
# (a LaTeX character inside), and never where it already holds `\( \)`; a pair of money amounts stays as it is.
DOLLAR_PAIR = re.compile(r'(?<!\\)\$([^$\n]*?)(?<!\\)\$')
MATH_CHARACTER = re.compile(r'[\\^_{}]')


# /8 (65.a): a pair whose opening `$` stands before a digit and whose closing `$` too is money around math, as the first
# reader wrote "$5.91 \times 10 = $59.10" (finance p. 457): the pair above took it for math and dropped both signs. Kept as
# math with its two dollar signs and the amount after the second.
MONEY_PAIR = re.compile(r'(?<!\\)\$(\d[^$\n]*?)(?<!\\)\$(\d[\d,]*(?:\.\d+)?)')


def _money_pair(match: re.Match) -> str:
    inside = match.group(1)
    if MATH_CHARACTER.search(inside) and '\\(' not in inside and '\\)' not in inside:
        return f'\\(\\${inside}\\${match.group(2)}\\)'
    return match.group(0)


def _math_pair(match: re.Match) -> str:
    inside = match.group(1)
    if MATH_CHARACTER.search(inside) and '\\(' not in inside and '\\)' not in inside:
        return f'\\({inside}\\)'
    return match.group(0)


# /11: a cell's edge (a table tag) or a sentence's end lies between, so no pair; a bare < or > is an inequality, kept
BOUNDARY = re.compile(r'</?(?:t[dhr]|thead|tbody|table|br)\b|\.\s+[A-Z]')


def form_repaired(text: str, money: bool = False, code_as_read: bool = False, bounded: bool = False) -> str:
    """A reading with the two form faults a local model makes most mended, for a score counted apart from the raw one
    (the review's I7, 28 Nov): a bare `$` inside a formula becomes `\\$`, and `$…$` math in any other block becomes
    `\\( \\)`, as the page/1 validator's own pattern finds it. Nothing else is touched, and the stored reading stays as read.
    `money` keeps money around math as money (/8); `code_as_read` leaves a code block's dollars alone (/9: R's `model$x`)."""
    lines, cls, fence = [], None, None
    for line in text.split('\n'):
        opener = OPENER.match(line)
        if cls is None and opener:
            cls, fence = opener.group(2), opener.group(1)
        elif cls is not None and line.strip() == fence:
            cls = fence = None
        elif cls == 'formula':
            line = BARE_DOLLAR_IN_MATH.sub(r'\\$', line)
        elif cls == 'code' and code_as_read:
            pass
        elif cls is not None:
            math_pair, money_pair = ((lambda match: match.group(0) if BOUNDARY.search(match.group(1)) else _math_pair(match),
                                      lambda match: match.group(0) if BOUNDARY.search(match.group(1)) else _money_pair(match))
                                     if bounded else (_math_pair, _money_pair))
            line = DOLLAR_PAIR.sub(math_pair, MONEY_PAIR.sub(money_pair, line) if money else line)
        lines.append(line)
    return '\n'.join(lines)


def _side(store, records: list[dict], judgements: dict, repair: bool = False) -> dict:
    """One reader's measures over its pages: format, publisher gold (content, scored on every reading that parses, valid or
    not), the judge's verdicts, and its seconds and memory where it ran locally. With `repair`, on `form_repaired` text."""
    from statistics import median

    from backend.conversion.contract.page_contract import parse
    from backend.conversion.measurement import mini_pilot

    rows = []
    for record in records:
        text = store.reading_text(record['reading_key']) or ''
        text = form_repaired(text, code_as_read=True) if repair else text  # code's dollars are never math (56.a, F15)
        rows.append(mini_pilot.Reading(record, text, parse(text, record['form'], mini_pilot.expected_of(record))))
    mini_pilot.measure(rows)
    scored = [row for row in rows if row.score]
    verdicts = Counter()
    for row in rows:
        counted = [judgement for judgement in judgements.get(row.key, []) if judgement.get('counts')]
        verdicts[counted[-1]['verdict'] if counted else 'not judged'] += 1
    seconds = [row.record['seconds'] for row in rows if row.record.get('seconds') is not None]
    memory = [row.record.get('torch_peak_mib') or row.record.get('vram_used_mib') for row in rows]
    return {'pages': len(rows), 'valid': sum(row.page.valid for row in rows),
            'classes': dict(Counter(vision_batches.current_class(row.record, store) for row in rows)),
            'gold_pages': len(scored),
            'formulas_exact': sum(row.score.formula['exact'] for row in scored),
            'formulas': sum(row.score.formula['gold'] for row in scored),
            'cells_exact': sum(row.score.table['exact'] for row in scored if row.score.table),
            'cells': sum(row.score.table['cells'] for row in scored if row.score.table),
            'prose_similarity_median': (round(median(row.score.prose['similarity'] for row in scored if row.score.prose), 4)
                                        if any(row.score.prose for row in scored) else None),
            'clean_pages': sum(mini_pilot._gold_clean(row) for row in scored),
            'judge': dict(verdicts),
            'seconds_median': median(seconds) if seconds else None,
            'memory_mib_max': max((value for value in memory if value), default=None),
            'pages_by_key': {row.key: {'page': f"{row.record['work']}:p{row.record['pdf_page']:04d}",
                                       'class': vision_batches.current_class(row.record, store),
                                       'formulas': (f"{row.score.formula['exact']}/{row.score.formula['gold']}"
                                                    if row.score else None)} for row in rows}}


def report(store=None) -> dict:
    """Each test cell of the mini pilot beside the reading the same pages serve today, by the same measures; written to the
    store's reports. A held-out set's cells are left out (review 56.a, F2): its pages are others, so a reference over the union
    of all cells' pages compared 60 pages with 20; those sets are measured against their own served readings instead."""
    from backend.conversion.checks import check_run

    store = store or open_store(MIRROR)
    judgements = check_run.judgements_by_target(store)
    index = json.loads((data_paths.FREE_READINGS / 'index.json').read_text(encoding='utf-8'))  # what each page serves now
    served = {(row['file'], row['pdf_page']): row['reading_key'] for row in index['pages'] if row.get('reading_key')}
    sides = {}
    pages = set()
    for name, cell in reading_cells.TEST_READING_CELLS.items():
        if Path(cell.page_source) != reading_cells.MINI_PILOT:
            continue
        newest = sorted(vision_batches.readings_of([name], store), key=lambda record: record.get('stored_at') or '', reverse=True)
        records = check_run.latest_per_page(newest)
        pages |= {(record['file'], record['pdf_page']) for record in records}
        if records:
            sides[name] = _side(store, records, judgements)
            mended = _side(store, records, judgements, repair=True)  # the form repaired, counted apart (I7)
            sides[name]['repaired'] = {key: mended[key] for key in ('valid', 'formulas_exact', 'cells_exact',
                                                                     'prose_similarity_median', 'clean_pages')}
    reference = [store.reading(served[page]) for page in sorted(pages) if page in served and store.reading(served[page])]
    sides[REFERENCE] = _side(store, reference, judgements)
    result = {'about': 'Test readings by local models beside the reading each page serves (#17); content scored by '
                       'publisher gold on every reading that parses, format counted apart.', 'sides': sides}
    store.write_report(REPORT, result)
    return result


def main(argv: list[str] | None = None) -> int:
    sys.stdout.reconfigure(encoding='utf-8')
    parser = argparse.ArgumentParser(description=__doc__.split('\n\n')[0])
    commands = parser.add_subparsers(dest='command', required=True)
    importing = commands.add_parser('import', help="a run's answers as test readings in the Lab")
    importing.add_argument('--run', required=True, help='the run folder under _work/<knowledge base>/local_readers/')
    importing.add_argument('--knowledge-base', choices=sorted(RUNS_BY_BASE), default='free',
                           help="where the run folder lies (18.a); its readings go to the base its pages' files are in")
    planning = commands.add_parser('judge-plan', help="the judge's requests on test cells, one plan per cell")
    planning.add_argument('--cells', required=True, help='test cells, comma-separated (LAB-QWEN3VL-MP,...)')
    planning.add_argument('--pages', help='only these pages, comma-separated (deep-walk-forward-2025:p0009,...)')
    commands.add_parser('report', help='every test cell beside the served readings of the same pages')
    args = parser.parse_args(argv)
    if args.command == 'import':
        outcome = import_run(RUNS_BY_BASE[args.knowledge_base] / args.run)
        print(json.dumps(dict(sorted(outcome.items())), indent=1))
    elif args.command == 'report':
        for name, side in report()['sides'].items():
            print(f"{name:16} valid {side['valid']:>2}/{side['pages']:<2} formulas {side['formulas_exact']:>3}/{side['formulas']:<3} "
                  f"cells {side['cells_exact']:>4}/{side['cells']:<4} prose {side['prose_similarity_median']} "
                  f"clean {side['clean_pages']:>2}/{side['gold_pages']:<2} judge {side['judge']} "
                  f"s/page {side['seconds_median']} MiB {side['memory_mib_max']}")
            if 'repaired' in side:
                mended = side['repaired']
                print(f"{'  form repaired':16} valid {mended['valid']:>2}/{side['pages']:<2} formulas "
                      f"{mended['formulas_exact']:>3}/{side['formulas']:<3} cells {mended['cells_exact']:>4}/{side['cells']:<4} "
                      f"prose {mended['prose_similarity_median']} clean {mended['clean_pages']:>2}/{side['gold_pages']:<2}")
    else:
        for name in [name.strip() for name in args.cells.split(',') if name.strip()]:
            plan = judge_plan(name, pages={page.strip() for page in args.pages.split(',')} if args.pages else None)
            print(f"{name}: {len(plan['entries'])} judge requests, skipped {plan['skipped']}")
    return 0


if __name__ == '__main__':
    sys.exit(main())
