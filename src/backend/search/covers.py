"""A work's cover, small, for a list of works (89.a, the operator, 5 Dec 2026: a thumbnail before each title in the sources
list, large under the pointer).

An EPUB names its cover in its package: EPUB 3 marks the manifest item `properties="cover-image"`, EPUB 2 points at it
with `<meta name="cover" content="…">` (an item's id, in some exports its file name); where neither is there, an image
item named for the cover, else the first image of the first document in the reading order, which is where a cover page
stands. A PDF's cover is its first page. Anything else (a web page, a source file) has none, and a view draws its own
placeholder.

Each cover is made once into a JPEG of `WIDTH` pixels and kept beside the pipeline's other local files, keyed by the
source's name and its modification time and size, so a changed file makes a new one. A licensed book's cover is a picture
of a held work: it stays on this machine like the book (no repository holds the folder).

PyMuPDF does the work, as everywhere in this project: a page's `get_pixmap`, a `Pixmap` from an image's bytes.
"""

import posixpath
import xml.etree.ElementTree as ElementTree
import zipfile
from pathlib import Path
from urllib.parse import unquote

import pymupdf

from backend.configuration import data_paths

WIDTH = 360  # pixels: sharp as a thumbnail of about 48, and large enough under the pointer
QUALITY = 80
FOLDER = data_paths.WORKING / 'covers'
NAMESPACES = {'container': 'urn:oasis:names:tc:opendocument:xmlns:container', 'opf': 'http://www.idpf.org/2007/opf'}
IMAGE_TYPES = ('image/jpeg', 'image/png', 'image/gif', 'image/webp')


def _href(base: str, href: str) -> str:
    return posixpath.normpath(posixpath.join(posixpath.dirname(base), unquote(href.split('#', 1)[0])))


def epub_cover(path: Path) -> bytes | None:
    """The bytes of the image an EPUB names as its cover, as stored; None where it names none and holds no first image."""
    with zipfile.ZipFile(path) as archive:
        container = ElementTree.fromstring(archive.read('META-INF/container.xml'))
        package_path = container.find('.//container:rootfile', NAMESPACES).get('full-path')
        package = ElementTree.fromstring(archive.read(package_path))
        items = [(item.get('id') or '', _href(package_path, item.get('href') or ''), item.get('media-type') or '',
                  (item.get('properties') or '').split()) for item in package.findall('.//opf:manifest/opf:item', NAMESPACES)]
        images = [item for item in items if item[2] in IMAGE_TYPES]
        named = next((href for _, href, _, properties in images if 'cover-image' in properties), None)
        if named is None:
            pointer = next((meta.get('content') for meta in package.iter() if meta.tag.endswith('meta')
                            and meta.get('name') == 'cover' and meta.get('content')), None)
            if pointer:
                named = next((href for identifier, href, _, _ in images if identifier == pointer), None) or \
                    next((href for _, href, _, _ in images if href.endswith('/' + pointer) or href == pointer), None)
        if named is None:
            named = next((href for identifier, href, _, _ in images if 'cover' in identifier.lower() or
                          'cover' in posixpath.basename(href).lower()), None)
        if named is None:
            named = _first_image(archive, package, package_path, {identifier: href for identifier, href, _, _ in items})
        return archive.read(named) if named and named in archive.namelist() else None


def _first_image(archive: zipfile.ZipFile, package, package_path: str, hrefs: dict[str, str]) -> str | None:
    """The first image of the first document in the reading order: where a cover page stands."""
    from bs4 import BeautifulSoup

    first = package.find('.//opf:spine/opf:itemref', NAMESPACES)
    document = hrefs.get(first.get('idref')) if first is not None else None
    if not document or document not in archive.namelist():
        return None
    soup = BeautifulSoup(archive.read(document), 'html.parser')
    image = soup.find('img') or soup.find('image')
    source = (image.get('src') or image.get('xlink:href') or image.get('href')) if image is not None else None
    return _href(document, source) if source else None


def pdf_cover(path: Path) -> pymupdf.Pixmap | None:
    with pymupdf.open(path) as document:
        if document.page_count == 0:
            return None
        page = document[0]
        zoom = WIDTH / page.rect.width if page.rect.width else 1.0
        return page.get_pixmap(matrix=pymupdf.Matrix(zoom, zoom), alpha=False)


def _small(data: bytes) -> pymupdf.Pixmap:
    pixmap = pymupdf.Pixmap(data)
    if pixmap.alpha:
        pixmap = pymupdf.Pixmap(pixmap, 0)  # JPEG holds no alpha
    if pixmap.n - pixmap.alpha > 3:  # CMYK and the like
        pixmap = pymupdf.Pixmap(pymupdf.csRGB, pixmap)
    if pixmap.width > WIDTH:
        scale = WIDTH / pixmap.width
        pixmap = pymupdf.Pixmap(pixmap, WIDTH, max(1, round(pixmap.height * scale)), None)
    return pixmap


def cover(path: Path, folder: Path = FOLDER) -> Path | None:
    """A work's cover as a small JPEG on disk, made once per version of its file; None for a work without one (a web page,
    a source file) or where its file is gone or unreadable."""
    if not path.exists() or path.suffix.lower() not in ('.epub', '.pdf'):
        return None
    stat = path.stat()
    target = folder / f'{path.stem}.{int(stat.st_mtime)}_{stat.st_size}.jpg'
    if target.exists():
        return target
    try:
        if path.suffix.lower() == '.epub':
            data = epub_cover(path)
            pixmap = _small(data) if data else None
        else:
            pixmap = pdf_cover(path)
    except (OSError, ValueError, RuntimeError, KeyError, zipfile.BadZipFile, ElementTree.ParseError):
        return None
    if pixmap is None:
        return None
    folder.mkdir(parents=True, exist_ok=True)
    for old in folder.glob(f'{path.stem}.*.jpg'):  # an earlier version's
        old.unlink(missing_ok=True)
    temporary = target.with_suffix('.tmp')
    temporary.write_bytes(pixmap.tobytes('jpeg', jpg_quality=QUALITY))
    temporary.replace(target)
    return target
