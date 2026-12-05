"""One line per work saying what it is and what it offers, for the sources list (10.a, the operator, 5 Dec 2026: "eine
Kurzbeschreibung, kurz was das Werk ist bzw. was es bietet", in place of the file-name line under each title).

A summary is derived, never quoted (as a figure's description is, OC-9.a): written by a small model from what the search
serves of the work (its title, its contents as the served sections and headings name them, and the opening of its text),
kept with the model and the day, and read by a person, who may write it again by hand (`by`). The free base's summaries are
tracked (`corpus/summaries.json`), the licensed base's stay on this machine beside its catalog. A work held back from
providers is never sent, and a work whose text did not change is not asked again (the input's sha256 is kept).

    python -m backend.search.work_summaries --dry-run      what would be asked, and the estimate
    python -m backend.search.work_summaries                ask for every work that has none or whose input changed
"""

import argparse
import hashlib
import json
import re
import sys
from datetime import UTC, datetime
from pathlib import Path

from backend.configuration import data_paths

MODEL = 'claude-haiku-5-5'  # one line from a page of input: the small model reads it as well (10.a)
MAX_CHARACTERS = 300  # a bound only: the whole line is kept for the card, the list cuts it to its column (the operator, 5 Dec)
OPENING_CHARACTERS = 3_000
HEADINGS = 40
FILES = {'free': data_paths.ROOT / 'corpus' / 'summaries.json', 'licensed': data_paths.LICENSED_WORKING / 'summaries.json'}
SYSTEM = (
    'You write the one line a library\'s list shows under a work\'s title. Say what the work is (a textbook, a regulation, '
    'a research paper, a specification, lecture slides, a practitioner\'s guide, a collection of articles) and what it '
    'offers a reader. At most 120 characters, English, one sentence fragment starting in lower case, no full stop. Describe '
    'the work itself: never its front matter, copyright notice, praise, series list or table of contents, and never mention '
    'them. Never repeat the title, never name the authors, the publisher or the year, never praise. Say only what the '
    'given text shows. Answer with the line alone.')
# A page of front matter is no opening: a copyright notice, a cataloguing record, praise, the publisher's series list (found
# 5 Dec: about one work in ten was summarised from its copyright page)
FRONT_MATTER = re.compile(r'copyright|all rights reserved|\bisbn\b|library of congress|printed in|praise for|also by|'
                          r'titles in the|wiley trading series|cataloging|cataloguing|acknowledg|dedicat|about the author', re.I)
_SPACE = re.compile(r'\s+')


def load(knowledge_base: str) -> dict:
    path = FILES[knowledge_base]
    if not path.exists():
        return {}
    return json.loads(path.read_text(encoding='utf-8')).get('works', {})


def summary(knowledge_base: str, source_id: str) -> str | None:
    """A work's one line by its source id (the shelf row's, as the sources list knows it), or None where it has none."""
    found = load(knowledge_base).get(source_id)
    return found.get('summary') if found else None


def input_of(title: str, pages: list) -> str:
    """What the model is given: the title, the headings the served pages name in order, and the opening of the text."""
    headings, seen = [], set()
    for page in pages:
        heading = (page.section or '').split(' > ')[-1].strip()
        if heading and heading not in seen:
            seen.add(heading)
            headings.append(heading)
    opening, length = [], 0
    for page in pages:
        text = _SPACE.sub(' ', page.text).strip()
        if len(text) < 300 or FRONT_MATTER.search(text[:2_000]):  # a title page, a blank, front matter: not the opening
            continue
        opening.append(text[:OPENING_CHARACTERS - length])
        length += len(opening[-1])
        if length >= OPENING_CHARACTERS:
            break
    return (f'Title: {title}\n\nContents (headings in order):\n' + '\n'.join(headings[:HEADINGS]) +
            f'\n\nOpening text:\n{" ".join(opening)}')


def clean(line: str) -> str:
    line = _SPACE.sub(' ', line).strip().strip('"').rstrip('.').strip()
    return line if len(line) <= MAX_CHARACTERS else line[:MAX_CHARACTERS - 1].rsplit(' ', 1)[0] + '…'


def ask(text: str):
    from backend.providers import anthropic_client

    return anthropic_client.client().messages.create(model=MODEL, max_tokens=120, system=SYSTEM, thinking={'type': 'disabled'},
                                                     messages=[{'role': 'user', 'content': text}])


def plan(public_only: bool = False) -> list[dict]:
    """Every served work of each base that has no summary or whose input changed, with its input; never a held work."""
    from backend.search import search_server, shelf

    todo = []
    for knowledge_base, (pages, works) in search_server.knowledge_bases(public_only).items():
        rows = (shelf.load(knowledge_base) or {}).get('works', [])
        held = {row['work'] for row in rows if row.get('held') and row.get('work')}
        source_of = {row['work']: row['source_id'] for row in rows if row.get('work')}  # a view knows a work by its source id
        kept = load(knowledge_base)
        by_work: dict[str, list] = {}
        for page in pages:
            by_work.setdefault(page.work, []).append(page)
        for key, work in sorted(works.items()):
            if key in held or key not in by_work:
                continue
            source = source_of.get(key, key)
            text = input_of(getattr(work, 'title', key) or key, by_work[key])
            digest = hashlib.sha256(text.encode('utf-8')).hexdigest()
            held_line = kept.get(source) or {}
            if held_line.get('input_sha256') == digest or held_line.get('by', MODEL) != MODEL:  # a line written by hand stays
                continue
            todo.append({'knowledge_base': knowledge_base, 'work': source, 'input': text, 'input_sha256': digest})
    return todo


def estimate_usd(todo: list[dict]) -> float:
    from backend.providers import anthropic_client

    tokens = sum((len(SYSTEM) + len(item['input'])) // 3 for item in todo)
    return anthropic_client.cost_usd(MODEL, tokens, 40 * len(todo))


def write(knowledge_base: str, works: dict) -> Path:
    path = FILES[knowledge_base]
    path.parent.mkdir(parents=True, exist_ok=True)
    body = {'about': 'One line per work: what it is and what it offers (10.a). Derived, never quoted: written by a small model '
                     'from the served text, read by a person; `by` says who wrote the line that stands. Written by '
                     'python -m backend.search.work_summaries.',
            'works': dict(sorted(works.items()))}
    path.write_bytes((json.dumps(body, ensure_ascii=False, indent=1) + '\n').encode('utf-8'))
    return path


def main(argv: list[str] | None = None) -> int:
    from backend.conversion.judge.correction_proposal import GUARD_FACTOR, SPEND_CAP_USD, open_store, spent_usd
    from backend.providers import anthropic_client

    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument('--dry-run', action='store_true')
    parser.add_argument('--public-only', action='store_true')
    args = parser.parse_args(argv)
    sys.stdout.reconfigure(encoding='utf-8')
    todo = plan(args.public_only)
    estimate = estimate_usd(todo)
    print(f'{len(todo)} works to summarise, estimate {estimate:.4f} USD ({MODEL})')
    if args.dry_run or not todo:
        return 0
    if spent_usd() + GUARD_FACTOR * estimate > SPEND_CAP_USD:
        print(f'the spend guard: {spent_usd():.2f} USD spent of the cap of {SPEND_CAP_USD:.0f}', file=sys.stderr)
        return 2
    import anthropic

    kept = {base: load(base) for base in FILES}
    missed = 0
    for number, item in enumerate(todo, start=1):
        try:
            message = ask(item['input'])
        except (anthropic.APIConnectionError, anthropic.APITimeoutError) as error:  # asked again on the next run
            missed += 1
            print(f"{item['work']}: {type(error).__name__}, left for the next run", flush=True)
            continue
        usage = message.usage.to_dict()
        cost = anthropic_client.cost_usd(MODEL, usage.get('input_tokens') or 0, usage.get('output_tokens') or 0)
        at = datetime.now(UTC).isoformat(timespec='seconds')
        open_store(item['knowledge_base']).append_ledger({'at': at, 'cell': f'SUMMARY-{MODEL}', 'cost_usd': cost, 'kind': 'summary',
                                                          'mode': 'standard', 'model': MODEL, 'provider': 'anthropic',
                                                          'reading_key': item['input_sha256'], 'result_class': message.stop_reason})
        if message.stop_reason == 'end_turn' and (line := clean(anthropic_client.answer_text(message))):
            kept[item['knowledge_base']][item['work']] = {'summary': line, 'by': MODEL, 'at': at[:10],
                                                          'input_sha256': item['input_sha256']}
        if number % 25 == 0 or number == len(todo):
            for base in FILES:
                if kept[base]:
                    write(base, kept[base])
            print(f'{number}/{len(todo)}', flush=True)
    for base in FILES:
        if kept[base]:
            write(base, kept[base])
    print(f'done; {missed} left for the next run' if missed else 'done')
    return 0


if __name__ == '__main__':
    sys.exit(main())
