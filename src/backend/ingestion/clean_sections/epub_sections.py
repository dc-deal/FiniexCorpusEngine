"""EPUB → sections, one per heading, in the book's reading order (decision 123.a, the EPUB route; the operator's P1.a, 18 Nov).

An EPUB is born-digital XHTML in a zip, so it needs no reader, no judge and no API call: the route is deterministic, and a fix
re-runs it whole under a new `LOADER_VERSION` (decision 54.a). The container names the package (OPF); the package names the
reading order (the spine) and every file; the navigation document (EPUB 3's nav, or EPUB 2's NCX) names each chapter. Each
document of the spine is cut at its headings by the HTML route's own walker (`html_sections.parse_sections`), so both
formats read text the same way.

An image stays where it stands, as the mark `IMAGE_MARK`, and is listed with its file and alt text in its section. In several
of the books the formulas are images whose alt text says nothing (18 Nov: one book with 1,506 standalone images, another
with 667 inline in the text, alt texts of five or six characters), so a route of text alone would lose them without a word. A quote shows the
gap; the search server leaves the mark out of the words its ranking sees (`Page.index_text`), so it never ranks by "image".

Checked first (framework first): EbookLib reads the same container, package and spine; it is not taken because the standard
library's zipfile and ElementTree do this in a few lines without a new dependency, and the text comes through the HTML
route's walker either way. Pandoc would need a system program, which the project does not require.
"""

import dataclasses
import hashlib
import posixpath
import re
import xml.etree.ElementTree as ElementTree
import zipfile
from dataclasses import dataclass, field
from pathlib import Path
from urllib.parse import unquote

from bs4 import BeautifulSoup, CData, Comment, NavigableString, Tag

from backend.configuration import data_paths
from backend.ingestion.clean_sections import epub_formulas, html_sections
from backend.ingestion.clean_sections.epub_formulas import Formulas
from backend.ingestion.sections import Section

# 82.a (5 Dec 2026): styled headings read as headings, an overlong section split; 3: styled spans (F1); 4 (the EPUB review of
# 5 Dec): no text dropped (h5 and h6, a table's caption, text standing beside a block in a div or an aside), a nested list's
# items each a line of its own; 5 (84.a): a formula the publisher keeps as MathML is its LaTeX, checked by a round trip, in
# place of its image; 6 (88.a): a link inside the book names the section and block it leads to, a note's mark its note;
# 7 (2.a, the operator, 5 Dec): a typesetter's proof's running heads and margin marks are dropped; 8 (84.a step 2, 3.a): a
# formula read from its image and confirmed (two readers agree, or the judge passed it) in the image's place
LOADER_VERSION = 8
IMAGE_MARK = '⟦image⟧'
# A paragraph whose class names a heading is one, where a publisher styles its headings instead of tagging them (5 Dec 2026:
# one book set every subheading as <p class="heading-3">, so each of its 30 chapters was one section, the longest 79,607
# characters; others use "Heading-6", "heading5", "h1"). A class that only contains the word ("Table-header", "box_head")
# names something else and is left alone.
HEADING_CLASS = re.compile(r'^(?:heading[-_]?([1-6])?|h(?:ead)?[-_]?([1-6]))(?:[-_][a-z0-9-]*)?$', re.I)
HEADING_MAX_CHARS = 150  # a heading is a line, never a paragraph that happens to carry the class
# The boxes a publisher sets apart from the text (O'Reilly's HTMLBook marks them by data-type): their h5 or h6 titles the box
# ("Example 2-1. …", "Warning", "Figure 3-2. …") and is read as its caption, never as a heading that would cut the section.
INSETS = frozenset({'example', 'figure', 'note', 'tip', 'warning', 'caution', 'important', 'sidebar', 'table'})
# Elements that hold blocks rather than text; text standing directly in one, beside its blocks, is read as a paragraph.
CONTAINERS = ('body', 'div', 'aside', 'section', 'article', 'header', 'footer', 'main', 'figure')
# Elements a browser sets as a block of their own: they end a run of loose text.
BLOCK_LEVEL = frozenset({*html_sections.BLOCKS, *CONTAINERS, 'h1', 'h2', 'h3', 'h4', 'h5', 'h6', 'ul', 'ol', 'dl', 'table',
                         'thead', 'tbody', 'tfoot', 'caption', 'td', 'th', 'hr', 'nav', 'figcaption', 'address', 'details',
                         'summary'})
MAX_SECTION_CHARS = 20_000  # a section longer than this, with no heading inside, is split at its paragraphs' edges
DOCUMENT_TYPES = ('application/xhtml+xml', 'text/html')
IMAGE_FILES = ('.png', '.jpg', '.jpeg', '.gif', '.svg', '.webp')
NAMESPACES = {'container': 'urn:oasis:names:tc:opendocument:xmlns:container', 'opf': 'http://www.idpf.org/2007/opf',
              'dc': 'http://purl.org/dc/elements/1.1/', 'ncx': 'http://www.daisy.org/z3986/2005/ncx/'}
# The whole body is the content; a chapter's first heading is its title, which the navigation's label stands in for where a
# document has none.
PROFILE = html_sections.Profile(content=None, noise=['script', 'style', 'nav'], first_heading_is_title=True, nested_lists=True)
PROFILE_WITH_BLOCKS = dataclasses.replace(PROFILE, with_blocks=True)  # the same cut, each section with its blocks (83.a)


@dataclass
class Image:
    """One image of a section, in the order it stands: its file inside the EPUB, its alt text, and whether it stands inside a
    line of text (an inline formula, most often) or on its own."""
    href: str
    alt: str
    inline: bool


@dataclass
class EpubSection:
    section: Section
    images: list[Image] = field(default_factory=list)
    formulas: int = 0  # formulas set from the publisher's MathML (84.a), where an image or a spoken alt text stood
    formulas_read: int = 0  # formulas read from their images and confirmed (84.a step 2), where the image stood


FORMULA = 'formula'  # the element a formula stands in until the walker reads it: its LaTeX, delimited
READ = 'read'  # the formula element's `data-source` where the formula was read from its image, not given as MathML


@dataclass
class Book:
    title: str
    documents: list[tuple[str, str]]  # the spine's documents in reading order: (path inside the zip, its chapter's label)


def _href(base: str, href: str) -> str:
    """A path inside the zip, from a reference relative to the document `base` lies in; without its fragment."""
    return posixpath.normpath(posixpath.join(posixpath.dirname(base), unquote(href.split('#', 1)[0])))


def _nav_labels(archive: zipfile.ZipFile, nav: str) -> dict[str, str]:
    soup = BeautifulSoup(archive.read(nav), 'html.parser')
    toc = next((element for element in soup.find_all('nav') if 'toc' in (element.get('epub:type') or '')), None) or soup
    labels = {}
    for link in toc.find_all('a', href=True):
        labels.setdefault(_href(nav, link['href']), ' '.join(link.get_text(' ').split()))
    return labels


def _ncx_labels(archive: zipfile.ZipFile, ncx: str) -> dict[str, str]:
    labels = {}
    for point in ElementTree.fromstring(archive.read(ncx)).iter(f"{{{NAMESPACES['ncx']}}}navPoint"):
        content = point.find('ncx:content', NAMESPACES)
        text = point.findtext('ncx:navLabel/ncx:text', default='', namespaces=NAMESPACES)
        if content is not None and content.get('src'):
            labels.setdefault(_href(ncx, content.get('src')), ' '.join(text.split()))
    return labels


def read_book(archive: zipfile.ZipFile) -> Book:
    """The book's title and its spine's documents in reading order, each with its chapter's label where the navigation has one."""
    container = ElementTree.fromstring(archive.read('META-INF/container.xml'))
    package_path = container.find('.//container:rootfile', NAMESPACES).get('full-path')
    package = ElementTree.fromstring(archive.read(package_path))
    title = ' '.join((package.findtext('.//dc:title', default='', namespaces=NAMESPACES) or '').split())
    items, nav, ncx = {}, None, None
    for item in package.findall('.//opf:manifest/opf:item', NAMESPACES):
        href = _href(package_path, item.get('href'))
        items[item.get('id')] = (href, item.get('media-type'))
        if 'nav' in (item.get('properties') or '').split():
            nav = href
        if item.get('media-type') == 'application/x-dtbncx+xml':
            ncx = href
    labels = _nav_labels(archive, nav) if nav else _ncx_labels(archive, ncx) if ncx else {}
    documents = []
    for reference in package.findall('.//opf:spine/opf:itemref', NAMESPACES):
        href, media = items.get(reference.get('idref'), (None, None))
        if href and media in DOCUMENT_TYPES and href != nav and reference.get('linear', 'yes') != 'no':
            documents.append((href, labels.get(href, '')))
    return Book(title, documents)


def heading_level(classes: list[str]) -> int | None:
    """The heading level a paragraph's classes name, or None: "heading-3" is 3, "h1" is 1, a bare "heading" 3. The walker cuts
    at h1 to h4 (`html_sections.HEADINGS`), so a deeper level stands as 4."""
    for name in classes:
        found = HEADING_CLASS.match(name)
        if found:
            return min(int(found.group(1) or found.group(2) or 3), 4)
    return None


def promote_styled_headings(soup: BeautifulSoup) -> int:
    """Each short paragraph whose class names a heading becomes that heading, so the walker cuts the document there."""
    promoted = 0
    for paragraph in soup.find_all('p'):
        level = heading_level(paragraph.get('class') or [])
        text = paragraph.get_text(' ', strip=True)
        if level and text and len(text) <= HEADING_MAX_CHARS and paragraph.find(html_sections.BLOCKS) is None:
            paragraph.name = f'h{level}'
            promoted += 1
    return promoted


def split_long(section: Section, limit: int = MAX_SECTION_CHARS) -> list[Section]:
    """A section over `limit` characters as consecutive parts, each cut at a paragraph's edge (the walker joins paragraphs by
    a line break), each under the limit unless one paragraph alone is longer; every part keeps the section's headings and
    place. A book with no heading markup at all (5 Dec 2026: one with sections of 133,112 characters) is read in parts a
    citation can point into."""
    if len(section.text) <= limit:
        return [section]
    lines = section.text.split('\n')
    blocks = section.blocks if section.blocks is not None and len(section.blocks) == len(lines) else None
    parts, current = [], []  # each part: the indices of its lines
    for at, line in enumerate(lines):
        if current and len('\n'.join([lines[i] for i in current] + [line])) > limit:
            parts.append(current)
            current = []
        current.append(at)
    if current:
        parts.append(current)
    ids = section.ids or {}
    return [dataclasses.replace(section, text='\n'.join(lines[i] for i in part),
                                blocks=[blocks[i] for i in part] if blocks is not None else None,
                                ids={name: part.index(at) for name, at in ids.items() if at in part}
                                if section.ids is not None else None)
            for part in parts]


def read_minor_headings(soup: BeautifulSoup) -> None:
    """An h5 or h6, which the walker (cutting at h1 to h4) would not read at all (the EPUB review of 5 Dec 2026: four books,
    about 4,000 words of subheadings and box titles), becomes the heading its class names, else an h4; one that titles a
    box set apart (`INSETS`) becomes that box's caption. A table's own caption is read as a caption too."""
    for heading in soup.find_all(['h5', 'h6']):
        box = heading.parent
        if box is not None and (box.get('data-type') or '').lower() in INSETS:
            heading.name = 'figcaption'
        else:
            heading.name = f'h{heading_level(heading.get("class") or []) or 4}'
    for caption in soup.find_all('caption'):
        caption.name = 'figcaption'


def _loose(node) -> bool:
    return type(node) in (NavigableString, CData) and bool(node.strip())


def read_loose_text(soup: BeautifulSoup) -> int:
    """Text standing directly in a container is read as a browser shows it: a container that holds text and no block is the
    paragraph it is (one book sets each of its 3,081 paragraphs as a <div class="tx">); where it holds blocks too, each run
    of its loose text and inline elements between them becomes a paragraph of its own (the EPUB review of 5 Dec 2026: one
    book's "… a definition of a systematic trading strategy as:" stood in a div beside the quoted definition, and the walker,
    reading paragraphs and headings, dropped it; 1.8 % of that book's words). An inline element that holds blocks (one
    conversion wraps a whole chapter's paragraphs in an <i>) ends a run and is read as a container itself, so its blocks
    stay blocks. Text inside a block is its block's already."""
    made = 0

    def holds_blocks(element: Tag) -> bool:
        return element.find(BLOCK_LEVEL) is not None

    for element in soup.find_all(True):
        if element.name in BLOCK_LEVEL and element.name not in CONTAINERS:
            continue  # a block, a heading, a list or a table's part: read by the walker or its holder
        if element.find_parent(html_sections.BLOCKS) is not None:
            continue
        if not holds_blocks(element):
            if element.name in CONTAINERS and element.name != 'body' and element.get_text(strip=True):
                element.name = 'p'
                made += 1
            continue
        run: list = []
        for child in [*element.children, None]:
            if child is not None and not (isinstance(child, Tag) and (child.name in BLOCK_LEVEL or holds_blocks(child))):
                run.append(child)
                continue
            if any(_loose(node) or (isinstance(node, Tag) and any(_loose(text) for text in node.find_all(string=True)))
                   for node in run):
                paragraph = soup.new_tag('p')
                run[0].insert_before(paragraph)
                for node in run:
                    paragraph.append(node.extract())
                made += 1
            run = []
    return made


# A typesetter's proof converted to an EPUB (one book, 5 Dec 2026: a calibre conversion of the publisher's proof PDF) keeps
# each page's running head as paragraphs of their own, "Trim Size: 6in x 9in", the job's name, its TeX file, "V1 -
# 03/15/2021", "10:23am", "Page 141", and the proof's margin mark "k" (796 of them): furniture, never the book's text. Only
# a document that carries the proof's stamp is cleaned, so no other book loses a line that reads alike.
PROOF_STAMP = re.compile(r'^Trim Size: [\d.]+ ?in x [\d.]+ ?in$')
PROOF_FURNITURE = (PROOF_STAMP, re.compile(r'^[A-Z][A-Za-z]+\d{5,}$'), re.compile(r'^[\w-]+\.tex$'),
                   re.compile(r'^V\d+ - \d\d/\d\d/\d{4}$'), re.compile(r'^\d{1,2}:\d\d ?[ap]m$', re.I),
                   re.compile(r'^Page [ivxlcdm\d]+$', re.I), re.compile(r'^k$'))


def drop_proof_furniture(soup: BeautifulSoup) -> int:
    """A proof's running heads and margin marks dropped, in a document that carries the proof's stamp; how many."""
    paragraphs = [element for element in soup.find_all(['p', 'div']) if element.find(['p', 'div', *html_sections.BLOCKS]) is None]
    texts = [' '.join(element.get_text(' ').split()) for element in paragraphs]
    if not any(PROOF_STAMP.match(text) for text in texts):
        return 0
    dropped = 0
    for element, text in zip(paragraphs, texts):
        if any(pattern.match(text) for pattern in PROOF_FURNITURE):
            element.decompose()
            dropped += 1
    return dropped


def mathml_of(soup: BeautifulSoup) -> list[str]:
    """Every formula a document keeps as MathML: live in the text, or in a comment right after the image that sets it."""
    found = [str(element) for element in soup.find_all(True) if element.name.split(':')[-1] == 'math'
             and element.find_parent(lambda tag: tag.name.split(':')[-1] == 'math') is None]
    for image in soup.find_all('img'):
        if (comment := _comment_after(image)) is not None and (mathml := epub_formulas.commented_mathml(str(comment))):
            found.append(mathml)
    return found


def _comment_after(image: Tag) -> Comment | None:
    node = image.next_sibling
    while isinstance(node, NavigableString) and not isinstance(node, Comment) and not node.strip():
        node = node.next_sibling
    return node if isinstance(node, Comment) else None


def set_formulas(soup: BeautifulSoup, formulas: Formulas | None, read: dict | None = None,
                 image_sha: dict[str, str] | None = None, document: str = '') -> list[tuple[str, str | None]]:
    """Each formula the publisher keeps as MathML, where its round trip holds, becomes its LaTeX in the place of the image
    that set it (and the comment beside it) or of the live MathML (and its alt text, which may be spoken words: "StartFraction
    … Over …"). Then each image whose formula was read and confirmed (`read`, by the image's sha256) becomes that formula,
    inline where the image stood in a line of text, else as a block. Returns the delimited formulas in document order, each
    with its source (None: the publisher's MathML; `READ`: read from its image), so each section can count its own."""
    if formulas is None and not read:
        return []

    def put(element: Tag, latex: str, block: bool, source: str | None = None) -> None:
        holder = soup.new_tag(FORMULA, attrs={'data-source': source} if source else {})
        holder.string = html_sections.delimited(latex, block).strip()
        element.replace_with(holder)

    for element in [tag for tag in soup.find_all(True) if tag.name.split(':')[-1] == 'math']:
        if element.decomposed or element.find_parent(lambda tag: tag.name.split(':')[-1] == 'math') is not None:
            continue
        if formulas is not None and (formula := formulas.get(str(element))) is not None:
            put(element, formula.latex, formula.block)
    for image in soup.find_all('img'):
        comment = _comment_after(image)
        mathml = epub_formulas.commented_mathml(str(comment)) if comment is not None else None
        if formulas is not None and mathml and (formula := formulas.get(mathml)) is not None:
            comment.extract()
            put(image, formula.latex, formula.block)
            continue
        found = (read or {}).get((image_sha or {}).get(_href(document, image.get('src') or ''), ''))
        if found is not None:
            holder = image.find_parent(html_sections.BLOCKS)
            inline = holder is not None and bool(holder.get_text(strip=True))
            put(image, found.latex, not inline, READ)
    return [(str(holder.string), holder.get('data-source')) for holder in soup.find_all(FORMULA)]  # in document order


def marked(html, document: str, formulas: Formulas | None = None, read: dict | None = None,
           image_sha: dict[str, str] | None = None) -> tuple[str, list[Image], list[tuple[str, str | None]]]:
    """The document with each image replaced by `IMAGE_MARK` where it stands, and the images in that order. An image on its
    own becomes a paragraph of its own, so the walker, which reads paragraphs and headings, keeps its place. A formula the
    publisher keeps as MathML is set first (`set_formulas`): its image is then no image of the section."""
    soup = html if isinstance(html, BeautifulSoup) else BeautifulSoup(html, 'html.parser')
    drop_proof_furniture(soup)
    placed = set_formulas(soup, formulas, read, image_sha, document)
    read_minor_headings(soup)
    read_loose_text(soup)
    promote_styled_headings(soup)
    images = []
    for image in soup.find_all('img'):
        holder = image.find_parent(html_sections.BLOCKS)
        inline = holder is not None and bool(holder.get_text(strip=True))
        images.append(Image(_href(document, image.get('src') or ''), ' '.join((image.get('alt') or '').split()), inline))
        if holder is not None:
            image.replace_with(f' {IMAGE_MARK} ')
        else:
            paragraph = soup.new_tag('p')
            paragraph.string = IMAGE_MARK
            image.replace_with(paragraph)
    return str(soup), images, placed


def formulas_of(soups: list[BeautifulSoup], cache: Path | None) -> Formulas:
    """A book's formulas, verified once for the whole book (`epub_formulas.Formulas`)."""
    return Formulas([mathml for soup in soups for mathml in mathml_of(soup)], cache)


def _count_in(text: str, placed: list[tuple[str, str | None]]) -> int:
    """How many of the formulas still to place stand in a section's text, in order: the walker keeps each as written, but
    for runs of whitespace, which it collapses."""
    count, at = 0, 0
    while count < len(placed) and (found := text.find(' '.join(placed[count][0].split()), at)) >= 0:
        at = found + len(' '.join(placed[count][0].split()))
        count += 1
    return count


def load_epub_sections(path: Path, source_id: str, with_blocks: bool = False,
                       formula_cache: Path | None = data_paths.EPUB_FORMULAS,
                       read_store: Path | None = data_paths.EPUB_READ_FORMULAS) -> list[EpubSection]:
    """Every document of the spine cut into sections at its headings, numbered across the book, each with its images.

    Args:
        path: The EPUB.
        source_id: The work's key, which the sections carry.
        with_blocks: Give each section its blocks too (`Section.blocks`, 83.a), for a view; the sections are the same.
        formula_cache: Where the verdicts on the book's MathML formulas are kept (`epub_formulas`); None verifies them anew.
        read_store: The formulas read from images and confirmed (`epub_formulas.read_formulas`); None serves none.

    Returns:
        The sections in reading order. A section's url is `<file name>/<document>#<anchor>`: where it stands in the EPUB.
    """
    out: list[EpubSection] = []
    with zipfile.ZipFile(path) as archive:
        book = read_book(archive)
        soups = [(document, label, BeautifulSoup(archive.read(document), 'html.parser')) for document, label in book.documents]
        read = epub_formulas.read_formulas(read_store)
        image_sha = {name: hashlib.sha256(archive.read(name)).hexdigest() for name in archive.namelist()
                     if name.lower().endswith(IMAGE_FILES)} if read else {}
    formulas = formulas_of([soup for _, _, soup in soups], formula_cache)
    notes = {(document, element['id']) for document, _, soup in soups for element in soup.find_all(id=True) if is_note(element)}
    for document, label, soup in soups:
        html, images, placed = marked(soup, document, formulas, read, image_sha)
        cut = html_sections.parse_sections(html, PROFILE_WITH_BLOCKS if with_blocks else PROFILE, source_id,
                                           f'{path.name}/{document}', label or book.title)
        for section in (part for whole in cut for part in split_long(whole)):
            count = section.text.count(IMAGE_MARK)
            set_here = _count_in(section.text, placed)
            read_here = sum(1 for _, source in placed[:set_here] if source == READ)
            section.ordinal = len(out)
            out.append(EpubSection(section, images[:count], set_here - read_here, read_here))
            images, placed = images[count:], placed[set_here:]
    if with_blocks:
        follow_links(out, notes)
    return out


# A note's mark as a link's whole text: a number, a letter, a roman numeral or a symbol, perhaps in brackets.
NOTE_MARK = re.compile(r'^[\[(]?\s*(?:\d{1,3}|[a-z]|[ivxl]{1,5}|[*†‡§¶#]{1,3})\s*[\])]?$', re.I)
NOTE_CHARS = 1_000  # a note's text as a reference shows it, cut where longer
NOTE_CLASS = re.compile(r'(?:foot|end|rear)?note', re.I)  # a note's container, by its class or its epub:type
NOT_A_NOTE = re.compile(r'link|ref|anchor|call', re.I)  # a note's mark in the text (noteref, _idFootnoteLink) is no note


def is_note(element: Tag) -> bool:
    """Whether an element is, or stands in, a note: by its class or its `epub:type` (footnote, endnote, rearnote, noteEntry)."""
    for node in [element, *element.parents]:
        if not isinstance(node, Tag) or node.name in ('body', 'html'):
            return False
        if any(NOTE_CLASS.search(name) and not NOT_A_NOTE.search(name)
               for name in [*(node.get('class') or []), *(node.get('epub:type') or '').split()]):
            return True
    return False


def _document_of(section: Section) -> str:
    return section.url.split('/', 1)[1].split('#', 1)[0] if section.url and '/' in section.url else ''


def follow_links(sections: list[EpubSection], notes: set[tuple[str, str]] = frozenset()) -> int:
    """Each run in a link inside the book names where it leads (88.a): `link`, the section's label and the block's index
    there; a link whose text is a note's mark (a number, a symbol) also carries the note's text, `note`, where the block it
    leads to is a note (`notes`, by its container: endnotes set as a list's items too) or opens with that mark, so a view
    can show a footnote where its mark stands; an index's page number, landing wherever its page starts, carries none. A link that leads nowhere the book holds stays plain text. Returns the links followed."""
    where: dict[tuple[str, str], tuple[str, int]] = {}
    for item in sections:
        document = _document_of(item.section)
        for name, at in (item.section.ids or {}).items():
            where.setdefault((document, name), (f's{item.section.ordinal + 1}', at))
    by_label = {f's{item.section.ordinal + 1}': item.section for item in sections}
    followed = 0
    for item in sections:
        document = _document_of(item.section)
        for block in item.section.blocks or []:
            for run in [*block.get('runs', []), *(run for cell in block.get('cells') or [] for run in cell.get('runs', []))]:
                href = run.pop('href', None)
                if not href:
                    continue
                path, fragment = href.split('#', 1)
                key = (_href(document, path) if path else document, unquote(fragment))
                target = where.get(key)
                if target is None:
                    continue
                run['link'] = {'label': target[0], 'block': target[1]}
                followed += 1
                mark = run['text'].strip()
                if NOTE_MARK.match(mark):
                    landing = by_label[target[0]].blocks[target[1]]
                    opens = landing['text'].lstrip('[( ').startswith(mark.strip('[]() '))
                    if opens or key in notes:
                        note = landing['text']
                        run['note'] = note if len(note) <= NOTE_CHARS else note[:NOTE_CHARS].rsplit(' ', 1)[0] + ' …'
    return followed
