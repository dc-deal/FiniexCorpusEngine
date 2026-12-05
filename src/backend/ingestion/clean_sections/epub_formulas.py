"""A publisher's formulas in an EPUB, served as verified LaTeX (84.a, the EPUB review of 5 Dec 2026).

Where a book keeps a formula's MathML (live in the text, or in a comment beside the image that sets it), the formula is the
publisher's own, and no reader needs to look at its image. Each is written as LaTeX (`mathml_latex`) and served only where
the round trip holds: KaTeX renders the LaTeX, and its canonical tokens equal the source MathML's
(`reader_scoring.canonical_math`, the measure phase 1 held readers to). A formula that fails keeps its image, or its alt
text where it stood live. Measured on the held EPUBs that carry MathML: 2,458 of 2,482 formulas hold (99.0 %); the rest
are a euro sign KaTeX's strict mode refuses (20) and an i with a diaeresis (4).

The round trip needs KaTeX in a child process, so its verdicts are kept in a cache keyed by the MathML's sha256 and the
converter's version (`CONVERTER_VERSION`); a book's first load verifies what the cache lacks in one call, every later load
reads the cache. The cache is local state beside the pipeline's other files, never in a repository: it holds formulas of
licensed books.
"""

import hashlib
import json
import os
import re
import tempfile
from dataclasses import dataclass
from pathlib import Path

from backend.ingestion.clean_sections import mathml_latex

CONVERTER_VERSION = 2  # raise it with any change to mathml_latex: every formula is verified again (2: whitespace collapsed)
# The MathML a book keeps in a comment right after the image that sets it (one publisher's export does this for every
# formula), and MathML standing live in the text.
COMMENTED = re.compile(r'^\s*(<(?:\w+:)?math\b.*</(?:\w+:)?math>)\s*$', re.S)


@dataclass(frozen=True)
class Formula:
    latex: str
    block: bool  # it stands as a block of its own (`display="block"`)


def key(mathml: str) -> str:
    return hashlib.sha256(mathml.encode('utf-8')).hexdigest()


def commented_mathml(text: str) -> str | None:
    """The MathML a comment holds, where it holds nothing else."""
    found = COMMENTED.match(text)
    return found.group(1) if found else None


def verify(items: list[tuple[str, str]]) -> list[bool]:
    """For each (MathML, LaTeX): whether KaTeX renders the LaTeX and its canonical tokens equal the MathML's."""
    from backend.conversion.checks import katex_check  # a child process with V8: only where something is to verify
    from backend.conversion.measurement import reader_scoring

    rendered = katex_check.check_many([(latex, True) for _, latex in items])
    return [done.ok and bool(latex) and reader_scoring.canonical_math(done.mathml) == reader_scoring.canonical_math(mathml)
            for (mathml, latex), done in zip(items, rendered)]


# Formulas read from a book's images where it keeps no MathML (84.a step 2, 3.a): by the image's sha256, its LaTeX and how
# it was confirmed, "two readers agree" (two local readers' canonical tokens equal: 97.7 % exact where measured against a
# publisher's own formulas) or "the judge passed it" (the readers differed and the formula judge found it right). Written by
# the run that read them, read here; a book's images held nowhere in it stay images.
READ_HOW = ('two readers agree', 'the judge passed it')


@dataclass(frozen=True)
class ReadFormula:
    latex: str
    how: str


def read_formulas(store: Path | None) -> dict[str, ReadFormula]:
    """The formulas read from images and confirmed, by the image's sha256; {} where there is no store."""
    if store is None or not store.exists():
        return {}
    try:
        data = json.loads(store.read_text(encoding='utf-8'))
    except (OSError, ValueError):
        return {}
    return {digest: ReadFormula(entry['latex'], entry['how']) for digest, entry in (data.get('formulas') or {}).items()
            if entry.get('how') in READ_HOW and entry.get('latex')}


class Formulas:
    """The verified formulas of one book, read from the cache and completed in one call for what it lacks."""

    def __init__(self, mathmls: list[str], cache: Path | None):
        self.cache = cache
        stored = self._read()
        wanted = {key(mathml): mathml for mathml in mathmls}
        missing = [(digest, mathml) for digest, mathml in wanted.items() if digest not in stored]
        if missing:
            latexes = [mathml_latex.to_latex(mathml) for _, mathml in missing]
            verdicts = verify([(mathml, latex) for (_, mathml), latex in zip(missing, latexes)])
            new = {digest: {'latex': latex, 'ok': ok} for (digest, _), latex, ok in zip(missing, latexes, verdicts)}
            stored.update(new)
            self._write(new)
        self.entries = {digest: stored[digest] for digest in wanted}
        self.blocks = {digest: mathml_latex.is_block(mathml) for digest, mathml in wanted.items()}

    def get(self, mathml: str) -> Formula | None:
        """The formula as LaTeX where the round trip held; None where it did not, so the source keeps what it shows."""
        entry = self.entries.get(key(mathml))
        return Formula(entry['latex'], self.blocks[key(mathml)]) if entry and entry['ok'] else None

    def _read(self) -> dict:
        if self.cache is None or not self.cache.exists():
            return {}
        try:
            data = json.loads(self.cache.read_text(encoding='utf-8'))
        except (OSError, ValueError):
            return {}
        return data.get('formulas', {}) if data.get('converter') == CONVERTER_VERSION else {}

    def _write(self, new: dict) -> None:
        """Merged into what is on disk now (another process may have added some), written whole or not at all."""
        if self.cache is None:
            return
        merged = {**self._read(), **new}
        self.cache.parent.mkdir(parents=True, exist_ok=True)
        handle, temporary = tempfile.mkstemp(dir=self.cache.parent, suffix='.tmp')
        with os.fdopen(handle, 'w', encoding='utf-8') as out:
            json.dump({'converter': CONVERTER_VERSION, 'formulas': merged}, out, ensure_ascii=False)
        os.replace(temporary, self.cache)
