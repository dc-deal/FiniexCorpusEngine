"""HTML sources → cleaned sections, one per heading, each with a link to its exact place.

A small hand-written walker is used here rather than LangChain's `HTMLHeaderTextSplitter`,
because the splitter keeps a heading's *text* but drops its *id*. The id is what a citation links
to (`…#Definition`), and heading texts repeat within a source (SRE has many "Conclusion"s), so the
id cannot be recovered from the text afterwards.

Each site is described by a profile: where its content sits, what is noise, and how a section is
anchored. Which profile a source uses is set in the catalog (`html_profile`). What counts as noise
was measured in phase 1.
"""

import re
from dataclasses import dataclass, field
from pathlib import Path
from urllib.parse import quote

from bs4 import BeautifulSoup, CData, NavigableString, Tag

from backend.ingestion.sections import Section

# Part of every HTML source's fingerprint: raising it re-indexes the HTML sources, and only them.
# 2 (2026-09-30): Wikipedia's combined "Notes and references" heading is dropped too; its 8 chunks of
# citations took places in q02's top 10.
# 3 (2026-11-04): a heading that borrows an earlier heading's anchor links by a text fragment to itself (decision 91.a;
# one heading in the free corpus, SRE's "DevOps or SRE?", whose citations landed on the section before it).
# 4 (2026-11-10, decision 155.a): the text reads as a browser shows it. Every element's edge used to read as a space, so a
# quote said "the Sortino ratio , which" and "( m − d ) ÷ σ ,": 1,230 such spaces in the four sources. Now an inline
# element (a link, an italic word) joins its neighbours as written; a stray </br> is a line break; a formula is its LaTeX in
# \( \), or \[ \] where it stands as a block, as a PDF page's reading writes it.
LOADER_VERSION = 4

HEADINGS = ('h1', 'h2', 'h3', 'h4')
# The elements whose text is collected. Where one sits inside another, only the outer one is
# read, so a paragraph inside a list item is not counted twice.
BLOCKS = ('p', 'li', 'dd', 'dt', 'pre', 'blockquote', 'figcaption', 'tr')
# Where a browser breaks the line, and the marks it sets apart: their edges separate words; every other element joins its
# neighbours as written. A superscript or subscript keeps its edge, so a footnote mark or an exponent never fuses with the
# word before it ("Sloss 6 Edited", "1.1 6", never "Sloss6" or "1.16"). Measured before the change (decision 155.a): the
# words of every section unchanged, 1,230 spaces gone beside punctuation, 15 joins of two words, each as a browser shows it
# ("/ˈɑːrbɪtrɑːʒ/", "1/Nth", "1,000P").
EDGES = frozenset({'address', 'article', 'aside', 'blockquote', 'br', 'caption', 'dd', 'details', 'div', 'dl', 'dt',
                   'figcaption', 'figure', 'footer', 'h1', 'h2', 'h3', 'h4', 'h5', 'h6', 'header', 'hr', 'li', 'main', 'nav',
                   'ol', 'p', 'pre', 'section', 'sub', 'summary', 'sup', 'table', 'tbody', 'td', 'tfoot', 'th', 'thead', 'tr',
                   'ul'})

_SPACE = re.compile(r'\s+')
_DISPLAYSTYLE = re.compile(r'^\{\\displaystyle\s*(.*)\}$', re.S)
_STRAY_BR = re.compile(r'</br\s*>', re.I)


@dataclass
class Profile:
    """How one site's HTML is read.

    Attributes:
        content: CSS selector of the element that holds the article; the whole body if None.
        noise: CSS selectors of elements removed before anything is read.
        drop_headings: Heading ids whose section is left out (reference and link lists).
        first_heading_is_title: Treat the first heading as the document title, not a section.
    """

    content: str | None
    noise: list[str] = field(default_factory=list)
    drop_headings: set[str] = field(default_factory=set)
    first_heading_is_title: bool = False
    with_blocks: bool = False  # 83.a: give each section its blocks too (`Section.blocks`), for a view; the text is the same
    # a list inside a list item read as its own lines, each item with its depth, rather than run into its parent's line (the
    # EPUB review of 5 Dec 2026: "Research and strategy development How do you come up with new ideas? How do you test …")
    nested_lists: bool = False


PROFILES = {
    # Wikipedia REST HTML: sections are <section> elements whose heading carries the id.
    'wikipedia': Profile(
        content=None,
        noise=['style', 'script', 'sup.mw-ref', '.mw-ref', '.navbox', '.sidebar', '.mw-editsection',
               'link', 'meta', '.hatnote'],
        drop_headings={'References', 'External_links', 'See_also', 'Further_reading', 'Notes',
                       'Notes_and_references', 'Bibliography', 'Citations', 'Sources', 'Footnotes'},
    ),
    # sre.google: the chapter sits in div#maia-main; headings are anchored by their <section id>.
    'sre': Profile(
        content='#maia-main',
        noise=['script', 'style', '.footer', 'nav'],
        first_heading_is_title=True,
    ),
    # Project Gutenberg: licence header and footer, the contents list, and the print edition's
    # page numbers (308 of them) that are interleaved with the text.
    'gutenberg': Profile(
        content=None,
        noise=['#pg-header', '#pg-footer', 'section.pg-boilerplate', 'span.pagenum', '.transnote',
               'script', 'style'],
        drop_headings={'CONTENTS', 'pg-header-heading'},
        first_heading_is_title=True,
    ),
    # martin.kleppmann.com: the post is div#content, without sub-headings.
    'kleppmann': Profile(
        content='#content',
        noise=['script', 'style', '#comments', '.comments'],
        first_heading_is_title=True,
    ),
}


def prepared(html: str) -> str:
    """A document as a browser reads it: a stray `</br>` is a line break (SRE has nine). html.parser drops it, and the words
    on either side would fuse ("Winkel" and "Edited by")."""
    return _STRAY_BR.sub('<br>', html)


LISTS = frozenset({'ul', 'ol'})


def _collect(node: Tag, out: list[str], skip: frozenset = frozenset()) -> None:
    for child in node.children:
        if isinstance(child, Tag):
            if id(child) in skip:
                continue
            edge = child.name in EDGES
            if edge:
                out.append(' ')
            _collect(child, out, skip)
            if edge:
                out.append(' ')
        elif type(child) in (NavigableString, CData):  # the strings get_text reads: no comment, doctype or declaration
            out.append(str(child))


def _words(element: Tag, skip: frozenset = frozenset()) -> str:
    out: list[str] = []
    _collect(element, out, skip)
    return _SPACE.sub(' ', ''.join(out)).strip()


def text_of(element: Tag, skip: frozenset = frozenset()) -> str:
    """The readable text of an element as a browser shows it (`EDGES`); table rows as cells joined by ' | '. The elements in
    `skip` (by `id`) are left out with their text: a list item's own lists, where their items are read as lines of their own."""
    if element.name == 'tr':
        cells = [_words(cell) for cell in element.find_all(['td', 'th'])]
        return ' | '.join(cell for cell in cells if cell)
    return _words(element, skip)


BLOCK_KINDS = {'p': 'paragraph', 'li': 'list_item', 'dd': 'definition', 'dt': 'term', 'pre': 'code', 'blockquote': 'quote',
               'figcaption': 'caption', 'tr': 'row'}
# `formula`: a publisher's formula, set by the EPUB loader as its delimited LaTeX (84.a), a run of its own for a view's KaTeX
STYLES = (('strong', 'bold'), ('b', 'bold'), ('em', 'italic'), ('i', 'italic'), ('sup', 'sup'), ('sub', 'sub'), ('code', 'code'),
          ('formula', 'math'))
# 83.a, F1 (line 2's finding, 5 Dec 2026): a publisher's export may set its emphasis in classed spans (span.Strong,
# span.Emphasis, span.Superscript; one book holds about 2,200 of them and not one <em>), so a class that names a style
# styles its run too. "subscript" and "superscript" only as whole words of the class, never "sub" or "sup" alone, which
# would take a "subtitle" for a subscript.
CLASS_STYLES = ((re.compile(r'strong|bold', re.I), 'bold'), (re.compile(r'emphasis|italic', re.I), 'italic'),
                (re.compile(r'superscript', re.I), 'sup'), (re.compile(r'subscript', re.I), 'sub'))
STYLE_ORDER = ('math', 'bold', 'italic', 'sup', 'sub', 'code')


def link_of(string, element: Tag) -> str | None:
    """The link a piece of an element's text stands in, where it points inside the source (a fragment, with or without a
    file): a footnote's mark, a cross reference, an index entry. A link to the web is no place in the source."""
    for parent in string.parents:
        if parent is element or not isinstance(parent, Tag):
            return None
        href = parent.get('href') if parent.name == 'a' else None
        if href:
            return href if '#' in href and not href.split('#', 1)[0].startswith(('http:', 'https:', 'mailto:', 'ftp:')) else None
    return None


def style_of(string, element: Tag) -> str | None:
    """The style of one piece of an element's text: from the tags and the classes between it and the element."""
    found = set()
    for parent in string.parents:
        if parent is element or not isinstance(parent, Tag):
            break
        found.update(name for tag, name in STYLES if parent.name == tag)
        for name in parent.get('class') or []:
            found.update(style for pattern, style in CLASS_STYLES if pattern.search(name))
    return next((name for name in STYLE_ORDER if name in found), None)


def _skipped(string, element: Tag, skip: frozenset) -> bool:
    """Whether a piece of text stands inside an element in `skip` (by `id`), below `element`."""
    for parent in string.parents:
        if parent is element:
            return False
        if id(parent) in skip:
            return True
    return False


def own_lists(item: Tag) -> frozenset:
    """The lists standing directly in a list item, by `id`: read as lines of their own where a profile reads nested lists."""
    return frozenset(id(child) for child in item.children if isinstance(child, Tag) and child.name in LISTS)


def nested_item(element: Tag) -> bool:
    """Whether an element is an item of a list that stands directly in a list item which is itself read as a line: such an
    item is a line of its own where a profile reads nested lists. An item of a list inside a table cell or a paragraph is
    not, since its holder reads it whole."""
    holder = element.find_parent(BLOCKS)
    if element.name != 'li' or holder is None or holder.name != 'li':
        return False
    parent = element.parent
    if parent is None or parent.name not in LISTS or parent.parent is not holder:
        return False
    return holder.find_parent(BLOCKS) is None or nested_item(holder)


def styled_runs(element: Tag, skip: frozenset = frozenset()) -> list[dict]:
    """An element's text as runs of one style each (bold, italic, sup, sub, code, or none), whitespace collapsed and
    neighbouring runs of one style joined: what a view needs to set the text as the book does, never its markup (83.a)."""
    runs: list[dict] = []
    for string in element.find_all(string=True):
        if type(string) not in (NavigableString, CData) or (skip and _skipped(string, element, skip)):
            continue
        text = _SPACE.sub(' ', str(string))
        if not text.strip() and not runs:
            continue
        style = style_of(string, element)
        href = link_of(string, element)
        read = style == 'math' and string.parent is not None and string.parent.get('data-source') == 'read'
        if runs and runs[-1]['style'] == style and style != 'math' and runs[-1].get('href') == href:  # a formula alone
            runs[-1]['text'] += text
        else:
            runs.append({'text': text, 'style': style, **({'href': href} if href else {}), **({'read': True} if read else {})})
    if runs:
        runs[0]['text'] = runs[0]['text'].lstrip()
        runs[-1]['text'] = runs[-1]['text'].rstrip()
    return [run for run in runs if run['text']]


# A paragraph set as code (5 Dec 2026: one book sets each listing as <p class="programlisting">, its lines broken by <br/> and
# indented by no-break spaces), read as the code it is.
CODE_CLASS = re.compile(r'^(?:programlisting|sourcecode|source-code|code-?block|code-?listing)$', re.I)
# A paragraph that opens with a typed bullet is an item of a list the book set as paragraphs (5 Dec 2026: two books, 89 such
# paragraphs, classed "bullet", "bull", "bulletbot"); a dash is left alone, since it opens a quote's source as often.
TYPED_BULLET = re.compile(r'^\s*[•▪◦‣●○■□]\s*')
_CODE_SPACE = re.compile(r'[ \t\r\n\f]+')


def _span(cell: Tag, name: str) -> int:
    try:
        return max(int(cell.get(name) or 1), 1)
    except ValueError:  # "2px" or the like: the cell spans one
        return 1


def code_runs(element: Tag) -> list[dict]:
    """A code block's text as it is set, for a view (5 Dec 2026): its line breaks and indentation kept, where a block's line
    in the section's text runs them together. In <pre> the text is taken as written; in a paragraph set as code, a <br> breaks
    the line and a no-break space indents it. A token's own <code> is no style inside code; bold and italic stay."""
    preformatted = element.name == 'pre' or element.find_parent('pre') is not None
    runs: list[dict] = []
    for node in element.descendants:
        if isinstance(node, Tag):
            if node.name != 'br':
                continue
            piece, style = '\n', None
        elif type(node) in (NavigableString, CData):
            piece = str(node) if preformatted else _CODE_SPACE.sub(' ', str(node))
            style = style_of(node, element)
            style = None if style == 'code' else style
        else:
            continue
        piece = piece.replace('\xa0', ' ')
        if runs and runs[-1]['style'] == style:
            runs[-1]['text'] += piece
        else:
            runs.append({'text': piece, 'style': style})
    if runs:
        runs[0]['text'] = runs[0]['text'].lstrip('\r\n')
        runs[-1]['text'] = runs[-1]['text'].rstrip()
    return [run for run in runs if run['text']]


def block_of(element: Tag, text: str, skip: frozenset = frozenset()) -> dict:
    """One block of a section, for a view (83.a): its kind, its text (the very line of the section's text) and its runs; a
    table row with its cells, header or not, their column and row spans, empty ones kept so the grid stands; a list item
    with whether its list is numbered and how deep it stands (1 in a list of its own, 2 in a list inside an item); code
    with its lines; a paragraph that opens with a typed bullet as the list item it is, the bullet left to the view."""
    kind = BLOCK_KINDS.get(element.name, 'paragraph')
    if kind == 'paragraph' and any(CODE_CLASS.match(name) for name in element.get('class') or []):
        kind = 'code'
    block = {'kind': kind, 'text': text}
    if element.name == 'tr':
        block['cells'] = [{'text': _words(cell), 'header': cell.name == 'th', 'runs': styled_runs(cell),
                           'colspan': _span(cell, 'colspan'), 'rowspan': _span(cell, 'rowspan')}
                          for cell in element.find_all(['td', 'th'])]
    elif kind == 'code':
        block['runs'] = code_runs(element)
    else:
        block['runs'] = styled_runs(element, skip)
    if element.name == 'li':
        holder = element.find_parent(['ol', 'ul'])
        block['numbered'] = holder is not None and holder.name == 'ol'
        block['level'] = 1 + len(element.find_parents('li'))
    elif kind == 'paragraph' and TYPED_BULLET.match(text) and block['runs']:
        block['kind'], block['numbered'], block['level'] = 'list_item', False, 1
        first = block['runs'][0]
        first['text'] = TYPED_BULLET.sub('', first['text'], count=1)
        block['runs'] = [run for run in block['runs'] if run['text']]
    return block


def latex_of(math: Tag) -> str:
    """A MathML element's LaTeX: Wikipedia supplies it in `alttext`, wrapped in {\\displaystyle …}."""
    alt = math.get('alttext', '').strip()
    match = _DISPLAYSTYLE.match(alt)
    return match.group(1).strip() if match else alt


def delimited(latex: str, block: bool) -> str:
    """A formula as a PDF page's reading writes it: \\( … \\) in the line, \\[ … \\] standing as a block, set apart."""
    return f' \\[ {latex} \\] ' if block else f'\\({latex}\\)'


def replace_math(soup: BeautifulSoup) -> None:
    """Replace MathML with its LaTeX source.

    Read as plain text, a formula becomes a jumble of its glyphs. Wikipedia supplies each formula's
    LaTeX in `alttext`, e.g. S_{a}={\\frac {E[R_{a}-R_{b}]}{\\sigma _{a}}}.
    """
    for math in soup.find_all('math'):
        latex = latex_of(math)
        math.replace_with(delimited(latex, math.get('display') == 'block') if latex else ' ')


def anchor_of(heading: Tag) -> str | None:
    """A heading's link target: its own id, else the id of the section that encloses it."""
    if heading.get('id'):
        return heading['id']
    section = heading.find_parent('section')
    return section.get('id') if section is not None and section.get('id') else None


def borrows_anchor(heading: Tag) -> bool:
    """Whether a heading links by an id that belongs to an earlier heading: it has none of its own and is not the first
    heading of the section whose id it takes, so its link would land one section early (decision 91.a)."""
    if heading.get('id'):
        return False
    section = heading.find_parent('section')
    return section is not None and bool(section.get('id')) and section.find(HEADINGS) is not heading


def text_fragment(text: str) -> str:
    """A text directive that takes a browser to this text (URL fragment text directives, supported by current Chrome, Edge,
    Safari and Firefox). '-', '&' and ',' mean something inside a directive, so they are encoded with the rest."""
    return ':~:text=' + quote(text, safe='').replace('-', '%2D')


def drop_sections(root: Tag, heading_ids: set[str]) -> list[str]:
    """Remove the sections whose heading id is listed, with everything under them.

    Where the heading opens a <section> (Wikipedia), the whole element goes, subsections
    included. Otherwise (Gutenberg), the heading goes with its following siblings up to the next
    heading of the same level.

    Returns:
        The ids that were dropped, for the report.
    """
    dropped = []
    for heading in root.find_all(HEADINGS):
        # A heading inside a section removed earlier in this loop is already gone.
        if heading.decomposed or heading.get('id') not in heading_ids:
            continue
        dropped.append(heading['id'])
        container = heading.find_parent('section')
        if container is not None and container.find(HEADINGS) is heading:
            container.decompose()
            continue
        for sibling in list(heading.find_next_siblings()):
            if sibling.name == heading.name or (isinstance(sibling, Tag) and sibling.find(heading.name)):
                break
            sibling.decompose()
        heading.decompose()
    return dropped


def parse_sections(html: str, profile: Profile, source_id: str, base_url: str,
                   document_title: str) -> list[Section]:
    """Cut one HTML document into sections at its headings.

    Args:
        html: The document.
        profile: How this site is read.
        source_id: The catalog id.
        base_url: The address citations link to; the anchor is appended.
        document_title: The outermost heading (article or book title).

    Returns:
        The sections in document order, numbered from 0 within this document.
    """
    soup = BeautifulSoup(prepared(html), 'html.parser')
    for selector in profile.noise:
        for element in soup.select(selector):
            element.decompose()
    replace_math(soup)
    root = soup.select_one(profile.content) if profile.content else (soup.body or soup)
    if root is None:
        raise ValueError(f'{source_id}: content element {profile.content!r} not found')
    drop_sections(root, profile.drop_headings)

    title = document_title
    sections: list[Section] = []
    stack: list[tuple[int, str]] = []  # the open headings, (level, text)
    anchor, parts, borrowed = None, [], False
    blocks: list[dict] = []
    first_heading = True
    placed: dict[int, tuple[int, int]] = {}  # an element read as a block or a heading, by id(): (section, block)
    waiting: list[Tag] = []  # headings whose section has no block yet: they point to the next block read

    def flush():
        if parts:
            path = [title] + [text for _, text in stack]
            url = f'{base_url}#{anchor}' if anchor else base_url
            if borrowed:  # the anchor is an earlier heading's: the text fragment takes the reader to this one
                url += text_fragment(path[-1])
            sections.append(Section(source_id, len(sections), path, '\n'.join(parts), url=url, anchor=anchor,
                                    blocks=list(blocks) if profile.with_blocks else None))

    for element in root.find_all(HEADINGS + BLOCKS):
        if element.name in HEADINGS:
            waiting.append(element)
            if first_heading and profile.first_heading_is_title:
                title = text_of(element) or title
                first_heading = False
                continue
            first_heading = False
            flush()
            level = int(element.name[1])
            while stack and stack[-1][0] >= level:
                stack.pop()
            stack.append((level, text_of(element)))
            anchor, parts, borrowed = anchor_of(element), [], borrows_anchor(element)
            blocks = []
            continue
        if element.find_parent(BLOCKS) is not None and not (profile.nested_lists and nested_item(element)):
            continue
        skip = own_lists(element) if profile.nested_lists and element.name == 'li' else frozenset()
        text = text_of(element, skip)
        if text:
            parts.append(text)
            if profile.with_blocks:
                for target in [*waiting, element]:
                    placed[id(target)] = (len(sections), len(blocks))
                waiting = []
                blocks.append(block_of(element, text, skip))
    flush()
    if profile.with_blocks:
        for section, ids in zip(sections, ids_by_section(root, placed, len(sections))):
            section.ids = ids
    return sections


def ids_by_section(root: Tag, placed: dict[int, tuple[int, int]], count: int) -> list[dict[str, int]]:
    """Each id of the source by the block that shows it, per section (88.a): an element read as a block or a heading is
    placed already; one inside a block is its block's; a container's (a footnote's <div id>) is the first block read inside
    or after it."""
    out: list[dict[str, int]] = [{} for _ in range(count)]
    for element in root.find_all(id=True):
        node, where = element, None
        while node is not None and where is None:
            where = placed.get(id(node))
            node = node.parent
        if where is None:
            following = element.find_next(lambda tag: id(tag) in placed)
            where = placed.get(id(following)) if following is not None else None
        if where is not None and where[0] < count:
            out[where[0]].setdefault(element['id'], where[1])
    return out


def wikipedia_permalink(title: str, revision: int | None) -> str:
    base = 'https://en.wikipedia.org/w/index.php?title='
    return f'{base}{title}&oldid={revision}' if revision else f'https://en.wikipedia.org/wiki/{title}'


def load_html_sections(source: dict, manifest: dict, root: Path) -> list[Section]:
    """Load every file of one HTML source into sections, numbered across the whole source.

    Args:
        source: The catalog entry.
        manifest: The manifest's file records, keyed by path (for Wikipedia revisions).
        root: The folder the catalog's paths are relative to: `_data/` for the free sources (`DATA` in
            `backend.data_paths`).

    Returns:
        The sections of all files, in catalog order.
    """
    profile = PROFILES[source['html_profile']]
    sections: list[Section] = []
    for entry in source['files']:
        path = root / entry['path']
        html = path.read_text(encoding='utf-8')
        if source['html_profile'] == 'wikipedia':
            article = Path(entry['path']).stem
            revision = manifest.get(entry['path'], {}).get('wikipedia_revision')
            base_url, title = wikipedia_permalink(article, revision), article.replace('_', ' ')
        else:
            base_url, title = entry['url'], source['title']
        for section in parse_sections(html, profile, source['id'], base_url, title):
            section.ordinal = len(sections)
            sections.append(section)
    return sections
