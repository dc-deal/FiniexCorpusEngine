"""Presentation MathML → LaTeX, for formulas a publisher ships as MathML (84.a, the EPUB review of 5 Dec 2026).

Some EPUBs set each formula as an image and keep the formula's MathML beside it in a comment (one book: 2,321 of its 2,662
images), others set MathML in the text with an alt text that is spoken words ("StartFraction … Over …") rather than LaTeX.
Both are the publisher's own formula, exact where a model reading an image is not; this module writes it as the LaTeX the
rest of the pipeline speaks (`\\( … \\)` in a line, as a PDF page's reading writes it).

Checked first (framework first): `mathml-to-latex` 1.5.0 (npm, MIT, May 2025), bundled and run in the project's mini-racer,
gave back 86.3 % of that book's formulas exactly (canonical tokens of KaTeX's rendering against the source's); it wraps a
scripted base in parentheses it does not have (220 formulas: `\\left(\\overset{\\sim}{w}\\right)_{i}` for w̃ᵢ), sets a
bevelled fraction stacked, and writes `&` outside an array, `\\euro`, `\\hdots` and `\\left{`, which KaTeX refuses (5 %).
`mml2tex` (PyPI) has one release, 0.1.0. MathML's presentation elements are few, and every formula this module writes is
checked by the same round trip before it is served (`verified`), so a formula it gets wrong keeps its image.
"""

import re
import unicodedata

from bs4 import BeautifulSoup, Comment, NavigableString, Tag

# Characters a formula prints that KaTeX knows by a command; anything else outside ASCII goes in \text{}.
SYMBOLS = {
    '×': '\\times', '·': '\\cdot', '⋅': '\\cdot', '∙': '\\cdot', '−': '-', '–': '-', '—': '-', '‐': '-', '∗': '*',
    '≤': '\\le', '≥': '\\ge', '⩽': '\\le', '⩾': '\\ge', '≠': '\\ne', '≈': '\\approx', '≅': '\\cong', '≡': '\\equiv',
    '∼': '\\sim', '≃': '\\simeq', '∝': '\\propto', '±': '\\pm', '∓': '\\mp', '÷': '\\div', '∘': '\\circ',
    '∑': '\\sum', '∏': '\\prod', '∫': '\\int', '∮': '\\oint', '√': '\\surd', '∞': '\\infty', '∂': '\\partial',
    '∇': '\\nabla', '∈': '\\in', '∉': '\\notin', '⊂': '\\subset', '⊆': '\\subseteq', '∪': '\\cup', '∩': '\\cap',
    '∀': '\\forall', '∃': '\\exists', '¬': '\\neg', '∧': '\\wedge', '∨': '\\vee', '→': '\\to', '←': '\\leftarrow',
    '↔': '\\leftrightarrow', '⇒': '\\Rightarrow', '⇐': '\\Leftarrow', '⇔': '\\Leftrightarrow', '↑': '\\uparrow',
    '↓': '\\downarrow', '…': '\\dots', '⋯': '\\cdots', '⋮': '\\vdots', '⋱': '\\ddots', '′': "'", '″': "''", '‴': "'''",
    '∣': '|', '∥': '\\|', '‖': '\\|', '⟨': '\\langle', '⟩': '\\rangle', '〈': '\\langle', '〉': '\\rangle',
    '⌊': '\\lfloor', '⌋': '\\rfloor', '⌈': '\\lceil', '⌉': '\\rceil', '∅': '\\emptyset', '°': '^{\\circ}',
    '⊗': '\\otimes', '⊕': '\\oplus', '★': '\\star', '⋆': '\\star', '∖': '\\setminus', 'ℓ': '\\ell', '∠': '\\angle',
    'ℝ': '\\mathbb{R}', 'ℕ': '\\mathbb{N}', 'ℤ': '\\mathbb{Z}', '%': '\\%', '&': '\\&', '#': '\\#', '$': '\\$',
    '_': '\\_', '{': '\\{', '}': '\\}', '\\': '\\backslash', '^': '\\hat{}', '~': '\\sim', '€': '\\text{€}',
    '£': '\\text{£}', '¥': '\\text{¥}',
}
GREEK = {chr(code): name for code, name in zip(range(0x3B1, 0x3CA), (
    'alpha', 'beta', 'gamma', 'delta', 'epsilon', 'zeta', 'eta', 'theta', 'iota', 'kappa', 'lambda', 'mu', 'nu', 'xi',
    'omicron', 'pi', 'rho', 'varsigma', 'sigma', 'tau', 'upsilon', 'phi', 'chi', 'psi', 'omega'))}
GREEK.update({'Γ': 'Gamma', 'Δ': 'Delta', 'Θ': 'Theta', 'Λ': 'Lambda', 'Ξ': 'Xi', 'Π': 'Pi', 'Σ': 'Sigma',
              'Υ': 'Upsilon', 'Φ': 'Phi', 'Ψ': 'Psi', 'Ω': 'Omega', 'ϕ': 'phi', 'ϵ': 'epsilon', 'ϑ': 'vartheta',
              'ς': 'varsigma', 'ϱ': 'varrho', 'ϖ': 'varpi'})
GREEK.pop('ο', None)  # omicron is an o
# An accent a script holds alone, by the command that sets it over (or under) its base.
OVER_ACCENTS = {**dict.fromkeys(('^', 'ˆ', '\u0302'), '\\hat'), **dict.fromkeys(('~', '˜', '\u0303', '∼'), '\\tilde'),
                **dict.fromkeys(('¯', '‾', '\u0304', '\u0305', '_', 'ˉ', '―', '−', '-'), '\\overline'),
                **dict.fromkeys(('→', '\u20d7'), '\\vec'), **dict.fromkeys(('˙', '\u0307', '.', '⋅', '·'), '\\dot'),
                **dict.fromkeys(('¨', '\u0308'), '\\ddot'), **dict.fromkeys(('ˇ', '\u030c'), '\\check'),
                **dict.fromkeys(('˘', '\u0306'), '\\breve'), **dict.fromkeys(('⏞', '︷'), '\\overbrace')}
UNDER_ACCENTS = {**dict.fromkeys(('⏟', '︸'), '\\underbrace'),
                 **dict.fromkeys(('¯', '‾', '_', '\u0332', '―', '−', '-'), '\\underline')}
INVISIBLE = {'\u2061', '\u2062', '\u2063', '\u2064', '\u200b', '\u200c', '\u200d', '\ufeff'}
FUNCTIONS = {'sin', 'cos', 'tan', 'cot', 'sec', 'csc', 'log', 'ln', 'lg', 'exp', 'lim', 'max', 'min', 'sup', 'inf',
             'det', 'dim', 'ker', 'deg', 'gcd', 'arg', 'sinh', 'cosh', 'tanh', 'Pr', 'arcsin', 'arccos', 'arctan'}
SKIPPED = {'annotation', 'annotation-xml', 'none', 'mprescripts', 'maligngroup', 'malignmark'}
TEXT_ESCAPES = str.maketrans({'\\': '\\textbackslash{}', '{': '\\{', '}': '\\}', '%': '\\%', '$': '\\$', '&': '\\&',
                              '#': '\\#', '_': '\\_', '^': '\\textasciicircum{}', '~': '\\textasciitilde{}'})
_COMMAND_END = re.compile(r'\\[A-Za-z]+$')


def _name(tag: Tag) -> str:
    return tag.name.split(':')[-1].lower()


def _children(tag: Tag) -> list[Tag]:
    return [child for child in tag.children if isinstance(child, Tag) and _name(child) not in SKIPPED]


def _join(parts: list[str]) -> str:
    """Pieces of LaTeX in a row, a space only where a command's name would run into the next letter (\\alpha b)."""
    out = ''
    for part in parts:
        if not part:
            continue
        if _COMMAND_END.search(out) and part[0].isalpha():
            out += ' '
        out += part
    return out


def _char(char: str, upright: bool = False) -> str:
    if char in INVISIBLE or unicodedata.category(char) in ('Zs', 'Cf', 'Cc'):
        return ''
    if char in GREEK:
        return '\\' + GREEK[char]
    if char in SYMBOLS:
        return SYMBOLS[char]
    if char.isascii():
        return f'\\mathrm{{{char}}}' if upright and char.isalpha() else char
    return f'\\text{{{char}}}'


def _chars(text: str, upright: bool = False) -> str:
    return _join([_char(char, upright) for char in unicodedata.normalize('NFC', text)])


def _group(latex: str) -> str:
    """A piece as one argument: braced unless it is a single character (`x_\\max` is refused, `x_{\\max}` is not)."""
    return latex if len(latex) == 1 else '{' + latex + '}'


def _mi(tag: Tag) -> str:
    text = tag.get_text().strip()
    variant = (tag.get('mathvariant') or '').lower()
    if not text:
        return ''
    if len(text) > 1 and text.isascii() and text.isalpha():
        if text in FUNCTIONS:
            return '\\' + text
        if variant in ('italic',):
            return _chars(text)
        return f'\\mathrm{{{text}}}' if variant != 'bold' else f'\\mathbf{{{text}}}'
    latex = _chars(text, upright=variant == 'normal' and len(text) == 1)
    if variant in ('bold', 'bold-italic') and text.isascii():
        return f'\\mathbf{{{text}}}' if variant == 'bold' else f'\\boldsymbol{{{text}}}'
    return latex


def _mtext(tag: Tag) -> str:
    text = ' '.join(tag.get_text().split())
    if not text:
        return '\\ '
    return '\\text{' + text.translate(TEXT_ESCAPES) + '}'


def _fenced(tag: Tag) -> str:
    separators = ''.join((tag.get('separators', ',') or '').split())
    parts = [_chars(tag.get('open', '('))]
    for index, kid in enumerate(_children(tag)):
        if index and separators:
            parts.append(_chars(separators[min(index - 1, len(separators) - 1)]))
        parts.append(convert(kid))
    parts.append(_chars(tag.get('close', ')')))
    return _join(parts)


def _accent(script: Tag, table: dict) -> str | None:
    return table.get(''.join(script.get_text().split()))


def _scripted(tag: Tag, name: str) -> str:
    kids = _children(tag)
    if not kids:
        return ''
    base = convert(kids[0])
    if name == 'mover' and len(kids) > 1 and (accent := _accent(kids[1], OVER_ACCENTS)):
        return f'{accent}{{{base}}}'
    if name == 'munder' and len(kids) > 1 and (accent := _accent(kids[1], UNDER_ACCENTS)):
        return f'{accent}{{{base}}}'
    if name == 'munderover' and len(kids) > 2 and (accent := _accent(kids[1], UNDER_ACCENTS)) and accent == '\\underbrace':
        return f'\\underbrace{{{base}}}_{_group(convert(kids[2]))}'
    if name == 'munder' and len(kids) > 1 and _accent(kids[0], UNDER_ACCENTS) == '\\underbrace':
        return f'\\underbrace{{\\phantom{{x}}}}_{_group(convert(kids[1]))}'
    sub = sup = None
    if name in ('msub', 'munder'):
        sub = kids[1] if len(kids) > 1 else None
    elif name in ('msup', 'mover'):
        sup = kids[1] if len(kids) > 1 else None
    else:
        sub, sup = (kids[1] if len(kids) > 1 else None), (kids[2] if len(kids) > 2 else None)
    if not (len(base) == 1 or re.fullmatch(r'\\[A-Za-z]+(?:\{[^{}]*\})?', base)):
        base = '{' + base + '}'
    out = base
    if sub is not None and (latex := convert(sub)):
        out += '_' + _group(latex)
    if sup is not None and (latex := convert(sup)):
        out += ("'" * latex.count("'")) if set(latex) == {"'"} else '^' + _group(latex)
    return out


def _table(tag: Tag) -> str:
    rows = []
    width = 1
    for row in _children(tag):
        cells = _children(row)
        if _name(row) == 'mlabeledtr':
            cells = cells[1:]
        rows.append([convert(cell) for cell in cells])
        width = max(width, len(cells))
    body = ' \\\\ '.join(' & '.join(row) for row in rows)
    return '\\begin{array}{' + 'l' * width + '}' + body + '\\end{array}'


def convert(node) -> str:
    """One MathML element (or a whole `math`) as LaTeX, without delimiters."""
    if isinstance(node, Comment):
        return ''
    if isinstance(node, NavigableString):
        return _chars(str(node).strip())
    name = _name(node)
    kids = _children(node)
    if name in SKIPPED:
        return ''
    if name == 'mi':
        return _mi(node)
    if name == 'mn':
        return _chars(node.get_text().strip())
    if name == 'mo':
        return _chars(node.get_text().strip())
    if name == 'ms':
        return _mtext(node)
    if name == 'mtext':
        return _mtext(node)
    if name == 'mspace':
        return ''
    if name in ('msub', 'msup', 'msubsup', 'munder', 'mover', 'munderover'):
        return _scripted(node, name)
    if name == 'mfrac':
        if len(kids) < 2:
            return _join([convert(kid) for kid in kids])
        numerator, denominator = convert(kids[0]), convert(kids[1])
        if (node.get('linethickness') or '').strip() in ('0', '0px', '0pt', '0em'):
            return f'\\genfrac{{}}{{}}{{0pt}}{{}}{{{numerator}}}{{{denominator}}}'
        return f'\\frac{{{numerator}}}{{{denominator}}}'
    if name == 'msqrt':
        return '\\sqrt{' + _join([convert(kid) for kid in kids]) + '}'
    if name == 'mroot':
        return f'\\sqrt[{convert(kids[1])}]{{{convert(kids[0])}}}' if len(kids) >= 2 else ''
    if name == 'mfenced':
        return _fenced(node)
    if name == 'mtable':
        return _table(node)
    if name == 'mphantom':
        return ''
    if name == 'semantics':
        return convert(kids[0]) if kids else ''
    if name == 'maction':
        return convert(kids[0]) if kids else ''
    return _join([convert(kid) for kid in node.children if isinstance(kid, (Tag, NavigableString))])


def to_latex(mathml: str) -> str:
    """A `math` element's LaTeX, without delimiters; '' where it holds nothing."""
    soup = BeautifulSoup(mathml, 'html.parser')
    root = next((tag for tag in soup.find_all(True) if _name(tag) == 'math'), soup)
    return re.sub(r'\s+', ' ', convert(root)).strip()  # one space at most, as a text's walker would leave it


def is_block(mathml: str) -> bool:
    """Whether a formula stands as a block of its own (`display="block"`), as its source sets it."""
    return re.search(r'<(?:\w+:)?math\b[^>]*\bdisplay\s*=\s*["\']block', mathml) is not None
