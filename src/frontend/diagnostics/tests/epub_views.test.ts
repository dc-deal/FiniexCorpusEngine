import { describe, it, expect, afterEach, beforeEach, vi } from 'vitest'
import { enableAutoUnmount, flushPromises, mount } from '@vue/test-utils'
import { createPinia } from 'pinia'
import { getEpubSection, getEpubWork } from '@/api/api_client'
import { router } from '@/router'
import EpubSectionView from '@/views/EpubSectionView.vue'
import { aLadder } from './work_fixture'
import { aPageLadder as aPageLadderOf } from './page_fixture'
import EpubWorkView from '@/views/EpubWorkView.vue'
import type { EpubSection, EpubWork } from '@/types/api/epub_types'
import type { Editions } from '@/types/api/source_types'

vi.mock('@/api/api_client', async importOriginal => ({
  ...await importOriginal<typeof import('@/api/api_client')>(),
  getEpubWork: vi.fn(),
  getEpubSection: vi.fn(),
}))

enableAutoUnmount(afterEach)

// invented throughout (123.a): no licensed title, text or image stands in a test
const KEY = 'an_invented_book'

function aWork(overrides: Partial<EpubWork> = {}): EpubWork {
  return {
    knowledge_base: 'licensed', source_id: KEY, title: 'An Invented Book', file: 'an_invented_book.epub', route: 'epub, parsed by section',
    licence: 'private copy (licensed)',
    sections: 3, images: 2,
    outline: [
      { id: 'h1', title: 'Chapter One', parent: null, level: 1, label: 's1', first: 's1', last: 's2', sections: 2, chunks: 0 },
      { id: 'h2', title: 'A Subsection', parent: 'h1', level: 2, label: 's2', first: 's2', last: 's2', sections: 1, chunks: 0 },
      { id: 'h3', title: 'Chapter Two', parent: null, level: 1, label: 's3', first: 's3', last: 's3', sections: 1, chunks: 0 },
    ],
    rows: [
      { label: 's1', heading_path: 'Chapter One', characters: 120, images: 2 },
      { label: 's2', heading_path: 'Chapter One > A Subsection', characters: 40, images: 0 },
      { label: 's3', heading_path: 'Chapter Two', characters: 60, images: 0 },
    ],
    ...overrides,
  }
}

function aSection(overrides: Partial<EpubSection> = {}): EpubSection {
  return {
    knowledge_base: 'licensed', source_id: KEY, work_title: 'An Invented Book', label: 's1', heading_path: 'Chapter One',
    place: 'OEBPS/text/ch1.xhtml',
    parts: [
      { kind: 'text', text: 'The return is ', image: null },
      { kind: 'image', text: null, image: { href: 'OEBPS/images/eq 1.png', alt: 'eq1', inline: true } },
      { kind: 'text', text: ' per year.\n', image: null },
      { kind: 'image', text: null, image: { href: 'OEBPS/images/figure.jpg', alt: 'a figure', inline: false } },
    ],
    previous: null, next: 's2', ...overrides,
  }
}

describe('a licensed EPUB work (123.a)', () => {
  beforeEach(async () => {
    vi.mocked(getEpubWork).mockReset().mockResolvedValue(aWork())
    vi.mocked(getEpubSection).mockReset().mockResolvedValue(aSection())
    localStorage.clear()
    await router.push({ name: 'epub-work', params: { kb: 'licensed', work: KEY } })
  })

  it('shows its outline as an HTML work\'s, each heading opening its section on the EPUB\'s route, and counts no chunks', async () => {
    const view = mount(EpubWorkView, { props: { kb: 'licensed', work: KEY }, global: { plugins: [createPinia(), router] } })
    await flushPromises()
    expect(view.find('.view-title').text()).toBe('An Invented Book')
    expect(view.find('[data-part="summary"]').text()).toContain('3 sections by heading · 2 images')
    expect(view.find('[data-part="licence"]').text()).toBe('private copy (licensed)')
    const links = view.findAll('.outline a.unit-title')
    expect(links.map(link => link.attributes('href'))).toEqual([`#/licensed/epub/${KEY}/s1`, `#/licensed/epub/${KEY}/s2`, `#/licensed/epub/${KEY}/s3`])
    expect(view.find('.outline').text()).not.toContain('chunk')
  })

  it('stands a kept edition\'s record with its work\'s editions and its ladder in neutral words (E1.a)', async () => {
    const editions: Editions = { ...{ title: 'An Invented Book', serves: 'an_invented_second', chosen: '2026-11-02', why: 'an invented reason',
  said: '2 editions · serves the 2nd edition, 2001', current: null,
  editions: [{ key: 'an_invented_second', label: '2nd edition, 2001', named: '2nd edition, 2001', format: 'pdf', served: true,
    view: 'pages', id: 'an_invented_second' },
  { key: 'an_invented_third', label: '3rd edition, 2009', named: '3rd edition, 2009', format: 'epub', served: false,
    view: 'epub', id: 'an_invented_third' }] }, current: 'an_invented_third' }
    const ladder = aLadder({ rungs: aLadder().rungs.map((rung, at) => (at === 0 ? { ...rung, said: 'kept: the 2nd edition, 2001 is served; opens by its own key' }
      : at === 1 ? { ...rung, said: 'kept: not searched' } : rung)) })
    vi.mocked(getEpubWork).mockResolvedValue(aWork({ source_id: 'an_invented_third', editions, ladder }))
    const view = mount(EpubWorkView, { props: { kb: 'licensed', work: 'an_invented_third' }, global: { plugins: [createPinia(), router] } })
    await flushPromises()
    expect(view.find('[data-part="edition-bar"] .edition.current').text()).toBe('○ 3rd edition, 2009 · kept')
    expect(view.find('[data-part="edition-bar"] a.edition').attributes('href')).toBe('#/licensed/sources/an_invented_second')
    expect(view.find('[data-part="trail-edition"]').text()).toBe('3rd edition, 2009')
    expect(view.find('[data-part="coverage-ladder"] [data-said="text served"]').text()).toBe(
      'kept: the 2nd edition, 2001 is served; opens by its own key')
  })

  it('shows one section\'s text with each image where its mark stood: inline in its line, or a block of its own', async () => {
    await router.push({ name: 'epub-section', params: { kb: 'licensed', work: KEY, section: 's1' } })
    const view = mount(EpubSectionView, { props: { kb: 'licensed', work: KEY, section: 's1' }, global: { plugins: [createPinia(), router] } })
    await flushPromises()
    expect(getEpubSection).toHaveBeenCalledWith('licensed', KEY, 's1')
    expect(view.find('[data-part="heading-path"]').text()).toBe('Chapter One')
    const body = view.find('[data-part="section-text"]')
    expect(body.text()).toContain('The return is')
    const inline = body.find('[data-part="inline-image"]')
    expect(inline.attributes('src')).toBe(`/api/licensed/epub/${KEY}/image?href=${encodeURIComponent('OEBPS/images/eq 1.png')}`)
    expect(inline.attributes('alt')).toBe('eq1')
    // the inline image stands between its line's two runs, the block after them
    const order = body.element.innerHTML
    expect(order.indexOf('The return is')).toBeLessThan(order.indexOf('data-part="inline-image"'))
    expect(order.indexOf('data-part="inline-image"')).toBeLessThan(order.indexOf('per year.'))
    const block = body.find('[data-part="block-image"] img')
    expect(block.attributes('alt')).toBe('a figure')
    expect(block.attributes('src')).toContain(encodeURIComponent('OEBPS/images/figure.jpg'))
    // the neighbours: none before the first section, the next one after it
    expect(view.find('[data-part="previous"]').exists()).toBe(false)
    expect(view.find('[data-part="next"]').attributes('href')).toBe(`#/licensed/epub/${KEY}/s2`)
  })

  it('says once that a section is born digital and read by no model, beside its own ladder (83.a addendum)', async () => {
    vi.mocked(getEpubSection).mockResolvedValue(aSection({ ladder: aPageLadderOf() }))
    const view = mount(EpubSectionView, { props: { kb: 'licensed', work: KEY, section: 's1' }, global: { plugins: [createPinia(), router] } })
    await flushPromises()
    const rows = view.find('[data-part="section-record"]')
    expect(rows.findAll('.fold-label').map(label => label.text())).toEqual(['Reading:', 'Coverage:'])
    expect(rows.find('[data-part="born-digital"]').text()).toBe('born digital, read by no model, so no check, findings or Lab')
    expect(rows.find('[data-label="Coverage"] [data-part="ladder-line"]').exists()).toBe(true)
    // the record in the standard width, the analysis below it under its own heading, two panes in it
    expect(view.find('[data-zone="record"] [data-part="section-record"]').exists()).toBe(true)
    const analysis = view.find('[data-part="analysis"]')
    expect(analysis.find('[data-part="side-by-side"] [data-part="book-pane"]').exists()).toBe(true)
    expect(analysis.find('[data-part="side-by-side"] [data-part="chunks"]').exists()).toBe(true)
  })

  it('sets a section as the book does, each block its own element built from text, the raw text a switch away (83.a)', async () => {
    const image = { href: 'OEBPS/images/eq 1.png', alt: 'eq1', inline: true }
    const figure = { href: 'OEBPS/images/figure.jpg', alt: 'a figure', inline: false }
    vi.mocked(getEpubSection).mockResolvedValue(aSection({ blocks: [
      { kind: 'paragraph', numbered: null, lines: [{ kind: 'paragraph', cells: null, image: null, runs: [
        { text: 'The return is ', style: null, image: null }, { text: null, style: null, image },
        { text: 'per year', style: 'italic', image: null }, { text: ' and ', style: null, image: null },
        { text: 'never', style: 'bold', image: null }, { text: '2', style: 'sup', image: null },
        { text: '<script>alert(1)</script>', style: 'code', image: null }] }] },
      { kind: 'list', numbered: true, lines: [
        { kind: 'list_item', cells: null, image: null, runs: [{ text: 'first', style: null, image: null }] },
        { kind: 'list_item', cells: null, image: null, runs: [{ text: 'second', style: null, image: null }], items_numbered: false, items: [
          { kind: 'list_item', cells: null, image: null, runs: [{ text: 'a point', style: null, image: null }] },
          { kind: 'list_item', cells: null, image: null, runs: [{ text: 'another point', style: null, image: null }] }] }] },
      { kind: 'table', numbered: null, lines: [
        { kind: 'row', image: null, runs: [], cells: [{ runs: [{ text: 'Strategy', style: null, image: null }], header: true, colspan: 2, rowspan: 1 }] },
        { kind: 'row', image: null, runs: [], cells: [{ runs: [{ text: 'a', style: null, image: null }], header: false, colspan: 1, rowspan: 2 },
          { runs: [], header: false, colspan: 1, rowspan: 1 }] },
        { kind: 'row', image: null, runs: [], cells: [{ runs: [{ text: 'b', style: null, image: null }], header: false, colspan: 1, rowspan: 1 }] }] },
      { kind: 'quote', numbered: null, lines: [{ kind: 'quote', cells: null, image: null, runs: [{ text: 'a quote', style: null, image: null }] }] },
      { kind: 'code', numbered: null, lines: [
        { kind: 'code', cells: null, image: null, runs: [{ text: 'for x in xs:\n    go(x)', style: null, image: null }] },
        { kind: 'code', cells: null, image: null, runs: [{ text: 'y = 2', style: null, image: null }] }] },
      { kind: 'caption', numbered: null, lines: [{ kind: 'caption', cells: null, image: null, runs: [{ text: 'a caption', style: null, image: null }] }] },
      { kind: 'terms', numbered: null, lines: [
        { kind: 'term', cells: null, image: null, runs: [{ text: 'Delta', style: null, image: null }] },
        { kind: 'definition', cells: null, image: null, runs: [{ text: 'the change', style: null, image: null }] }] },
      { kind: 'image', numbered: null, lines: [{ kind: 'image', cells: null, runs: [], image: figure }] },
    ], chunks: [{ id: 'k:0000:0', number: 1, text: 'The return is per year', start: 0, end: 22, overlap: 0, tokens: 6 }],
    indexed_characters: 22, not_found: 0 }))
    const view = mount(EpubSectionView, { props: { kb: 'licensed', work: KEY, section: 's1' }, global: { plugins: [createPinia(), router] } })
    await flushPromises()
    const blocks = view.find('[data-part="epub-blocks"]')
    expect(blocks.findAll('[data-kind]').map(one => one.attributes('data-kind'))).toEqual(
      ['paragraph', 'list', 'table', 'quote', 'code', 'caption', 'terms', 'image'])
    // runs as their elements, from text: the book's markup never reaches the page
    const paragraph = blocks.find('[data-kind="paragraph"]')
    expect([paragraph.find('em').text(), paragraph.find('strong').text(), paragraph.find('sup').text()]).toEqual(['per year', 'never', '2'])
    expect([paragraph.find('code').text(), paragraph.find('script').exists()]).toEqual(['<script>alert(1)</script>', false])
    expect(paragraph.find('[data-part="inline-image"]').attributes('alt')).toBe('eq1')
    // a numbered list, the bulleted list inside its second item set inside it (loader 4), so the browser numbers two items
    const list = blocks.find('[data-kind="list"]')
    expect(list.element.tagName).toBe('OL')
    expect(list.findAll(':scope > li > .item').map(item => item.text())).toEqual(['first', 'second'])
    expect(list.findAll(':scope > li:nth-child(2) > ul > li > .item').map(item => item.text())).toEqual(['a point', 'another point'])
    // a table with its header cell spanning two columns, a cell spanning two rows, an empty cell kept
    const header = blocks.find('[data-kind="table"] th')
    expect([header.text(), header.attributes('colspan'), header.attributes('rowspan')]).toEqual(['Strategy', '2', undefined])
    expect(blocks.find('[data-kind="table"] td[rowspan="2"]').text()).toBe('a')
    expect(blocks.findAll('[data-kind="table"] td')).toHaveLength(3)
    // code with its own line breaks and indentation, as set
    expect(blocks.find('[data-kind="code"]').text()).toBe('for x in xs:\n    go(x)\ny = 2')
    expect([blocks.find('[data-kind="terms"] dt').text(), blocks.find('[data-kind="terms"] dd').text()]).toEqual(['Delta', 'the change'])
    expect(blocks.find('[data-kind="image"] figcaption').text()).toBe('a figure')
    // the chunks beside, the search's
    expect(view.find('[data-part="chunks"] .chunks-head').text()).toBe('1 chunk · 22 characters, as indexed')
    // the raw text a switch away, never replaced
    expect(view.find('[data-part="section-text"]').exists()).toBe(false)
    await view.find('[data-mode="raw"]').trigger('click')
    expect(view.find('[data-part="section-text"]').text()).toContain('The return is')
    expect(view.find('[data-part="epub-blocks"]').exists()).toBe(false)
  })

  it('typesets a publisher\'s formula, in the line or displayed, never as its LaTeX (84.a)', async () => {
    vi.mocked(getEpubSection).mockResolvedValue(aSection({ formulas: 2, blocks: [
      { kind: 'paragraph', numbered: null, lines: [{ kind: 'paragraph', cells: null, image: null, runs: [
        { text: 'the weight ', style: null, image: null }, { text: 'w_i', style: 'math', image: null, display: false },
        { text: ', where', style: null, image: null }, { text: '\\Sigma w_i = 1', style: 'math', image: null, display: true }] }] },
    ] }))
    const view = mount(EpubSectionView, { props: { kb: 'licensed', work: KEY, section: 's1' }, global: { plugins: [createPinia(), router] } })
    await flushPromises()
    const formulas = view.findAll('[data-part="epub-blocks"] [data-part="formula"]')
    expect(formulas).toHaveLength(2)
    expect(formulas.map(formula => [formula.find('.katex').exists(), formula.classes('display')])).toEqual([[true, false], [true, true]])
    // KaTeX's own markup, never the LaTeX set as text with its delimiters
    expect(view.find('[data-part="epub-blocks"]').text()).not.toContain('\\(')
  })

  it('tells a formula read from its image apart from the publisher\'s, quietly, its card saying where it came from (84.a step 2)', async () => {
    vi.mocked(getEpubSection).mockResolvedValue(aSection({ formulas: 1, formulas_read: 2, blocks: [
      { kind: 'paragraph', numbered: null, lines: [{ kind: 'paragraph', cells: null, image: null, runs: [
        { text: 'w_i', style: 'math', image: null, display: false }, { text: ' and ', style: null, image: null },
        { text: 'r_t', style: 'math', image: null, display: false, read: true },
        { text: 'R = r_t', style: 'math', image: null, display: true, read: true }] }] },
    ] }))
    const view = mount(EpubSectionView, { props: { kb: 'licensed', work: KEY, section: 's1' }, global: { plugins: [createPinia(), router] } })
    await flushPromises()
    const blocks = view.find('[data-part="epub-blocks"]')
    // every formula typeset; the read ones each inside a mark of their own, the displayed one marked as displayed
    expect(blocks.findAll('[data-part="formula"] .katex')).toHaveLength(3)
    const read = blocks.findAll('[data-part="formula-read"]')
    expect(read.map(host => [host.find('[data-part="formula"]').exists(), host.classes('display')])).toEqual([[true, false], [true, true]])
    await read[0]!.trigger('focusin')
    const card = read[0]!.find('[data-part="hover-card"]')
    expect(card.find('.card-title').text()).toBe('A formula read from its image')
    expect(card.find('[data-row="confirmed"] .card-value').text()).toBe('by their agreement or by the formula judge')
  })

  it('makes a note\'s mark a link to its note with the note\'s text in a card, and a cross reference a link (88.a)', async () => {
    vi.mocked(getEpubSection).mockResolvedValue(aSection({ blocks: [
      { kind: 'paragraph', numbered: null, lines: [{ kind: 'paragraph', cells: null, image: null, block: 0, runs: [
        { text: 'Herons wade', style: null, image: null },
        { text: '1', style: 'sup', image: null, link: { label: 's2', block: 0 }, note: '1 Herons are birds.' },
        { text: ', see ', style: null, image: null }, { text: 'the next chapter', style: null, image: null, link: { label: 's3', block: 4 } }] }] },
    ] }))
    const view = mount(EpubSectionView, { props: { kb: 'licensed', work: KEY, section: 's1' }, global: { plugins: [createPinia(), router] } })
    await flushPromises()
    const mark = view.find('[data-part="note-mark"]')
    expect([mark.element.tagName, mark.attributes('href'), mark.find('sup').text()]).toEqual(['A', `#/licensed/epub/${KEY}/s2?block=0`, '1'])
    expect(view.find('[data-part="book-link"]').attributes('href')).toBe(`#/licensed/epub/${KEY}/s3?block=4`)
    // the note's text in the card the mark's host opens, as data under the pointer, never a browser tooltip
    await view.find('.hover-card-host').trigger('focusin')
    const card = view.find('[data-part="hover-card"]')
    expect(card.find('.card-title').text()).toBe('Note 1')
    expect(card.find('[data-part="note-text"]').text()).toBe('1 Herons are birds.')
    expect(view.find('[data-part="epub-blocks"] [title]').exists()).toBe(false)
  })

  it('outlines the block a link led to and brings it into view, the page scrolled, nothing moved (88.a)', async () => {
    const scrolled = vi.fn()
    Element.prototype.scrollIntoView = scrolled
    const paragraph = (text: string, block: number) => ({ kind: 'paragraph' as const, numbered: null, lines: [
      { kind: 'paragraph' as const, cells: null, image: null, block, runs: [{ text, style: null, image: null }] }] })
    vi.mocked(getEpubSection).mockResolvedValue(aSection({ blocks: [paragraph('one', 0), paragraph('two', 2), paragraph('three', 3)] }))
    const view = mount(EpubSectionView, { props: { kb: 'licensed', work: KEY, section: 's1', block: 2 }, global: { plugins: [createPinia(), router] } })
    await flushPromises()
    const blocks = view.find('[data-part="epub-blocks"]')
    expect(blocks.findAll('[data-blocks]').map(block => block.attributes('data-blocks'))).toEqual(['0', '2', '3'])
    expect(blocks.findAll('.block-target').map(block => block.text())).toEqual(['two'])
    expect(scrolled).toHaveBeenCalledWith({ block: 'center' })
    expect(scrolled.mock.contexts[0]).toBe(blocks.find('[data-blocks="2"]').element)
  })

  it('says why the search holds no chunk of a section, in the API\'s words', async () => {
    vi.mocked(getEpubSection).mockResolvedValue(aSection({ chunks: null, chunks_why_not: 'the private index holds no chunk of this section on this machine' }))
    const view = mount(EpubSectionView, { props: { kb: 'licensed', work: KEY, section: 's1' }, global: { plugins: [createPinia(), router] } })
    await flushPromises()
    expect(view.find('[data-part="chunks-why-not"]').text()).toBe('the private index holds no chunk of this section on this machine')
    // without blocks the raw text stands alone, no switch to show
    expect(view.find('[data-mode="readable"]').exists()).toBe(false)
  })

  it('outlines the blocks a chunk holds while the pointer is on it, and on a block the chunks that hold it (86.a)', async () => {
    const item = (text: string, chunks: number[]) => ({ kind: 'list_item' as const, cells: null, image: null, chunks,
      runs: [{ text, style: null, image: null }] })
    const paragraph = (text: string, chunks: number[]) => ({ kind: 'paragraph' as const, numbered: null, chunks,
      lines: [{ kind: 'paragraph' as const, cells: null, image: null, chunks, runs: [{ text, style: null, image: null }] }] })
    vi.mocked(getEpubSection).mockResolvedValue(aSection({
      blocks: [paragraph('one', [1]), { kind: 'list', numbered: false, chunks: [1, 2], lines: [item('two', [1, 2]), item('three', [2])] },
        paragraph('four', [])],
      chunks: [{ id: 'k:0000:0', number: 1, text: 'one\ntwo', start: 0, end: 7, overlap: 0, tokens: 2 },
        { id: 'k:0000:1', number: 2, text: 'two\nthree', start: 4, end: 13, overlap: 3, tokens: 2 }],
      indexed_characters: 18, not_found: 0 }))
    const view = mount(EpubSectionView, { props: { kb: 'licensed', work: KEY, section: 's1' }, global: { plugins: [createPinia(), router] } })
    await flushPromises()
    const blocks = view.find('[data-part="epub-blocks"]')
    const lit = () => ({ blocks: blocks.findAll('.cover-lit').map(block => block.text()),
      chunks: view.findAll('.chunk.cover-lit').map(chunk => chunk.attributes('data-chunk')) })
    // each block names its chunks, the list's items their own
    expect(blocks.findAll('[data-chunks]').map(block => block.attributes('data-chunks'))).toEqual(['1', '1 2', '2'])
    await view.findAll('.chunk')[1]!.trigger('mouseenter')
    expect(lit()).toEqual({ blocks: ['two', 'three'], chunks: ['2'] })
    await view.findAll('.chunk')[1]!.trigger('mouseleave')
    expect(lit()).toEqual({ blocks: [], chunks: [] })
    await blocks.findAll('li > .item')[0]!.trigger('mouseenter')
    expect(lit()).toEqual({ blocks: ['two'], chunks: ['1', '2'] })
    await blocks.findAll('li > .item')[0]!.trigger('mouseleave')
    expect(lit()).toEqual({ blocks: [], chunks: [] })
    // a block no chunk holds names none, and the pointer on it outlines nothing
    const unheld = blocks.findAll('[data-kind="paragraph"]')[1]!
    expect(unheld.attributes('data-chunks')).toBeUndefined()
    await unheld.trigger('mouseenter')
    expect(lit()).toEqual({ blocks: [], chunks: [] })
  })
})
