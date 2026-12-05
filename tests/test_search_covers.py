"""A work's cover, small (89.a): an EPUB's named cover by EPUB 3's property, EPUB 2's meta or a first image; a PDF's first
page; made once per version of the file. Every book here is invented, made in a temporary folder."""

import zipfile

import pymupdf

from backend.search import covers

CONTAINER = ('<?xml version="1.0"?><container version="1.0" xmlns="urn:oasis:names:tc:opendocument:xmlns:container">'
             '<rootfiles><rootfile full-path="OEBPS/content.opf" media-type="application/oebps-package+xml"/></rootfiles></container>')


def png(width: int, height: int, colour: tuple[int, int, int]) -> bytes:
    pixmap = pymupdf.Pixmap(pymupdf.csRGB, pymupdf.IRect(0, 0, width, height), False)
    pixmap.set_rect(pixmap.irect, colour)
    return pixmap.tobytes('png')


def an_epub(tmp_path, manifest: str, metadata: str = '', first_page: str = '<p>Text.</p>'):
    path = tmp_path / 'invented.epub'
    with zipfile.ZipFile(path, 'w') as book:
        book.writestr('META-INF/container.xml', CONTAINER)
        book.writestr('OEBPS/content.opf', '<?xml version="1.0"?><package xmlns="http://www.idpf.org/2007/opf" version="3.0">'
                      f'<metadata>{metadata}</metadata><manifest>{manifest}'
                      '<item id="c1" href="text/c1.xhtml" media-type="application/xhtml+xml"/></manifest>'
                      '<spine><itemref idref="c1"/></spine></package>')
        book.writestr('OEBPS/text/c1.xhtml', f'<html><body>{first_page}</body></html>')
        book.writestr('OEBPS/images/front.png', png(900, 1200, (200, 30, 30)))
        book.writestr('OEBPS/images/other.png', png(100, 100, (30, 30, 200)))
    return path


def colour_of(jpeg) -> tuple[int, int, int]:
    pixmap = pymupdf.Pixmap(jpeg.read_bytes())
    return pixmap.pixel(pixmap.width // 2, pixmap.height // 2)


def test_an_epub_3_cover_is_found_by_its_property_and_made_small(tmp_path):
    path = an_epub(tmp_path, '<item id="o" href="images/other.png" media-type="image/png"/>'
                             '<item id="f" href="images/front.png" media-type="image/png" properties="cover-image"/>')
    made = covers.cover(path, tmp_path / 'covers')
    pixmap = pymupdf.Pixmap(made.read_bytes())
    assert pixmap.width == covers.WIDTH and pixmap.height == 480  # scaled, its proportions kept
    assert colour_of(made)[0] > 150  # the red front, not the blue other image


def test_an_epub_2_cover_by_its_meta_and_a_cover_page_by_its_first_image(tmp_path):
    meta = an_epub(tmp_path, '<item id="o" href="images/other.png" media-type="image/png"/>'
                             '<item id="cov" href="images/front.png" media-type="image/png"/>',
                   metadata='<meta name="cover" content="cov"/>')
    assert colour_of(covers.cover(meta, tmp_path / 'a'))[0] > 150
    meta.unlink()
    page = an_epub(tmp_path, '<item id="o" href="images/other.png" media-type="image/png"/>'
                             '<item id="p" href="images/front.png" media-type="image/png"/>',
                   first_page='<div><img src="../images/front.png" alt="Title page"/></div>')
    assert colour_of(covers.cover(page, tmp_path / 'b'))[0] > 150


def test_a_pdf_cover_is_its_first_page_and_a_work_without_one_has_none(tmp_path):
    path = tmp_path / 'invented.pdf'
    with pymupdf.open() as document:
        document.new_page(width=600, height=800).draw_rect(pymupdf.Rect(0, 0, 600, 800), fill=(0.1, 0.7, 0.1))
        document.new_page(width=600, height=800)
        document.save(path)
    made = covers.cover(path, tmp_path / 'covers')
    assert pymupdf.Pixmap(made.read_bytes()).width == covers.WIDTH and colour_of(made)[1] > 150
    assert covers.cover(path, tmp_path / 'covers') == made  # made once per version of the file
    page = tmp_path / 'article.html'
    page.write_text('<p>A web page.</p>', encoding='utf-8')
    assert covers.cover(page, tmp_path / 'covers') is None
    assert covers.cover(tmp_path / 'gone.pdf', tmp_path / 'covers') is None
