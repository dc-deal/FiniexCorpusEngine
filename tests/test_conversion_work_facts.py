"""14.a: a PDF's free facts before a local read: turned pages, scans with and without a text layer, an empty text layer,
pages with formula signs; counted once per version of the file. Every PDF here is invented."""

import io

import pymupdf
from PIL import Image

from backend.conversion.reading import work_facts


def a_scan_png() -> bytes:
    buffer = io.BytesIO()
    Image.new('L', (300, 400), 200).save(buffer, 'PNG')
    return buffer.getvalue()


def an_invented_pdf(path):
    with pymupdf.open() as document:
        prose = document.new_page(width=216, height=288)
        prose.insert_text((10, 40), 'Herons wade in shallow water and wait for fish to come.', fontsize=5)
        maths = document.new_page(width=216, height=288)
        maths.insert_text((10, 40), 'Herons wade in shallow water and wait for fish to come.', fontsize=5)
        maths.insert_text((10, 60), '2±3×4÷5±6×7', fontsize=5)  # signs Helvetica holds: a line a third math or more
        scan = document.new_page(width=216, height=288)
        scan.insert_image(pymupdf.Rect(0, 0, 216, 288), stream=a_scan_png())
        turned = document.new_page(width=216, height=288)
        turned.insert_image(pymupdf.Rect(0, 0, 216, 288), stream=a_scan_png())
        turned.insert_text((10, 40), 'An OCR layer over a turned scan, long enough to count.', fontsize=5)  # on the page
        turned.set_rotation(180)
        document.save(path)
    return path


def test_the_facts_of_a_pdf_are_counted_page_by_page(tmp_path):
    facts = work_facts.work_facts(an_invented_pdf(tmp_path / 'herons.pdf'))
    assert facts['pages'] == 4 and facts['turned'] == 1
    assert facts['scans'] == 2 and facts['scans_without_text'] == 1  # the bare scan; the turned one has a layer
    assert facts['empty_text'] == 1
    assert facts['formula_signs'] == 1  # the page whose line is a third math signs or more


def test_facts_are_counted_once_per_version_of_the_file(tmp_path, monkeypatch):
    path = an_invented_pdf(tmp_path / 'herons.pdf')
    cache: dict = {}
    first = work_facts.facts_of(path, cache)
    monkeypatch.setattr(work_facts, 'work_facts', lambda _: (_ for _ in ()).throw(AssertionError('counted again')))
    assert work_facts.facts_of(path, cache) == first
    assert work_facts.facts_of(tmp_path / 'gone.pdf', cache) is None
    page = tmp_path / 'article.html'
    page.write_text('<p>A web page.</p>', encoding='utf-8')
    assert work_facts.facts_of(page, cache) is None
