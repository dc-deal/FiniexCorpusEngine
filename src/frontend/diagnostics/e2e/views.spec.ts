import { expect, test, type APIRequestContext, type Locator, type Page } from '@playwright/test'
import { NOT_MEASURABLE, usd } from '../src/cost_format'

/**
 * The views in a real browser, against the built UI and the tracked data: what jsdom cannot show, such as an image that
 * really loads, KaTeX's fonts that really arrive and a page without a console error. Each test leaves a screenshot in
 * test-results/views/ for a person, or a session, to look at. The app runs with --public-only, so every screenshot holds
 * free pages only.
 */
const KELLY = 'carta_conversano_kelly_criterion_2020'
const FINANCE = 'openstax_principles_of_finance_2e'
const SHOTS = 'test-results/views'

let problems: string[] = []

test.beforeEach(async ({ page }) => {
  problems = []
  page.on('console', message => {
    if (message.type() === 'error') problems.push(message.text())
  })
  page.on('pageerror', error => problems.push(error.message))
})

test.afterEach(() => {
  expect(problems, 'the browser reported errors').toEqual([])
})

async function settled(page: Page, timeout?: number): Promise<void> {
  await expect(page.locator('[aria-busy="true"]')).toHaveCount(0, { timeout })
}

// Picks a facet's value in its panel, as a reader does, and closes the panel again (Y1.a, stage C: every list's facets are
// chips whose values stand in a panel)
async function pick(page: Page, facet: string, value: string): Promise<void> {
  await page.locator(`.facet-trigger[data-facet="${facet}"]`).click()
  await page.locator(`.facet-option[data-facet="${facet}"][data-value="${value}"]`).click()
  await page.keyboard.press('Escape')
}

// Opens every series' heading in the Sources list, so each of its works stands as a row: the free catalog names series too
// (22 Nov). One at a time, the first closed one each time, as an open heading leaves the closed ones' order
async function openSeries(page: Page): Promise<void> {
  const closed = page.locator('tr.series-head .series-toggle[aria-expanded="false"]')
  while (await closed.count()) await closed.first().click()
}

// Opens every fold a view shows, nested ones too, looked up anew after each click: opening a fold may draw the view again,
// and a list taken once can hold a row that is gone by the time it is clicked. `limit` stops after that many, in reading
// order, for a check that needs each kind of fold opened rather than each fold
async function openEveryFold(page: Page, limit = 300): Promise<void> {
  for (let clicks = 0; clicks < limit; clicks++) {
    const closed = page.locator('details:not([open]) > summary:visible').first()
    if (!(await closed.count())) return
    await closed.click()
  }
}

// The overview no longer asks every reading file whether it changed (O3.a, 19 Nov: 48.5 s a load in the container, for the
// integrity table): it sums each export's counts, kept while the export is unchanged, and each shelf's totals. The bound
// stays wide for a cold disk and the app's warm-up; the check below holds the overview's own answer to a second
const OVERVIEW_LOADS = 20_000

// A work with an outline opens on its chapters, where a page in two units stands twice: a check of the flat list asks for it
async function asTable(page: Page): Promise<void> {
  const table = page.locator('.view-switch button', { hasText: 'table' })
  if (await table.count()) await table.click()
}

test('the overview heads the corpus in one line, the free base alone under --public-only, in under a second (O3.a)', async ({ page, request }) => {
  await request.get('/api/overview')  // warm: the export's counts are kept while it is unchanged
  const started = Date.now()
  const answer = await (await request.get('/api/overview')).json() as {
    headline: { bases: string[], to_look_at: { total: number }, cost_usd: { by_base: Record<string, number>, by_provider: Record<string, number> } }
    history: { milestone: string, parts: Record<string, unknown> }[]
  }
  expect(Date.now() - started, 'the overview\'s own answer, warm').toBeLessThan(1000)
  expect(answer.headline.bases).toEqual(['free'])
  await page.goto('/#/')
  await expect(page).toHaveURL(/#\/overview$/)
  await settled(page, OVERVIEW_LOADS)
  // the app runs with --public-only: the licensed base is said to be left out, and nothing of it shows
  await expect(page.locator('[data-part="left-out"][data-kb="licensed"]')).toContainText('--public-only')
  await expect(page.locator('[data-tile="to_look_at"] .tile-value')).toHaveText(answer.headline.to_look_at.total.toLocaleString('en'))
  // the cost's card: each base's part and each provider's, the API's
  await page.locator('[data-tile="cost"]').hover()
  const rows = page.locator('[data-part="hover-card"] .card-row')
  await expect(rows).toHaveCount(Object.keys(answer.headline.cost_usd.by_base).length + Object.keys(answer.headline.cost_usd.by_provider).length)
  // the corpus's history, the free base's lines alone under --public-only, never one that holds licensed counts (X1.a)
  expect(answer.history.every(line => Object.keys(line.parts).every(base => base === 'free'))).toBe(true)
  if (answer.history.length) await expect(page.locator('[data-band="history"] tbody tr')).toHaveCount(answer.history.length)
  else await expect(page.locator('[data-band="history"] .note')).toBeVisible()
  await page.mouse.move(0, 0)
  await page.screenshot({ path: `${SHOTS}/overview.png`, fullPage: true })
})

// O3.a: the tables of counts left the overview; each count is the page list's filter by the same field, which gives the same
// pages as the API counts them
test('a count the overview once tabled stays reachable through its page filter (O3.a)', async ({ page, request }) => {
  const blocked = (await (await request.get('/api/pages', { params: { knowledge_base: 'free', state: 'blocked' } })).json() as { rows: unknown[] }).rows
  const every = (await (await request.get('/api/pages')).json() as { rows: unknown[] }).rows
  await page.goto('/#/pages?knowledge_base=free&state=blocked')
  await settled(page)
  // the list loads every page once and the bar narrows it in the browser (P1.a): its count is the API's for the filter
  await expect(page.locator('.facet-count-label')).toHaveText(`${blocked.length.toLocaleString('en')} of ${every.length.toLocaleString('en')}`)
  await expect(page.locator('tbody tr[data-page]')).toHaveCount(Math.min(blocked.length, 500))
  await page.screenshot({ path: `${SHOTS}/pages_filtered.png` })
  // a pick in the bar writes the address and narrows the list, which the browser's back takes back
  await page.goto('/#/pages')
  await settled(page)
  await expect(page.locator('tbody tr[data-page]')).toHaveCount(Math.min(every.length, 500))
  await pick(page, 'state', 'blocked')
  await expect(page).toHaveURL(/#\/pages\?state=blocked$/)
  await page.screenshot({ path: `${SHOTS}/pages_bar.png` })
})

// Stage D2 (the viewer measured the runs table 85 px past its box at 800 px, the USD column out of sight): ranked, it fits,
// the base and a run's note given up first, then the start and the cost
test('the runs table fits its box from 800 px up, giving up the base and the note first (stage D2)', async ({ page, request }) => {
  const listed = await (await request.get('/api/runs')).json() as { runs: unknown[] }
  test.skip(!listed.runs.length, 'no pipeline database on this machine, as on a clone')
  // and an invented licensed run whose command holds a word as long as the longest a real run's does (measured with both
  // bases, 19 Nov: unranked, the table ran 85 px past its box at 800 px; ranked, 0), so the check holds under --public-only
  const invented = { knowledge_base: 'licensed', run_id: 9999, started_at: '2026-11-19T09:00:00+00:00', ended_at: null,
    command: 'python -m backend.conversion.reading.direct_reader prepare --cells=LIC-DIRECT-OPUS,FREE-DIRECT-OP',
    outcome: 'no end recorded', outcome_why: 'the command stopped before it could record an end, or it is still running',
    cost_usd: null, batch_ids: [], note: 'an invented run with a note of some length' }
  await page.route('**/api/runs', async route => {
    const response = await route.fetch()
    const answer = await response.json() as { runs: unknown[] }
    await route.fulfill({ response, json: { ...answer, runs: [invented, ...answer.runs] } })
  })
  for (const width of [800, 1400]) {
    await page.setViewportSize({ width, height: 900 })
    await page.goto('/#/runs')
    await settled(page)
    const scroll = page.locator('.data-scroll').first()
    expect(await scroll.evaluate(box => box.scrollWidth - box.clientWidth), `a sideways scroll at ${width} px`).toBeLessThanOrEqual(0)
    await expect(page.locator('table.run-rows thead th:visible')).toHaveText(
      width === 800 ? ['Run', 'Started', 'Command', 'Outcome', 'USD'] : ['Run', 'Base', 'Started', 'Command', 'Outcome', 'USD'])
  }
  await page.screenshot({ path: `${SHOTS}/runs_800.png` })
})

test('the runs list every run, and a run that chose readings opens their pages', async ({ page, request }) => {
  type Line = { knowledge_base: string, run_id: number }
  const listed = await (await request.get('/api/runs')).json() as { runs: Line[] }
  test.skip(!listed.runs.length, 'no pipeline database on this machine, as on a clone')
  // a run that chose a reading for a page the export holds, the oldest first: the rollout's runs chose readings, while the
  // newest are judge and prototype runs that choose none (390 runs on 10 Nov, the first hundred of them choosing nothing)
  let chosen: { line: Line, pdfPage: number } | null = null
  for (const line of [...listed.runs].reverse().slice(0, 40)) {
    const detail = await (await request.get(`/api/${line.knowledge_base}/runs/${line.run_id}`)).json() as {
      chose: { pdf_page: number, source_id: string | null }[]
    }
    const exported = detail.chose.find(choice => choice.source_id)
    if (exported) {
      chosen = { line, pdfPage: exported.pdf_page }
      break
    }
  }
  await page.goto('/#/runs')
  await settled(page)
  // at least the runs listed a moment ago: a run started meanwhile by the core is listed too
  expect(await page.locator('.run-rows tbody tr').count()).toBeGreaterThanOrEqual(listed.runs.length)
  await page.screenshot({ path: `${SHOTS}/runs.png` })
  test.skip(!chosen, 'no run on this machine chose a reading')
  await page.locator(`tr[data-run="${chosen!.line.knowledge_base}/${chosen!.line.run_id}"] .run-id a`).click()
  await settled(page)
  await expect(page.locator('.view-title')).toContainText(`Run #${chosen!.line.run_id}`)
  await page.screenshot({ path: `${SHOTS}/run.png` })
  await page.locator(`.chose-rows tr[data-page="${chosen!.pdfPage}"] a`).first().click()
  await expect(page).toHaveURL(new RegExp(`/page/${chosen!.pdfPage}$`))
})

test('the sources list every work of the catalog, each marked free', async ({ page, request }) => {
  const works = await (await request.get('/api/works')).json() as unknown[]
  await page.goto('/#/sources')
  await settled(page)
  await openSeries(page)
  await expect(page.locator('tbody tr[data-work]')).toHaveCount(works.length)
  await expect(page.locator('tbody .kb-mark[data-kb="free"]')).toHaveCount(works.length)
  await page.screenshot({ path: `${SHOTS}/sources.png` })
})

// 211.a (the operator: "I would like to take pages judged by a person out of the issues"): a page the check listed to look at that a
// person settled counts in a bucket of its own, never as an issue. Finance, where a person walked the issues: its Sources row
// counts as the API lists its pages, the Issues fold the settled pages below the open ones, and a settled page's record
// keeps the check's state, named as the check's, after the person
test('a page a person settled counts in its own bucket, folds apart in the Issues and keeps the check\'s state', async ({ page, request }) => {
  type Row = { pdf_page: number, check: { state: string }, person: { standing: string } | null, listed_state: string }
  const pages = (await (await request.get(`/api/free/works/${FINANCE}/pages`)).json() as { pages: Row[] }).pages
  const settledPages = pages.filter(row => ['issue', 'blocked', 'stopped'].includes(row.check.state) && row.person)
  expect(pages.filter(row => row.listed_state === 'decided_by_a_person')).toEqual(settledPages)
  test.skip(!settledPages.length, 'no page of finance is settled by a person today')
  await page.goto('/#/sources')
  await settled(page)
  // the work's states stand in its coverage card (U1.a, where B3.a's state columns stood), each as the lists count it
  const row = page.locator(`tr[data-work="${FINANCE}"]`)
  await row.locator('[data-cell="coverage"] .ladder-card').focus()
  const card = row.locator('[data-cell="coverage"] [data-part="hover-card"]')
  await expect(card.locator('[data-row="decided by a person"] .card-value')).toHaveText(String(settledPages.length))
  const open = pages.filter(row => row.listed_state === 'issue').length
  if (open) await expect(card.locator('[data-row="issue"] .card-value')).toHaveText(new RegExp(`^${open} pages? with judge findings · `))
  else await expect(card.locator('[data-row="issue"]')).toHaveCount(0)
  await page.screenshot({ path: `${SHOTS}/sources_decided.png` })
  // the Issues: the settled page in the fold below, not in the open list
  const one = settledPages[0]
  await page.goto('/#/issues')
  await settled(page)
  const fold = page.locator('[data-part="decided"]')
  await expect(fold.locator('summary')).toContainText('Decided by a person')
  await fold.locator('summary').click()
  await expect(fold.locator(`tr[data-page="free/${FINANCE}/${one.pdf_page}"]`)).toBeVisible()
  await expect(page.locator(`tr[data-page="free/${FINANCE}/${one.pdf_page}"]`)).toHaveCount(1)
  // its record: the person first in the Check line, then the check's state, kept and receding (H1.a)
  await page.goto(`/#/free/sources/${FINANCE}/page/${one.pdf_page}`)
  await settled(page)
  const facts = page.locator('[data-part="page-facts"]')
  await expect(facts.locator('[data-part="check-line"] > *').first()).toHaveAttribute('data-part', 'person-verdict')
  await expect(facts.locator('[data-label="Check"] .state-mark')).toHaveAttribute('data-state', one.check.state)
  await expect(facts.locator('[data-label="Check"] .state-mark')).toHaveClass(/quiet/)
})

// the record's rows, always these in this order (H1.a)
const RECORD_ROWS = ['Check:', 'Route:', 'Reading:', 'Findings:', 'Coverage:', 'Details:']

// a page's form as the API serves it (#18): the view's readings, Lab and verdicts are held to it, word for word
type FormVerdictJson = { kind: string, kind_said: string, version: string | null, version_said: string | null, verdict_said: string,
  reason_said?: string | null,
  overruled?: string | null, recall: string | null, show_why_not: string | null, block: string | null, rules: { rule: string | null }[] }
type FormReadingJson = { key: string, kind_said: string, version: string | null, result_said: string, shown: boolean, test_reading: boolean,
  recall: string | null, show_why_not?: string | null, show_judge_recall?: string | null, show_judge_said?: string | null,
  verdicts: FormVerdictJson[], hover: { label: string, value: string }[], parameter_set?: string | null, parameter_set_hover?: { label: string, value: string }[] | null, cell?: string | null,
  cells?: string[] | null, groups?: { group_id: string, name: string }[] | null, same_text_as?: string | null, reason_said?: string | null }
// the verdicts as shown (decision 26): the served reading's on the page, a recalled one's on its recall
type ShownJson = { said: string, said_at?: string | null, recalled: boolean, count: number | null, why_not?: string | null,
  rows: { kind_said: string, standing: boolean, recall: string | null, reason?: string | null }[] }

// a verdict's words as its cell shows them: the result, and the judge's own word struck beside it where code overruled it (32.a)
const verdictText = (verdict: FormVerdictJson) => [verdict.verdict_said, verdict.overruled].filter(Boolean).join(' ')
type FormJson = { readings_count: number, lab_count: number, readings: FormReadingJson[], lab: FormReadingJson[], verdicts: ShownJson }

async function recallOf(request: APIRequestContext, work: string, pdfPage: number, recall: string): Promise<{ said: string, verdicts: ShownJson }> {
  return await (await request.get(`/api/free/works/${work}/pages/${pdfPage}/recall`, { params: { judgement: recall } })).json() as
    { said: string, verdicts: ShownJson }
}

async function formOf(request: APIRequestContext, work: string, pdfPage: number): Promise<FormJson> {
  return (await (await request.get(`/api/free/works/${work}/pages/${pdfPage}`)).json() as { form: FormJson }).form
}

// 219.a (the operator: "the detail page turned out well. Here I would carry the same line through"): a work's head reads as a page's
// does, its labels in a column as wide, so neither its labels nor its values move from a work to one of its pages
test('a work\'s head stands on the grid of its pages\' head, labels and values where a page has them', async ({ page }) => {
  // measured once the head stands, and from the head's own edge: a centred column moves by half a scrollbar while a long
  // view is still filling, which the window's x would read as a head off its grid (one full run of twelve, 12 Nov)
  const columns = async (part: string) => {
    await expect(page.locator(`[data-part="${part}"] .fold-label`).first()).toBeVisible()
    return page.locator(`[data-part="${part}"]`).evaluate(head => {
      const edge = head.getBoundingClientRect().left
      return [...head.querySelectorAll('.fold.labelled > .fold-row')].map(line => ({
        label: Math.round(line.querySelector('.fold-label')!.getBoundingClientRect().left - edge),
        value: Math.round(line.querySelector('.fold-title')!.getBoundingClientRect().left - edge),
      }))
    })
  }
  await page.goto(`/#/free/sources/${FINANCE}`)
  await settled(page)
  const work = await columns('work-facts')
  // every line of the work's head, the facets' among them, in one label column and one value column
  expect(new Set(work.map(line => line.label)).size).toBe(1)
  expect(new Set(work.map(line => line.value)).size).toBe(1)
  await page.screenshot({ path: `${SHOTS}/work_head.png` })
  await page.goto(`/#/free/sources/${FINANCE}/page/119`)
  await settled(page)
  const one = (await columns('page-facts'))[0]
  expect([work[0].label, work[0].value]).toEqual([one.label, one.value])
  // and the check sees a head whose label column is wider: the work's, set wider for a moment
  await page.goto(`/#/free/sources/${FINANCE}`)
  await settled(page)
  // by a rule rather than on the element: the view draws its head again when the work's pages arrive anew, and Vue sets
  // the grid's own width back on it then (a full run caught the control measuring the head already drawn again)
  await page.addStyleTag({ content: '[data-part="work-facts"] .record-rows { --label-width: 20ch !important; }' })
  expect((await columns('work-facts'))[0].value).not.toBe(one.value)
})

// A label's words and its value's words on one line (12 Nov): set by their baselines, a value that begins with a glyph (a
// person's mark, a state's) put its label 3px below its words. Measured by the line box of each one's first text
async function wordsApart(page: Page, part: string): Promise<string[]> {
  return page.locator(`[data-part="${part}"] .labelled-line, [data-part="${part}"] .fold.labelled > .fold-row`).evaluateAll(lines => lines.flatMap(line => {
    const firstText = (root: Element) => {
      const walker = document.createTreeWalker(root, NodeFilter.SHOW_TEXT, { acceptNode: node => (node.textContent!.trim() ? 1 : 3) })
      const node = walker.nextNode()
      if (!node) return null
      const range = document.createRange()
      range.selectNodeContents(node)
      return range.getClientRects()[0]?.bottom ?? null
    }
    if (!(line as HTMLElement).offsetParent) return []  // a line inside a closed fold is not drawn
    const [label, value] = [firstText(line.querySelector('.line-label, .fold-label')!), firstText(line.querySelector('.line-value, .fold-title')!)]
    const name = (line.closest('[data-label]') as HTMLElement).dataset.label
    return label !== null && value !== null && Math.abs(label - value) > 1 ? [`${name}: ${Math.round(label - value)}px`] : []
  }))
}

test('a head\'s labels and their values\' words stand on one line, a value that begins with a glyph too', async ({ page }) => {
  await page.goto(`/#/free/sources/${FINANCE}`)
  await settled(page)
  expect(await wordsApart(page, 'work-facts')).toEqual([])
  await page.goto(`/#/free/sources/${FINANCE}/page/119`)
  await settled(page)
  expect(await wordsApart(page, 'page-facts')).toEqual([])
  // and the check sees them apart where they are: a row's line set lower than its label, a moment
  await page.addStyleTag({ content: '.fold.labelled > .fold-row > .fold-title { padding-top: 6px !important; }' })
  expect((await wordsApart(page, 'page-facts')).length).toBeGreaterThan(0)
})

test('a work lists its pages and narrows them by state', async ({ page, request }) => {
  const listed = await (await request.get(`/api/free/works/${KELLY}/pages`)).json() as { pages: { check: { state: string } }[] }
  await page.goto(`/#/free/sources/${KELLY}`)
  await settled(page)
  await asTable(page)
  await expect(page.locator('tr[data-page]')).toHaveCount(listed.pages.length)
  await pick(page, 'state', 'blocked')
  await expect(page.locator('tr[data-page]')).toHaveCount(listed.pages.filter(row => row.check.state === 'blocked').length)
  await page.screenshot({ path: `${SHOTS}/work_pages.png` })
})

test('a work lists every PDF page, one no reader has read quiet and opening its own view, the API\'s line above (V1.b, V2.a)', async ({ page, request }) => {
  type Row = { pdf_page: number, check: { state: string }, read: boolean }
  const real = await (await request.get(`/api/free/works/${KELLY}/pages`)).json() as
    { pages: Row[], coverage: { said: string, pdf_pages: number } }
  // the free export reads every page of its PDFs: the line says so, and every page of the PDF stands
  expect(real.coverage.pdf_pages).toBe(real.pages.length)
  await page.goto(`/#/free/sources/${KELLY}`)
  await settled(page)
  // the ladder's read level says it where a shelf is built (U1.a), else the record's Pages line
  await expect(page.locator('[data-said="read"], [data-part="coverage"]').first()).toHaveText(real.coverage.said)

  // no free page lacks a reading today: Kelly's last pages stand as the API gives such a page (`unread_pages`), invented
  const why = { 13: 'served from the PDF\'s text layer', 14: 'served from the PDF\'s text layer', 15: 'nothing served: the page has no text layer' }
  const pages = real.pages.map(row => (row.pdf_page in why ? {
    ...row, read: false, planned: row.pdf_page !== 15, listed_state: 'not_read', route_level: 'not read',
    route: row.pdf_page === 15 ? 'nothing served: the page has no reading' : 'text layer: the page has no reading',
    route_why: why[row.pdf_page as keyof typeof why], from_fallback: row.pdf_page !== 15, class_when_collected: '', class_now: '',
    attempt: 0, cost_usd: null, error_message: null, person: null, category: null, page_kind: null, category_said: null,
    printed_label: null, check: { state: 'not_read', reasons: [], judged: false, why_judged: 'not read', verdict: null },
  } : row))
  const said = '12 of 15 PDF pages read; of the other 3, 2 are served from the PDF\'s text layer; nothing serves 1; 2 of them are planned'
  const counts = [...new Set(pages.map(row => row.check.state))]
    .map(value => ({ value, count: pages.filter(row => row.check.state === value).length }))
  // the levels as the API counts them, the pages without a reading at their own
  const levelOf = (row: object) => (row as { route_level: string | null }).route_level
  const levels = [...(real as unknown as { route_levels: { level: string, says: string }[] }).route_levels,
    { level: 'not read', says: 'a PDF page no reader has read yet' }]
    .map(level => ({ ...level, pages: pages.filter(row => levelOf(row) === level.level).length }))
  // the ladder's read level, where a shelf is built, in the page list's own words (U1.a)
  type Ladder = { rungs: { level: string, said: string, count: number | null }[] }
  const ladder = (real as unknown as { ladder: Ladder | null }).ladder
  const laddered = ladder ? { ...ladder, rungs: ladder.rungs.map(rung => (rung.level === 'read' ? { ...rung, said, count: 12 } : rung)) } : null
  await page.route(`**/api/free/works/${KELLY}/pages`, route => route.fulfill({
    json: { ...real, pages, ladder: laddered, route_levels: levels, summary: { ...(real as unknown as { summary: object }).summary, states: counts },
      coverage: { pdf_pages: 15, read: 12, planned: 2, said,
        unread: [{ served_by: 'text layer', pages: 2 }, { served_by: 'nothing', pages: 1 }] } },
  }))
  for (const width of [1280, 390]) {
    await page.setViewportSize({ width, height: 900 })
    await page.goto(`/#/free/sources/${KELLY}`)
    await page.reload()  // the same address keeps the answer it had: loaded again, the invented one stands
    await settled(page)
    await asTable(page)
    await expect(page.locator('[data-said="read"], [data-part="coverage"]').first()).toHaveText(said)
    await expect(page.locator('tr[data-page]')).toHaveCount(15)
    // a page without a reading opens its own view (V2.a), and its state is its own, in no status colour
    await expect(page.locator('tr[data-page="14"] a')).toHaveCount(1)
    await expect(page.locator('tr[data-page="12"] a')).toHaveCount(1)
    const mark = page.locator('tr[data-page="14"] .state-mark')
    await expect(mark).toHaveAttribute('data-state', 'not_read')
    await expect(mark.locator('.state-word')).toHaveText('not read')
    // quiet as the row's own secondary words are
    const quiet = await page.locator('tr[data-page="15"] td.why').evaluate(element => getComputedStyle(element).color)
    expect(await mark.evaluate(element => getComputedStyle(element).color), 'a page without a reading in a status colour').toBe(quiet)
    await expect(page.locator('tr[data-page="14"] .state-cell')).toContainText('planned')
    // the second word stands on the state's own line
    const middle = async (selector: string) => {
      const box = await page.locator(selector).boundingBox()
      return box ? box.y + box.height / 2 : Number.NaN
    }
    expect(Math.abs(await middle('tr[data-page="14"] .state-word') - await middle('tr[data-page="14"] [data-part="state-also"]')),
      'planned off the line of not read').toBeLessThanOrEqual(1)
    await expect(page.locator('tr[data-page="15"] .state-cell')).not.toContainText('planned')
    await expect(page.locator('tr[data-page="15"] .why')).toHaveText('nothing served: the page has no text layer')
    expect(await page.evaluate(() => document.documentElement.scrollWidth <= document.documentElement.clientWidth),
      `the page scrolls sideways at ${width} px`).toBe(true)
    await page.screenshot({ path: `${SHOTS}/work_unread_${width}.png` })
  }
  // the bar narrows to them as to any state
  await page.setViewportSize({ width: 1280, height: 900 })
  await pick(page, 'state', 'not_read')
  await expect(page.locator('tr[data-page]')).toHaveCount(3)
})

// 8.a (22 Nov): a free catalog PDF the export has no pages of opens its page list from Sources, every page not read, each
// served from its text layer where it has one, as a licensed catalog entry's does (U1.a). The free data's own: the fewest pages
test('a free catalog PDF without readings opens its pages from Sources, each not read and served from its text layer (8.a)', async ({ page, request }) => {
  type Listed = { id: string, knowledge_base: string, format: string, readings: unknown | null, page_list: boolean,
    ladder: { rungs: { of: number | null }[] } | null }
  const works = await (await request.get('/api/works')).json() as Listed[]
  const pages = (work: Listed) => work.ladder?.rungs[0]?.of ?? Number.POSITIVE_INFINITY
  const unread = works.filter(work => work.knowledge_base === 'free' && work.format === 'pdf' && !work.readings)
    .sort((a, b) => pages(a) - pages(b))[0]
  test.skip(!unread, 'every free catalog PDF has readings here')
  expect(unread!.page_list).toBe(true)
  const listed = await (await request.get(`/api/free/works/${unread!.id}/pages`)).json() as
    { pages: { pdf_page: number, read: boolean, route_why: string }[] }
  expect(listed.pages.every(one => !one.read)).toBe(true)
  await page.goto('/#/sources')
  await settled(page)
  await openSeries(page)
  await page.locator(`tr[data-work="${unread!.id}"] a`).first().click()
  await expect(page).toHaveURL(new RegExp(`#/free/sources/${unread!.id}$`))
  await settled(page)
  await asTable(page)
  await expect(page.locator('tr[data-page]')).toHaveCount(listed.pages.length)
  const served = listed.pages.find(one => one.route_why === "served from the PDF's text layer")!
  const row = page.locator(`tr[data-page="${served.pdf_page}"]`)
  await expect(row.locator('.state-mark')).toHaveAttribute('data-state', 'not_read')
  await expect(row.locator('.why')).toHaveText("served from the PDF's text layer")
  // the page opens its own view, not read, its image the PDF's own
  await row.locator('a').first().click()
  await settled(page)
  await expect(page.locator('[data-label="Check"] .state-mark')).toHaveAttribute('data-state', 'not_read')
  await expect(page.locator('.own-image img')).toBeVisible()
  // and the check sees a title that opens nothing: the list as it was before 8.a, a moment
  await page.route('**/api/works', async route => {
    const response = await route.fetch()
    const json = (await response.json() as Listed[]).map(work => (work.id === unread!.id ? { ...work, page_list: false } : work))
    await route.fulfill({ response, json })
  })
  await page.goto('/#/sources')
  await page.reload()
  await settled(page)
  await openSeries(page)
  await expect(page.locator(`tr[data-work="${unread!.id}"] a`)).toHaveCount(0)
})

// the operator, 23 Nov ("Darstellung nicht optimal, weil zu groß. Seite kann mittig dargestellt werden"): a page without a
// reading shows its image as wide as a read page's image column in the Analysis pane, its proportions kept, centred in the
// content; at a laptop's width and at a wide screen's
test('a page without a reading shows its image as wide as a read page\'s image column, centred (23 Nov)', async ({ page, request }) => {
  type Listed = { id: string, knowledge_base: string, format: string, readings: unknown | null, page_list: boolean }
  const works = await (await request.get('/api/works')).json() as Listed[]
  const pdfs = works.filter(work => work.knowledge_base === 'free' && work.format === 'pdf' && work.page_list)
  const unread = pdfs.find(work => !work.readings)
  const read = pdfs.find(work => work.readings)
  test.skip(!unread || !read, 'the free data holds no PDF without readings beside one with')
  type Listing = { pages: { pdf_page: number, read: boolean }[] }
  const pagesOf = async (id: string) => ((await (await request.get(`/api/free/works/${id}/pages`)).json()) as Listing).pages
  const readPage = (await pagesOf(read!.id)).find(one => one.read)!
  const unreadPage = (await pagesOf(unread!.id)).find(one => !one.read)!
  for (const width of [1400, 2560]) {
    await page.setViewportSize({ width, height: 900 })
    await page.goto(`/#/free/sources/${read!.id}/page/${readPage.pdf_page}`)
    await settled(page)
    const column = (await page.locator('.original').first().boundingBox())!
    await page.goto(`/#/free/sources/${unread!.id}/page/${unreadPage.pdf_page}`)
    await settled(page)
    const image = page.locator('.own-image img')
    await expect(image).toBeVisible()
    await page.waitForFunction(() => (document.querySelector('.own-image img') as HTMLImageElement | null)?.complete === true)
    const box = (await image.boundingBox())!
    const main = (await page.locator('main.frame-main').boundingBox())!
    expect(box.width, `no wider than a read page's image column at ${width} px`).toBeLessThanOrEqual(column.width + 0.5)
    expect(box.width, `nor drawn smaller than it at ${width} px`).toBeGreaterThan(column.width * 0.9)
    expect(Math.abs(box.x + box.width / 2 - (main.x + main.width / 2)), `centred at ${width} px`).toBeLessThanOrEqual(1)
  }
})

// #12 (the operator's 3.a, 23 Nov): a book's companion code. The browser checks run with --public-only, which serves no licensed
// work, so the code API is mocked with invented code: no licensed file, name or title stands in a check
const CODE_KEY = 'an_invented_code'
const CODE_NAMES = ['Short', 'A much longer invented file name, which takes more room than the first one does', 'Mid length name']
const CODE_LABELS = CODE_NAMES.map(name => `Indicators/${name}.txt`)
const CODE_TEXT = Array.from({ length: 120 }, (_, at) => `Value${at + 1} = Average(Close, ${at + 1});`).join('\n')
const CODE_UNIT = { name: 'Short', unit: 'indicator', category: 'trend', aliases: [], inputs: [{ name: 'Length', default: '10' }],
  source_named: null, summary: 'An invented sentence about an invented average.', summary_is: 'derived (an invented model)' }

async function anInventedCode(page: Page): Promise<void> {
  await page.route('**/api/licensed/code/**', async route => {
    const path = new URL(route.request().url()).pathname
    if (!path.includes('/files/')) {
      await route.fulfill({ json: { knowledge_base: 'licensed', work: CODE_KEY, title: 'An Invented Code', code_language: 'EasyLanguage',
        licence: null, route: 'source code, as the publisher gave it', files: 3, units: 1, companion: null,
        categories: [{ category: 'trend', units: 1 }], catalog_said: null,
        folders: [{ title: 'Indicators', count: 3, files: CODE_LABELS.map((label, at) => ({ label, name: CODE_NAMES[at],
          unit: at === 0 ? CODE_UNIT : null })) }] } })
      return
    }
    const label = decodeURIComponent(path.split('/files/')[1] ?? '')
    const at = CODE_LABELS.indexOf(label)
    if (at < 0) {
      await route.fulfill({ status: 404, json: { detail: 'no such invented file' } })
      return
    }
    await route.fulfill({ json: { knowledge_base: 'licensed', work: CODE_KEY, title: 'An Invented Code', code_language: 'EasyLanguage',
      licence: null, route: 'source code, as the publisher gave it', label, folder: 'Indicators', name: CODE_NAMES[at], text: CODE_TEXT,
      lines: { first: 1, last: 120 }, unit: at === 0 ? CODE_UNIT : null, previous: CODE_LABELS[at - 1] ?? null,
      next: CODE_LABELS[at + 1] ?? null, previous_name: CODE_NAMES[at - 1] ?? null, next_name: CODE_NAMES[at + 1] ?? null,
      position: at + 1, files: 3, companion: null } })
  })
}

test('a code file stands numbered, the lines a hit names marked and in view, its pager under the pointer (#12)', async ({ page }) => {
  await anInventedCode(page)
  await page.goto(`/#/licensed/code/${CODE_KEY}/${encodeURIComponent(CODE_LABELS[0]!)}?lines=90-95`)
  await settled(page)
  const code = page.locator('[data-part="code"]')
  await expect(code.locator('.numbered-line')).toHaveCount(120)
  const marked = code.locator('.numbered-line.marked')
  await expect(marked).toHaveCount(6)
  await expect(marked.first()).toHaveAttribute('data-line', '90')
  await expect(marked.first()).toBeInViewport()
  // the numbers stand beside the text, never in it: the text copied is the file's
  expect(await code.evaluate(element => element.textContent)).toBe(CODE_TEXT)
  // previous and next stay under the pointer, file after file, whatever each file's name
  await page.goto(`/#/licensed/code/${CODE_KEY}/${encodeURIComponent(CODE_LABELS[0]!)}`)
  await settled(page)
  await page.evaluate(() => window.scrollTo(0, 0))  // the lines asked for above left the page scrolled down
  const nextBox = page.locator('nav.pager .pager-link').nth(1)
  const first = (await nextBox.boundingBox())!
  for (const at of [1, 2]) {
    await page.locator('[data-part="next"]').click()
    await expect(page.locator('[data-part="file-name"]')).toHaveText(CODE_NAMES[at]!)
    const box = (await nextBox.boundingBox())!
    // its place and its size: on the last file the empty place stands as the box did (it stood 10px lower before #12)
    expect([box.x, box.y, box.width, box.height], `the next box on file ${at + 1}`).toEqual([first.x, first.y, first.width, first.height])
  }
  await expect(page.locator('[data-part="position"]')).toHaveText('file 3 of 3')
})

test('a book\'s companion code stands under its book in Sources, its folders with the catalog, a file one click on (#12)', async ({ page }) => {
  await anInventedCode(page)
  // the book's row as a licensed one would be, its companion code folded into it (an invented one, beside the free works)
  await page.route('**/api/works', async route => {
    const response = await route.fetch()
    const works = await response.json() as { id: string, knowledge_base: string, series: unknown }[]
    // no cover: a licensed one is never served by an app started with --public-only (89.a)
    const book = { ...works.find(work => !work.series)!, knowledge_base: 'licensed', id: 'an_invented_book', title: 'An Invented Book', cover: null,
      code: { key: CODE_KEY, title: 'An Invented Code', code_language: 'EasyLanguage', files: 3, said: 'companion code: EasyLanguage, 3 files' } }
    await route.fulfill({ response, json: [...works, book] })
  })
  await page.goto('/#/sources')
  await settled(page)
  const part = page.locator(`[data-part="code"][data-code="${CODE_KEY}"]`)
  await expect(part).toHaveText('companion code: EasyLanguage, 3 files')
  await expect(page.locator(`tr[data-work="${CODE_KEY}"]`)).toHaveCount(0)
  await part.click()
  await expect(page).toHaveURL(new RegExp(`#/licensed/code/${CODE_KEY}$`))
  await settled(page)
  await expect(page.locator('[data-part="categories"] [data-category="trend"]')).toHaveText('trend 1')
  await expect(page.locator('[data-folder="Indicators"] tr[data-file]')).toHaveCount(3)
  await expect(page.locator(`tr[data-file="${CODE_LABELS[0]}"] [data-part="derived"]`)).toHaveText('derived (an invented model), never quoted')
  await page.locator(`tr[data-file="${CODE_LABELS[1]}"] a`).click()
  await settled(page)
  await expect(page.locator('[data-part="file-name"]')).toHaveText(CODE_NAMES[1]!)
  await expect(page.locator('[data-label="Unit"]')).toContainText('not in the catalog')
})

// #11 (23 Nov): every work names its language, beside its knowledge base in its row and its head, and Sources filters by it.
// The free data names English alone today, so one work is said to be German here, a moment, to hold the facet to filtering
test('each work names its language beside its knowledge base, and the language facet filters the list (#11)', async ({ page, request }) => {
  type Listed = { id: string, knowledge_base: string, language: string | null, series: unknown, page_list: boolean }
  const works = await (await request.get('/api/works')).json() as Listed[]
  expect(works.every(work => work.language === 'en'), 'the free data names English for every work').toBe(true)
  const german = works.find(work => !work.series && work.page_list)!
  await page.route('**/api/works', async route => {
    const response = await route.fetch()
    const json = (await response.json() as Listed[]).map(work => (work.id === german.id ? { ...work, language: 'de' } : work))
    await route.fulfill({ response, json })
  })
  await page.goto('/#/sources')
  await settled(page)
  await openSeries(page)
  await expect(page.locator(`tr[data-work="${german.id}"] [data-language]`)).toHaveText('de')
  const englishRows = await page.locator('tr[data-work] [data-language="en"]').count()
  expect(englishRows).toBeGreaterThan(0)
  await pick(page, 'language', 'de')
  await expect(page.locator('tr[data-work]')).toHaveCount(1)
  await expect(page.locator(`tr[data-work="${german.id}"]`)).toBeVisible()
  await pick(page, 'language', 'de')  // picked again, the facet lets go
  await pick(page, 'language', 'en')
  await openSeries(page)
  await expect(page.locator('tr[data-work] [data-language="de"]')).toHaveCount(0)
  // a work's head says it too, as its catalog names it
  await page.goto(`/#/free/sources/${german.id}`)
  await settled(page)
  await expect(page.locator('.work-id [data-language]')).toHaveText('en')
})

test('every work says how far it is refined: five meters in Sources, its levels on its page, the corpus\'s on the overview (U1.a)', async ({ page, request }) => {
  type Rung = { level: string, number: number, said: string, count: number | null, share: number | null,
    pages_filter: Record<string, string[]> | null }
  type Listed = { id: string, knowledge_base: string, ladder: { rungs: Rung[] } | null }
  const works = await (await request.get('/api/works')).json() as Listed[]
  const laddered = works.filter(work => work.ladder)
  test.skip(!laddered.length, 'no shelf built on this machine, as on a clone')
  for (const width of [1280, 390]) {
    await page.setViewportSize({ width, height: 900 })
    await page.goto('/#/sources')
    await settled(page)
    await openSeries(page)
    // one Coverage column in place of B3's six: five meters a work, each level's words in its card
    await expect(page.locator('table.works thead th')).toHaveText(['Work', 'Knowledge base', 'Coverage', 'Authors', 'Year', 'Format', 'Topic'])
    for (const work of laddered) {
      await expect(page.locator(`tr[data-work="${work.id}"] [data-cell="coverage"] .ladder-compact .ladder-bar`)).toHaveCount(5)
    }
    const first = page.locator(`tr[data-work="${laddered[0]!.id}"]`)
    await first.locator('.ladder-card').focus()
    await expect(first.locator('[data-row="text served"] .card-said')).toHaveText(laddered[0]!.ladder!.rungs[0]!.said)
    expect(await page.evaluate(() => document.documentElement.scrollWidth <= document.documentElement.clientWidth),
      `Sources scroll sideways at ${width} px`).toBe(true)
    await page.screenshot({ path: `${SHOTS}/sources_coverage_${width}.png` })
  }
  // a work's page: its levels in words and figures, the details folded until asked for
  await page.setViewportSize({ width: 1280, height: 900 })
  const kelly = works.find(work => work.id === KELLY)!
  await page.goto(`/#/free/sources/${KELLY}`)
  await settled(page)
  const ladder = page.locator('[data-part="coverage-ladder"]')
  // each level's number before its word and its share beside its meter, the API's (L1.a)
  await expect(ladder.locator('.rung-level')).toHaveText(['1 text served', '2 keyword search', '3 semantic search', '4 read', '5 checked'])
  await expect(ladder.locator('.level-share')).toHaveText(kelly.ladder!.rungs.map(rung => (rung.share === null ? '' : `${rung.share} %`)))
  await expect(ladder.locator('[data-said="text served"]')).toHaveText(kelly.ladder!.rungs[0]!.said)
  const sides = async () => ladder.locator('.rung-level').evaluateAll(levels => levels.map(level => {
    const said = level.parentElement!.querySelector(`[data-said="${level.getAttribute('data-level')}"]`)!.getBoundingClientRect()
    return said.top >= level.getBoundingClientRect().bottom - 1
  }))
  expect(await sides(), 'a wide record\'s levels take two lines').toEqual([false, false, false, false, false])
  await page.setViewportSize({ width: 390, height: 900 })
  expect(await sides(), 'a narrow record\'s levels keep their figures beside the meter').toEqual([true, true, true, true, true])
  expect(await page.evaluate(() => document.documentElement.scrollWidth <= document.documentElement.clientWidth),
    'the work\'s page scrolls sideways at 390 px').toBe(true)
  await page.screenshot({ path: `${SHOTS}/work_coverage_390.png` })
  await page.setViewportSize({ width: 1280, height: 900 })
  await ladder.locator('[data-part="ladder-details"] summary').click()
  await expect(ladder.locator('[data-part="ladder-details"] dl')).toBeVisible()
  await page.screenshot({ path: `${SHOTS}/work_coverage.png` })
  // the corpus: a level the Pages view lists opens exactly its pages, the others stand as figures
  type Headline = { headline: { ladder: { rungs: Rung[] } | null } }
  const corpus = (await (await request.get('/api/overview')).json() as Headline).headline.ladder!
  await page.goto('/#/overview')
  await settled(page)
  const band = page.locator('[data-band="coverage"]')
  await expect(band.locator('.rung-level')).toHaveCount(5)
  await expect(band.locator('[data-said="text served"] a')).toHaveCount(0)
  const checked = corpus.rungs.find(rung => rung.level === 'checked')!
  await page.screenshot({ path: `${SHOTS}/overview_coverage.png` })
  await band.locator('[data-said="checked"] a').click()
  await expect(page).toHaveURL(/#\/pages\?state=ok&state=decided_by_a_person&state=decided_by_an_automated_review$/)
  await settled(page)
  await expect(page.locator('.facet-count-label')).toHaveText(new RegExp(`^${checked.count!.toLocaleString('en')} of `))
})

test('every page opens, read or not: its own ladder, the text served and, unread, the PDF\'s own image (V2.a)', async ({ page, request }) => {
  type Rung = { level: string, reached: boolean | null, said: string }
  type Detail = { read: boolean, ladder: { rungs: Rung[] } | null, image: object, [field: string]: unknown }
  const real = await (await request.get(`/api/free/works/${KELLY}/pages/5`)).json() as Detail
  expect(real.ladder!.rungs.map(rung => rung.level)).toEqual(['text layer', 'text served', 'keyword search', 'semantic search',
    'reading and check'])
  await page.goto(`/#/free/sources/${KELLY}/page/5`)
  await settled(page)
  // a read page: its own ladder in its record, beside everything a reading has
  const coverage = page.locator('[data-label="Coverage"]')
  await coverage.locator('> summary .fold-label').click()
  await expect(coverage.locator('.rung-level')).toHaveCount(5)
  await expect(coverage.locator('[data-said="text layer"]')).toHaveText(real.ladder!.rungs[0]!.said)
  // its reading is served: the reading panel shows it, and the coverage holds no "text served" fold (21 Nov)
  await expect(coverage.locator('[data-part="served-text"]')).toHaveCount(0)
  // a page no reader has read, as the API gives one (no free page lacks a reading today): its record and the PDF's own image
  const own = await request.get(`/api/free/works/${KELLY}/pages/5/image.png`)
  expect(own.status()).toBe(200)
  await page.route(`**/api/free/works/${KELLY}/pages/5`, route => route.fulfill({ json: {
    ...real, read: false, trace: null, reading: null, raw: null, attempts: null, integrity: 'no reading', said: "Not read: served from the PDF's text layer.",
    route_why: "served from the PDF's text layer", check: { state: 'not_read', reasons: [], judged: false, why_judged: 'not read', verdict: null },
    image: { ...real.image, kind: 'rendered', same_as_read: null, said: 'a render at 150 dpi: the page holds no image of its own' },
    ladder: { ...real.ladder!, rungs: real.ladder!.rungs.map(rung => (rung.level === 'reading and check' ? { ...rung, reached: false, said: 'no reading' } : rung)) },
  } }))
  for (const width of [1280, 390]) {
    await page.setViewportSize({ width, height: 900 })
    await page.reload()
    await settled(page)
    const unread = page.locator('[data-part="page-facts"]')
    await expect(unread.locator('[data-label="Check"] .state-mark')).toHaveAttribute('data-state', 'not_read')
    await expect(unread.locator('[data-said="reading and check"]')).toHaveText('no reading')
    await expect(page.locator('.side-by-side')).toHaveCount(0)
    // the image arrived and was drawn, not a broken frame
    const image = page.locator('.own-image img')
    await expect(image).toBeVisible()
    // waited for: the frame stands before the image has arrived (found 27 Nov, once in a full run)
    await expect.poll(() => image.evaluate(element => (element as HTMLImageElement).naturalWidth), { message: 'the own image drew nothing' })
      .toBeGreaterThan(0)
    expect(await page.evaluate(() => document.documentElement.scrollWidth <= document.documentElement.clientWidth),
      `an unread page scrolls sideways at ${width} px`).toBe(true)
    await page.screenshot({ path: `${SHOTS}/page_unread_${width}.png`, fullPage: width === 390 })
  }
})

// H1.a (the operator, 21 Nov): the page record's head is always the same rows in one order, a row that has nothing saying so in
// one word, so the layout never jumps between pages. Measured on a read page and the same page as one no reader has read
test('the record\'s rows stand in one order and in one place on a read and an unread page (H1.a)', async ({ page, request }) => {
  const real = await (await request.get(`/api/free/works/${KELLY}/pages/5`)).json() as Record<string, unknown>
  await page.setViewportSize({ width: 1280, height: 900 })
  // every row's label, the x its line starts at and its top, from the record's own edge
  const rows = () => page.locator('[data-part="page-facts"]').evaluate(record => {
    const edge = record.getBoundingClientRect()
    return [...record.querySelectorAll(':scope > .fold.labelled > .fold-row')].map(row => ({
      label: row.querySelector('.fold-label')!.textContent,
      line: Math.round(row.querySelector('.fold-title')!.getBoundingClientRect().left - edge.left),
      top: Math.round(row.getBoundingClientRect().top - edge.top),
    }))
  })
  await page.goto(`/#/free/sources/${KELLY}/page/5`)
  await settled(page)
  const read = await rows()
  expect(read.map(row => row.label)).toEqual(RECORD_ROWS)
  await page.route(`**/api/free/works/${KELLY}/pages/5`, route => route.fulfill({ json: {
    ...real, read: false, trace: null, reading: null, raw: null, attempts: null, integrity: 'no reading', check_said: null,
    route_why: "served from the PDF's text layer", check: { state: 'not_read', reasons: [], judged: false, why_judged: 'not read', verdict: null },
  } }))
  await page.reload()
  await settled(page)
  const unread = await rows()
  // the same rows, their lines at one x, each where it stood: the layout did not move
  expect(unread).toEqual(read)
  await expect(page.locator('[data-label="Reading"] .fold-title')).toHaveText('none')
  await page.locator('[data-part="page-facts"]').screenshot({ path: `${SHOTS}/page_rows_unread.png` })
  // and the check sees a row gone where one goes: the Route's row taken out, a moment
  await page.addStyleTag({ content: '[data-part="page-facts"] > [data-label="Route"] { display: none !important; }' })
  expect(await rows()).not.toEqual(read)
})

test('a meter takes colour only where a look is called for, and a card waits for the pointer, never for the keyboard (C1.b)', async ({ page }) => {
  // invented: a work with issues beside its checked pages, one that serves no text, a level not measured; the free base has none
  const levels = ['text served', 'keyword search', 'semantic search', 'read', 'checked']
  const rung = (level: string, count: number | null, extra: object = {}) => ({ level, number: levels.indexOf(level) + 1, means: '', count,
    of: 400, share: count === null ? null : Math.round(100 * count / 400), by_base: {}, pages_filter: null, warn: false,
    said: count === null ? 'not vectorised yet (#8)' : `${count} of 400 PDF pages`, ...extra })
  const ladder = (rungs: object[]) => ({ unit: 'PDF pages', whole: 400, by_route: {}, held: null, not_served: null, unplaced: {},
    states: [{ value: 'issue', count: 40, served: null }, { value: 'decided_by_an_automated_review', count: 12, served: null }],
    planned: 400, passed: 300, built_at: null, rungs })
  const invented = (id: string, rungs: object[]) => ({ knowledge_base: 'licensed', id, title: id, authors: null, publisher: null, year: null,
    licence: null, format: 'pdf', shelf: null, readings: null, page_list: false, ladder: ladder(rungs) })
  await page.route('**/api/works', async route => {
    const response = await route.fetch()
    await route.fulfill({ response, json: [...await response.json() as object[],
      invented('an_invented_work_with_issues', [rung('text served', 400), rung('keyword search', 380), rung('semantic search', null),
        rung('read', 340), rung('checked', 300, { issues: 40, said: '300 of 400 PDF pages checked by the judge or a review' })]),
      invented('an_invented_scan_serving_nothing', [rung('text served', 0, { warn: true }), rung('keyword search', 0),
        rung('semantic search', null), rung('read', 0), rung('checked', 0)])] })
  })
  await page.goto('/#/sources')
  await settled(page)
  const role = async (name: string) => page.evaluate(token => getComputedStyle(document.documentElement).getPropertyValue(token).trim(), name)
  const rgb = async (hex: string) => page.evaluate(value => {
    const probe = document.createElement('span')
    probe.style.color = value
    document.body.append(probe)
    const said = getComputedStyle(probe).color
    probe.remove()
    return said
  }, hex)
  const issues = page.locator('tr[data-work="an_invented_work_with_issues"] .ladder-bar[data-level="checked"] .ladder-issues')
  await expect(issues).toHaveCount(1)
  expect(await issues.evaluate(element => getComputedStyle(element).backgroundColor), 'the issues not in the issue role')
    .toBe(await rgb(await role('--color-error')))
  // a form beside the colour: a pixel taller on each side than its track, and apart from the fill by a gap
  const track = page.locator('tr[data-work="an_invented_work_with_issues"] .ladder-bar[data-level="checked"]')
  expect((await issues.boundingBox())!.height - (await track.boundingBox())!.height).toBe(2)
  const warned = page.locator('tr[data-work="an_invented_scan_serving_nothing"] .ladder-bar[data-level="text served"]')
  await expect(warned).toHaveAttribute('data-look', 'warning')
  expect(await warned.evaluate(element => getComputedStyle(element).boxShadow)).toContain(await rgb(await role('--color-warning')))
  const unmeasured = page.locator('tr[data-work="an_invented_work_with_issues"] .ladder-bar[data-level="semantic search"]')
  expect(await unmeasured.evaluate(element => getComputedStyle(element).backgroundImage)).toContain('repeating-linear-gradient')
  // a meter with nothing to say stays quiet: its fill in the secondary ink, no colour of a role
  const quiet = page.locator('tr[data-work="an_invented_work_with_issues"] .ladder-bar[data-level="read"] .ladder-fill')
  expect(await quiet.evaluate(element => getComputedStyle(element).backgroundColor)).toBe(await rgb(await role('--color-text-secondary')))
  await page.screenshot({ path: `${SHOTS}/sources_meter_looks.png` })
  // the card: nothing while the pointer only passes, open once it rests 500 ms, and at once on the keyboard's focus
  const card = page.locator('tr[data-work="an_invented_work_with_issues"] [data-cell="coverage"] [data-part="hover-card"]')
  await page.locator('tr[data-work="an_invented_work_with_issues"] .ladder-card').hover()
  await page.waitForTimeout(250)
  await expect(card).toHaveCount(0)
  await expect(card).toBeVisible({ timeout: 1000 })
  await page.mouse.move(0, 0)
  await expect(card).toHaveCount(0)
  await page.locator('tr[data-work="an_invented_work_with_issues"] .ladder-card').focus()
  await expect(card).toBeVisible({ timeout: 100 })
  // the card follows the colours (the operator, 20 Nov): each level's line carries the column's meter, the issues' segment too
  await expect(card.locator('.card-level .ladder-bar')).toHaveCount(5)
  const cardIssues = card.locator('[data-row="checked"] .ladder-issues')
  expect(await cardIssues.evaluate(element => getComputedStyle(element).backgroundColor), 'the card\'s issues not in the issue role')
    .toBe(await rgb(await role('--color-error')))
  // the card's levels stand as a table (L1.a): each its number before its word, the five meters under each other and of one
  // width, the shares' right edges in one line, a level not measured without one
  await expect(card.locator('[data-row] .card-label').first()).toHaveText('1 text served')
  await expect(card.locator('.level-share')).toHaveText(['100 %', '95 %', '', '85 %', '75 %'])
  const edges = async (selector: string) => card.locator(selector).evaluateAll(parts => parts.map(part => {
    const box = part.getBoundingClientRect()
    return [Math.round(box.left), Math.round(box.right)]
  }))
  const meters = await edges('.card-level .ladder-bar')
  expect(new Set(meters.map(String)).size, `the card's meters do not stand under each other: ${JSON.stringify(meters)}`).toBe(1)
  const shares = await edges('.level-share')
  expect(new Set(shares.map(([, right]) => right)).size, `the card's shares do not end in one line: ${JSON.stringify(shares)}`).toBe(1)
  // each level two lines (line 1, 20 Nov, seen live with a long state's label beside them): its word, meter and share on one,
  // its words on the next across the card, never more than two lines, whatever the states' labels beneath
  const lines = await card.locator('.card-level').evaluateAll(levels => levels.map(level => {
    const [label, meter, , said] = [...level.children].map(part => part.getBoundingClientRect())
    const line = label!.height
    return { level: level.getAttribute('data-row'), lines: Math.round(said!.height / line),
      oneLine: Math.abs((meter!.top + meter!.bottom) / 2 - (label!.top + label!.bottom) / 2) < line / 2, under: said!.top >= label!.bottom - 1 }
  }))
  for (const level of lines) {
    expect(level.lines, `${level.level}: its words run to ${level.lines} lines`).toBeLessThanOrEqual(2)
    expect(level.oneLine && level.under, `${level.level}: its meter is not on its word's line, or its words not beneath`).toBe(true)
  }
  // the read pages' states apart beneath the levels, under a rule
  await expect(card.locator('.card-rule')).toHaveCount(1)
  await expect(card.locator('.card-caption')).toHaveText('read pages by state')
  await page.screenshot({ path: `${SHOTS}/sources_card_meters.png` })
  await page.locator('tr[data-work="an_invented_scan_serving_nothing"] .ladder-card').focus()
  const scanCard = page.locator('tr[data-work="an_invented_scan_serving_nothing"] [data-cell="coverage"] [data-part="hover-card"]')
  await expect(scanCard.locator('[data-row="text served"] .ladder-bar')).toHaveAttribute('data-look', 'warning')
})

test('a work folds its routes to one line of levels, opens them to a row each, and a route chosen keeps its pages', async ({ page, request }) => {
  type Route = { route: string, level: string | null, pages: number }
  type Listed = { routes: Route[], route_levels: { level: string, pages: number }[], pages: { route: string }[] }
  // a work that has a fallback route today, as a person's walk moves pages off it: chosen when the check runs
  const issues = (await (await request.get('/api/issues')).json() as { rows: { source_id: string, route_level: string | null }[] }).rows
  const work = issues.find(row => row.route_level === 'fallback')?.source_id ?? FINANCE
  const listed = await (await request.get(`/api/free/works/${work}/pages`)).json() as Listed
  await page.goto(`/#/free/sources/${work}`)
  await settled(page)
  await asTable(page)
  // folded (159.a): one line, each level serving a page with the API's count, the fallback always named
  const named = listed.route_levels.filter(level => level.pages > 0 || level.level === 'fallback')
  await expect(page.locator('.routes-line .level-count')).toHaveText(named.map(level => `${level.pages.toLocaleString('en')} ${level.level}`))
  await expect(page.locator('#routes-table')).toHaveCount(0)
  await page.screenshot({ path: `${SHOTS}/work_head.png` })
  await page.locator('[data-part="routes-toggle"]').click()
  const rows = page.locator('.route-table tbody tr')
  await expect(rows).toHaveCount(listed.routes.length)
  await expect(rows.first()).toHaveAttribute('data-level', 'checked')
  const fallback = listed.routes.find(route => route.level === 'fallback')
  test.skip(!fallback, 'the work has no fallback route')
  const row = page.locator(`.route-table tr[data-level="fallback"][data-route="${fallback!.route}"]`)
  await expect(row.locator('[data-icon="route-fallback"]')).toBeVisible()
  await row.click()
  await expect(page.locator('tr[data-page]')).toHaveCount(fallback!.pages)
  await page.screenshot({ path: `${SHOTS}/work_routes.png` })
})

// 179: one way to ask what something means, the registry's hint, closable; and data under the pointer in a card that the
// window holds, never a browser tooltip
test('a hint opens from its mark with its lead and closes, and a card shows a route\'s data within the window', async ({ page }) => {
  await page.goto(`/#/free/sources/${FINANCE}`)
  await settled(page)
  await page.locator('[data-part="routes-hint-button"]').click()
  const panel = page.locator('[data-hint="routes"]')
  await expect(panel.locator('.hint-lead')).toContainText('How each page\'s text is served')
  await expect(panel.locator('[data-part="routes-legend"] dt')).not.toHaveCount(0)
  await panel.locator('[data-part="routes-hint-close"]').click()
  await expect(panel).toHaveCount(0)
  await page.goto(`/#/free/sources/${FINANCE}/page/5`)
  await settled(page)
  // the route's parts fold open beneath its line (H1.a), each named
  const route = page.locator('[data-label="Route"]')
  await route.locator('> summary .fold-label').click()
  await expect(route.locator('[data-part="route-parts"] [data-label="Level"] .line-value')).toHaveText('noted')
  expect(await route.locator('[title]').count()).toBe(0)
})

// 225.a (the operator, 12 Nov): a chapter's count of pages to look at, or of pages a person decided, is a way to them: a click opens
// the sections holding them and marks them, the first in view; a chapter whose counts are all fine has no such control.
// Accounting's chapter 6: p. 398 (decided since the operator's verdict) under "Multiple Choice", p. 360 (blocked) under 6.2
test('a chapter\'s count opens the sections that hold its pages and marks them, and a fine count stays a figure', async ({ page, request }) => {
  const ACCOUNTING = 'openstax_principles_of_accounting_v1'
  type Unit = { id: string, title: string, level: number, state_pages: { value: string, pages: number[] }[] }
  const work = await (await request.get(`/api/free/works/${ACCOUNTING}/pages`)).json() as { outline: Unit[] }
  const chapter = work.outline.find(unit => unit.level === 1 && unit.title.startsWith('Chapter 6'))!
  test.skip(!chapter.state_pages.length, 'chapter 6 has no count to open today')
  const fine = work.outline.find(unit => unit.level === 1 && unit.state_pages.length === 0)!
  await page.goto(`/#/free/sources/${ACCOUNTING}`)
  await settled(page)
  await expect(page.locator(`[data-unit="${fine.id}"] > summary [data-show-state]`)).toHaveCount(0)
  const head = page.locator(`[data-unit="${chapter.id}"] > summary`)
  await expect(head.locator('[data-show-state]')).toHaveCount(chapter.state_pages.length)
  for (const { value, pages } of chapter.state_pages) {
    await head.locator(`[data-show-state="${value}"]`).click()
    const marked = page.locator('tr.marked')
    // every page behind the count marked, in the sections that hold it, the first in view; the chapter stays open
    expect((await marked.evaluateAll(rows => rows.map(row => Number(row.getAttribute('data-page'))))).sort((a, b) => a - b))
      .toEqual(expect.arrayContaining(pages))
    await expect(marked.first()).toBeInViewport()
    // the chapters' box is not scrolled sideways: the titles keep their start
    expect(await page.locator('.outline-scroll').evaluate(box => box.scrollLeft)).toBe(0)
    await expect(page.locator(`[data-unit="${chapter.id}"]`)).toHaveAttribute('open', '')
    for (const pdfPage of pages) {
      const holder = page.locator(`[data-unit]:has(> .fold-body tr.marked[data-page="${pdfPage}"])`).last()
      await expect(holder).toHaveAttribute('open', '')
    }
  }
  await page.locator(`[data-unit="${chapter.id}"]`).screenshot({ path: `${SHOTS}/chapter_count_opens.png` })
})

test('a work with an order of its own stands its pages under its chapters, folded, the table one click away', async ({ page, request }) => {
  // The free export carries no outline yet (84.a follows 83.a's judge batches): an invented one over Kelly's real pages
  // shows the view in a real browser until it does. The figures are counted here, as the API counts them.
  type Row = { pdf_page: number, check: { state: string }, units: string[] | null }
  const real = await (await request.get(`/api/free/works/${KELLY}/pages`)).json() as { pages: Row[] }
  const order: [string, string, string | null, number, number][] = [
    ['u001', '1 Introduction', null, 2, 3],
    ['u002', '2 The Kelly criterion', null, 4, 8],
    ['u003', '2.1 One asset', 'u002', 5, 8],
    ['u004', '3 Results', null, 9, 13],
    ['u005', 'References', null, 14, 15],
  ]
  // a page lies in the innermost unit whose pages hold it; page 1, the title page, in none
  const unitsOf = (pdfPage: number) => order.filter(([, , , first, last]) => first <= pdfPage && pdfPage <= last).slice(-1)
    .map(([id]) => id)
  const pages = real.pages.map(row => ({ ...row, units: unitsOf(row.pdf_page) }))
  const inside = (id: string) => pages.filter(row => row.units.some(unit => unit === id || order.find(entry => entry[0] === unit)?.[2] === id))
  const counted = (rows: Row[]) => [...new Set(rows.map(row => row.check.state))]
    .map(value => ({ value, count: rows.filter(row => row.check.state === value).length }))
  // a unit's own pages: those whose text lies in it and in no unit beneath it, as the API counts them (161.a)
  const outline = order.map(([id, title, parent, first, last]) => ({
    id, level: parent ? 2 : 1, title, parent, first_page: first, last_page: last, indexed: id !== 'u005',
    pages: inside(id).length, own_pages: pages.filter(row => row.units.includes(id)).length, states: counted(inside(id)),
  }))
  const outside = pages.filter(row => row.units.length === 0)
  await page.route(`**/api/free/works/${KELLY}/pages`, route => route.fulfill({
    json: { ...real, pages, outline, outside_outline: { pages: outside.length, states: counted(outside), routes: [] } },
  }))

  await page.goto(`/#/free/sources/${KELLY}`)
  await settled(page)
  await expect(page.locator('.outline > details')).toHaveCount(5)
  await expect(page.locator('.outline details[open]')).toHaveCount(0)
  await page.screenshot({ path: `${SHOTS}/work_chapters.png` })

  // a chapter opens to its own pages and its sections
  await page.locator('[data-unit="u002"] > summary').click()
  await expect(page.locator('[data-unit="u002"] > .fold-body > .unit-body > [data-part="own-pages"] table [data-page="4"]')).toBeVisible()
  await page.locator('[data-unit="u003"] > summary').click()
  await expect(page.locator('[data-unit="u003"] [data-page="7"]')).toBeVisible()
  await page.screenshot({ path: `${SHOTS}/work_chapters_open.png` })

  // with a filter, only the chapters holding a matching page stand, opened down to the page (the operator's 6.a)
  await pick(page, 'state', 'blocked')
  const blocked = pages.filter(row => row.check.state === 'blocked')
  await expect(page.locator('tr[data-page]')).toHaveCount(blocked.length)
  for (const row of blocked) await expect(page.locator(`tr[data-page="${row.pdf_page}"]`)).toBeVisible()
  await page.screenshot({ path: `${SHOTS}/work_chapters_filtered.png` })

  // the flat table, one click away, and remembered across a reload, the filter too: it stands in the address (stage C, F5)
  await page.locator('.view-switch button', { hasText: 'table' }).click()
  await expect(page.locator('.outline')).toHaveCount(0)
  await page.reload()
  await settled(page)
  await expect(page.locator('.outline')).toHaveCount(0)
  await expect(page.locator('tr[data-page]')).toHaveCount(blocked.length)
  // and the bar's clear lets every page stand again
  await page.locator('.facet-clear').click()
  await expect(page.locator('tr[data-page]')).toHaveCount(pages.length)
})

// 159.a: the chapters are a table, and every page table of the work stands in one column grid, whatever its depth
test('a work\'s chapters are one table, and every page table in them stands in the same columns at any depth', async ({ page }) => {
  await page.goto(`/#/free/sources/${FINANCE}`)
  await settled(page)
  // every heading keeps to its own column: a state's word never runs into the next (the operator, 11 Nov: "decided by a person" ran
  // into "Note")
  const overrunning = () => page.locator('[data-part="chapter-head"] > span').evaluateAll(cells => cells
    .map(cell => ({ right: (cell.firstElementChild ?? cell).getBoundingClientRect().right, edge: cell.getBoundingClientRect().right }))
    .filter(head => Math.round(head.right) > Math.round(head.edge)).length)
  expect(await overrunning()).toBe(0)
  // a chapter's own pages and a section's: two depths of blocks (161.a)
  const tops = page.locator('.outline > details[data-unit]:not([data-unit="outside"])')
  for (const at of [1, 2, 3]) {
    const top = tops.nth(at)
    await top.locator('> summary').click()
    const child = top.locator('> .fold-body > .unit-body > details[data-unit]').first()
    if (await child.count()) await child.locator('> summary').click()
  }
  const blocks = await page.locator('[data-part="own-pages"]').evaluateAll(found => found
    .filter(block => block.getClientRects().length > 0)
    .map(block => ({
      left: block.getBoundingClientRect().left,
      title: block.closest('details')!.querySelector(':scope > summary .unit-title')!.getBoundingClientRect().left,
      depth: block.closest('details')!.querySelectorAll(':scope').length,
    })))
  expect(blocks.length).toBeGreaterThan(1)
  // each block stands one step deeper than its unit's title, at any depth
  for (const block of blocks) expect(block.left).toBeGreaterThan(block.title)
  expect(new Set(blocks.map(block => Math.round(block.left))).size, 'blocks at two depths').toBeGreaterThan(1)
  // the first column gives up the indent; every other column's head at one x in every page table on show
  const columnX = (column: number) => page.locator('table.pages').evaluateAll((tables, n) => tables
    .filter(table => table.getClientRects().length > 0)
    .map(table => Math.round(table.querySelector(`thead th:nth-child(${n})`)!.getBoundingClientRect().x)), column)
  for (const column of [2, 3, 4, 5, 6, 7, 8]) {
    const xs = await columnX(column)
    expect(xs.length, `tables on show for column ${column}`).toBeGreaterThan(1)
    expect(Math.max(...xs) - Math.min(...xs), `column ${column}`).toBeLessThanOrEqual(1)
  }
  // and the chapters' figures stand under their heads: a row's pages under "Pages"
  const headX = await page.locator('[data-part="chapter-head"] > span:nth-child(3)').evaluate(cell => Math.round(cell.getBoundingClientRect().right))
  const rowX = await tops.first().locator('> summary .unit-pages').evaluate(cell => Math.round(cell.getBoundingClientRect().right))
  expect(Math.abs(headX - rowX)).toBeLessThanOrEqual(1)
  await page.screenshot({ path: `${SHOTS}/work_chapters_grid.png` })
  // and the heading check sees a word run over where one does: every state's column at the old fixed 7rem, a moment
  const states = await page.locator('[data-part="chapter-head"] .state-mark').count()
  const longest = Math.max(...(await page.locator('[data-part="chapter-head"] .state-word').allInnerTexts()).map(word => word.length))
  test.skip(longest < 14, 'no state word of this work is longer than its old column')
  await page.locator('.outline').evaluate((outline, count) => (outline as HTMLElement).style.setProperty('--chapter-columns',
    `minmax(12rem, 1fr) 7rem 4rem repeat(${count}, 7rem) minmax(18rem, 21rem)`), states)
  expect(await overrunning()).toBeGreaterThan(0)
})

// 159.a, the operator's worry: "a worry that things get lost, also in smaller views". At a wide and a phone's width,
// every field the API serves for a page stands in its row, reachable in the table's own scroller, and the page itself
// never scrolls sideways
test('nothing a page row carries is lost at 1280 or at 390 px, and the page never scrolls sideways', async ({ page, request }) => {
  type Row = { pdf_page: number, printed_label: string | null, cost_usd: number | null, attempt: number, error_message: string | null,
    route_level: string | null, route_why: string | null, check: { reasons: { value: string }[] } }
  const { pages } = await (await request.get(`/api/free/works/${FINANCE}/pages`)).json() as { pages: Row[] }
  const sample = [...pages.slice(0, 5), ...pages.filter(row => row.route_level !== 'checked' || row.attempt > 0 || row.check.reasons.length)]
    .slice(0, 25)
  for (const width of [1280, 390]) {
    await page.setViewportSize({ width, height: 900 })
    for (const view of ['table', 'chapters']) {
      await page.goto(`/#/free/sources/${FINANCE}`)
      await settled(page)
      await page.locator('.view-switch button', { hasText: view }).click()
      expect(await page.evaluate(() => document.documentElement.scrollWidth <= document.documentElement.clientWidth),
        `${view} at ${width} px scrolls sideways`).toBe(true)
    }
    await asTable(page)
    for (const row of sample) {
      const line = page.locator(`tr[data-page="${row.pdf_page}"]`)
      const text = await line.textContent()
      const expected = [`p. ${row.pdf_page}`, row.printed_label, row.cost_usd === null ? NOT_MEASURABLE : usd(row.cost_usd),
        row.attempt > 0 ? String(row.attempt) : null,
        row.error_message ?? (row.route_level && row.route_level !== 'checked' ? row.route_why : null),
        ...row.check.reasons.map(reason => reason.value)]
      for (const field of expected.filter(Boolean)) expect(text, `p. ${row.pdf_page} at ${width} px`).toContain(field)
      await expect(line).toBeVisible()
    }
  }
  await page.screenshot({ path: `${SHOTS}/work_narrow.png` })
})

test('a page shows the image the reader received beside its reading, tables included', async ({ page }) => {
  await page.goto(`/#/free/sources/${KELLY}/page/7`)
  await settled(page)
  const image = page.locator('.original img')
  await expect.poll(() => image.evaluate(element => (element as HTMLImageElement).naturalWidth)).toBe(1680)
  await expect(page.locator('.image-mark.same')).toBeVisible()
  await expect(page.locator('table.cells').first()).toBeVisible()
  await page.screenshot({ path: `${SHOTS}/page_table.png` })
})

// Every visible text in the one size (the operator, 11 Nov: "I prefer everything uniform"; three before, 159.a): an element
// holding text of its own, or a form control, which does not inherit a font by itself. A formula's parts keep their own
// scale, KaTeX's and a sub- or superscript's. The size is read from the token, so the check holds the rule, not a number.
async function sizesOffScale(page: Page): Promise<string[]> {
  return page.evaluate(() => {
    const probe = document.createElement('span')
    probe.style.fontSize = 'var(--font-size)'
    document.body.append(probe)
    const size = getComputedStyle(probe).fontSize
    probe.remove()
    const found = new Set<string>()
    for (const element of document.querySelectorAll<HTMLElement>('body *')) {
      if (element.closest('.katex, svg, script, style, sub, sup')) continue
      const control = ['INPUT', 'SELECT', 'TEXTAREA', 'BUTTON'].includes(element.tagName)
      const own = [...element.childNodes].some(node => node.nodeType === Node.TEXT_NODE && node.textContent!.trim())
      if (!(own || control) || element.getClientRects().length === 0) continue
      const here = getComputedStyle(element).fontSize
      if (here !== size) found.add(`${here} ${element.tagName.toLowerCase()}.${[...element.classList].join('.')}`)
    }
    return [...found]
  })
}

test('every view sets its text in the one size, its details and menus opened', async ({ page, request }) => {
  test.setTimeout(180_000)
  await mockLibrarian(page)  // the Librarian with an answer, from the invented librarian (L1.a)
  const WIKIPEDIA = 'wikipedia_trading_set'
  const runs = (await (await request.get('/api/runs')).json() as { runs: { knowledge_base: string, run_id: number }[] }).runs
  const views = ['/#/overview', '/#/sources', '/#/shelf', `/#/free/sources/${FINANCE}`, `/#/free/sources/${FINANCE}/page/5`,
    '/#/free/sources/openstax_principles_of_accounting_v1/page/305', '/#/pages?knowledge_base=free&state=blocked', '/#/issues',
    '/#/errors', '/#/runs', '/#/prompts?version=judge%2F2', '/#/calls', '/#/librarian?tool=search&query=kelly', `/#/free/html/${WIKIPEDIA}`,
    `/#/free/html/${WIKIPEDIA}/s1`, ...runs.slice(-1).map(run => `/#/${run.knowledge_base}/runs/${run.run_id}`)]
  const off: string[] = []
  for (const view of views) {
    await page.goto(view)
    await settled(page, OVERVIEW_LOADS)
    // what a click unfolds counts too: a page's details and history, the lab, the menu
    await openEveryFold(page)
    await page.getByRole('button', { name: 'Menu' }).click()
    off.push(...(await sizesOffScale(page)).map(found => `${view}: ${found}`))
  }
  expect(off).toEqual([])
  // a view's title is told by its weight, at the one size
  await page.goto(`/#/free/sources/${FINANCE}/page/5`)
  await settled(page)
  expect(await page.locator('h1.view-title').evaluate(element => Number(getComputedStyle(element).fontWeight))).toBeGreaterThanOrEqual(700)
  // and the check sees another size where there is one, a title's and a form control's alike
  const tag = await page.addStyleTag({ content: '.view-title { font-size: 19px !important; } .page-jump input { font-size: 13.33px !important; }' })
  const found = await sizesOffScale(page)
  expect(found).toContain('19px h1.view-title')
  expect(found.some(one => one.startsWith('13.33px input'))).toBe(true)
  await tag.evaluate(element => (element as Element).remove())
})

// The operator, 10 Nov: "every time stated in the project must get a human date format". The API keeps ISO 8601; a view says a
// time as a person does ("2 h ago", "yesterday, 09:21", "9 Nov, 09:21"), its full form in the reader's zone on hover
const MACHINE_TIME = /\d{4}-\d{2}-\d{2}[T ]\d{2}:\d{2}(:\d{2})?(\.\d+)?(Z|[+-]\d{2}:?\d{2})?/g

async function machineTimesShown(page: Page): Promise<string[]> {
  return page.evaluate(pattern => [...document.body.innerText.matchAll(new RegExp(pattern, 'g'))].map(found => found[0]),
    MACHINE_TIME.source)
}

test('no view shows a machine\'s timestamp as text, and every time it says has its full form on hover', async ({ page, request }) => {
  test.setTimeout(180_000)
  await mockLibrarian(page)  // the Librarian with an answer, from the invented librarian (L1.a)
  const runs = (await (await request.get('/api/runs')).json() as { runs: { knowledge_base: string, run_id: number }[] }).runs
  // the oldest run chose readings, the newest a judge's run: both kinds of run page
  const views = ['/#/overview', '/#/sources', '/#/shelf', '/#/runs', '/#/calls', '/#/prompts?version=judge%2F2', '/#/issues',
    '/#/errors', '/#/pages?knowledge_base=free&state=issue', '/#/librarian?tool=search&query=kelly', `/#/free/sources/${FINANCE}`,
    `/#/free/sources/${KELLY}/page/7`, `/#/free/sources/${FINANCE}/page/5`, '/#/free/html/wikipedia_trading_set',
    '/#/free/html/wikipedia_trading_set/s1', ...[runs.at(-1), runs[0]].filter(Boolean)
      .map(run => `/#/${run!.knowledge_base}/runs/${run!.run_id}`)]
  const shown: string[] = []
  let said = 0
  for (const view of views) {
    await page.goto(view)
    await settled(page, OVERVIEW_LOADS)
    // the first 60 folds of a view, each kind of fold among them: every time is said by one component, and the calls' log
    // grows with every session (12 Nov: over 300 folds, 24 s to open them all, the walk past its 180 s)
    await openEveryFold(page, 60)
    shown.push(...(await machineTimesShown(page)).map(found => `${view}: ${found}`))
    const times = page.locator('time.human-time')
    said += await times.count()
    for (const time of await times.all()) {
      expect(await time.getAttribute('title'), `${view}: a time without its full form`).toMatch(/\d{2}:\d{2}:\d{2}|\d{4}$/)
    }
  }
  expect(shown).toEqual([])
  // the views said times at all, so the check above looked at some
  expect(said).toBeGreaterThan(0)
  // and the check sees a machine's timestamp where one stands
  await page.evaluate(() => document.querySelector('main')!.append('stored 2026-11-09T09:21:52+00:00'))
  expect(await machineTimesShown(page)).toEqual(['2026-11-09T09:21:52+00:00'])
})

// decision 160 (the operator on a 2,340 px window: "so that not everything floats so far apart"): every view in one centred
// container of at most 1,440 px, a view of two panes in one of at most 1,920 px, the header's row lined up with it
test('a wide screen holds every view to one centred column, and a view of two panes to a wider one', async ({ page }) => {
  await page.setViewportSize({ width: 2400, height: 1000 })
  const placed = (selector: string) => page.locator(selector).evaluate(element => {
    const box = element.getBoundingClientRect()
    return { left: box.left, width: box.width, right: document.documentElement.clientWidth - box.right }
  })
  await page.goto(`/#/free/sources/${FINANCE}`)
  await settled(page)
  const main = await placed('main.frame-main')
  expect(main.width).toBeLessThanOrEqual(1440)
  expect(Math.abs(main.left - main.right)).toBeLessThanOrEqual(1)
  expect(Math.abs((await placed('.frame-row')).left - main.left)).toBeLessThanOrEqual(1)
  // a short note stays on one line while there is room: the chapters' first row says why its pages stand outside them
  const note = page.locator('[data-unit="outside"] > summary .note')
  const [height, lineHeight] = await note.evaluate(cell => [cell.getBoundingClientRect().height, parseFloat(getComputedStyle(cell).lineHeight)])
  expect(height).toBeLessThan(lineHeight * 1.5)
  // and a chapter's title, which matters more than a note, keeps one line where it can: the longest under 50 characters
  const titles = await page.locator('.outline > details > summary .unit-title').evaluateAll(cells => cells
    .filter(cell => (cell.textContent ?? '').length < 50)
    .map(cell => cell.getBoundingClientRect().height / parseFloat(getComputedStyle(cell).lineHeight)))
  expect(Math.max(...titles)).toBeLessThan(1.5)
  await page.screenshot({ path: `${SHOTS}/wide_work.png` })
  await page.goto(`/#/free/sources/${FINANCE}/page/5`)
  await settled(page)
  const pane = await placed('main.frame-main')
  expect(pane.width).toBeGreaterThan(1440)
  expect(pane.width).toBeLessThanOrEqual(1920)
  expect(Math.abs(pane.left - pane.right)).toBeLessThanOrEqual(1)
  // decision 183: the record zone of a view with an analysis in the standard width and centred, the header's row lined up
  // with it; the analysis alone wide
  for (const [view, root] of [[`/#/free/sources/${FINANCE}/page/5`, '.page-view'], ['/#/free/html/wikipedia_trading_set/s1', '.html-article']]) {
    await page.goto(view)
    await settled(page)
    // measured once the view's own analysis stands, never the view it replaced
    await expect(page.locator(`${root} [data-zone="analysis"]`)).toBeVisible()
    const record = await placed(`${root} [data-zone="record"]`)
    expect(record.width, view).toBeLessThanOrEqual(1440)
    expect(Math.abs(record.left - record.right), `${view} ${JSON.stringify(record)}`).toBeLessThanOrEqual(1)
    expect(Math.abs((await placed('.frame-row')).left - record.left), view).toBeLessThanOrEqual(1)
    const analysis = await placed(`${root} [data-zone="analysis"]`)
    expect(analysis.width, view).toBeGreaterThan(1440)
    expect(analysis.width, view).toBeLessThanOrEqual(1920)
  }
  await page.screenshot({ path: `${SHOTS}/wide_page.png` })
})

// decision 183: on a phone the two panes stack, the image above the reading, the page's form scrolling in its own box (159.a);
// and the knowledge base's badge stands centred on its line (179)
test('a page stacks its panes on a phone, its form scrolling in its own box, and centres its badge', async ({ page }) => {
  await page.goto(`/#/free/sources/${FINANCE}/page/5`)
  await settled(page)
  // the badge's middle on the trail's text middle
  const middle = (selector: string) => page.locator(selector).first().evaluate(element => {
    const box = element.getBoundingClientRect()
    return box.top + box.height / 2
  })
  expect(Math.abs(await middle('.trail .kb-mark') - await middle('.trail a'))).toBeLessThanOrEqual(2)
  await page.setViewportSize({ width: 390, height: 900 })
  // waited for: the original's pane takes its phone height a moment after the window narrows, and a reading measured in that
  // moment stood above the figure's old bottom (found 5 Dec, after the page images began turning scans)
  await expect.poll(async () => {
    const image = (await page.locator('[data-zone="analysis"] figure.original').boundingBox())!
    const reading = (await page.locator('[data-zone="analysis"] .reading').boundingBox())!
    return reading.y >= image.y + image.height - 1
  }, { message: 'the reading does not stand beneath the original' }).toBe(true)
  await expect(page.locator('[data-part="page-form"] [data-panel="readings"]')).toBeVisible()
  expect(await page.evaluate(() => document.documentElement.scrollWidth > document.documentElement.clientWidth)).toBe(false)
})

// An invented EPUB work's sections (83.a and its addendum), served under the licensed route the public-only app answers 404:
// five sections whose heading paths differ in length, each with the blocks a book sets, an image that really loads, and the
// chunks the search holds; the pager turns in the middle three, so both its controls stand on each. Its text is invented,
// so a screenshot of it holds nothing of the private collection
const EPUB_KEY = 'an_invented_epub'
const EPUB_PATHS = ['One', 'Two', 'Chapter Three › A Subsection Whose Heading Runs Long Enough to Wrap on a Phone', 'Four › Short', 'Five']
const epubRun = (text: string, style: string | null = null) => ({ text, style, image: null })
const epubLine = (kind: string, runs: object[], chunks: number[], block: number) => ({ kind, runs, cells: null, image: null, chunks, block })
const EPUB_NOTE = 'An invented note on the row that spans two.'

// each block names the chunks that hold it, as the API places them (86.a): chunk 1 the paragraph and the list, chunk 2 from the
// list's second item, which both hold, to the figure; and its place in the core's order (88.a), which a note's mark in the
// paragraph names: the table's second row in the next section
function anEpubSection(at: number): object {
  return {
    knowledge_base: 'licensed', source_id: EPUB_KEY, work_title: 'An Invented EPUB', label: `s${at + 1}`, heading_path: EPUB_PATHS[at],
    place: `OEBPS/text/ch${at + 1}.xhtml`, parts: [{ kind: 'text', text: 'An invented paragraph, its words in its runs.\n', image: null }],
    blocks: [
      { kind: 'paragraph', numbered: null, chunks: [1], lines: [epubLine('paragraph', [epubRun('An invented paragraph, '),
        epubRun('its words', 'italic'), epubRun(' in its '), epubRun('runs', 'bold'),
        { text: '7', style: 'sup', image: null, link: { label: `s${at + 2}`, block: 6 }, note: EPUB_NOTE }, epubRun(' beside '),
        { text: null, style: null, image: { href: 'OEBPS/images/eq.svg', alt: 'an invented formula', inline: true } }, epubRun(' and '),
        { text: '\\Sigma w_i = 1', style: 'math', image: null, display: false }, epubRun(', read as '),
        // a formula read from its image and confirmed, where a book keeps no MathML (84.a step 2)
        { text: 'r_t', style: 'math', image: null, display: false, read: true }, epubRun('.')], [1], 0)] },
      // a numbered list, a bulleted list inside its second item (loader 4); a cell spanning two rows
      { kind: 'list', numbered: true, chunks: [1, 2], lines: [epubLine('list_item', [epubRun('a first item')], [1], 1),
        { ...epubLine('list_item', [epubRun('a second item')], [1, 2], 2), items_numbered: false,
          items: [epubLine('list_item', [epubRun('a nested point')], [2], 3), epubLine('list_item', [epubRun('another nested point')], [2], 4)] }] },
      { kind: 'table', numbered: null, chunks: [2], lines: [
        { kind: 'row', runs: [], image: null, chunks: [2], block: 5, cells: [{ runs: [epubRun('An invented strategy')], header: true, colspan: 2, rowspan: 1 }] },
        { kind: 'row', runs: [], image: null, chunks: [2], block: 6, cells: [{ runs: [epubRun('long')], header: false, colspan: 1, rowspan: 2 },
          { runs: [epubRun('short')], header: false, colspan: 1, rowspan: 1 }] },
        { kind: 'row', runs: [], image: null, chunks: [2], block: 7, cells: [{ runs: [epubRun('shorter')], header: false, colspan: 1, rowspan: 1 }] }] },
      { kind: 'image', numbered: null, chunks: [2], lines: [{ kind: 'image', runs: [], cells: null, chunks: [2], block: 8,
        image: { href: 'OEBPS/images/figure.svg', alt: 'an invented figure', inline: false } }] },
    ],
    chunks: [
      { id: `${EPUB_KEY}:000${at}:0`, number: 1, text: 'An invented paragraph, its words in its runs.\na first item\na second item',
        start: 0, end: 72, overlap: 0, tokens: 16 },
      { id: `${EPUB_KEY}:000${at}:1`, number: 2, text: 'a second item\nAn invented strategy\nlong | short\n⟦image⟧', start: 59, end: 120,
        overlap: 0, tokens: 14 }],
    indexed_characters: 120, not_found: 0, chunks_why_not: null,
    previous: at > 0 ? `s${at}` : null, next: at < EPUB_PATHS.length - 1 ? `s${at + 2}` : null, ladder: null,
  }
}

async function anInventedEpub(page: Page): Promise<void> {
  await page.route(`**/api/licensed/epub/${EPUB_KEY}/**`, async route => {
    const path = new URL(route.request().url()).pathname
    if (path.endsWith('/image')) {
      await route.fulfill({ contentType: 'image/svg+xml',
        body: '<svg xmlns="http://www.w3.org/2000/svg" width="48" height="24"><rect width="48" height="24" fill="#888888"/></svg>' })
      return
    }
    await route.fulfill({ json: anEpubSection(Number((path.split('/sections/')[1] ?? 's1').slice(1)) - 1) })
  })
}

// 83.a and its addendum (the operator, 5 Dec: "every non-PDF layout as close to the PDF layout as it can be"): an EPUB section's
// record in the standard width, its analysis below it alone wide, the book's blocks beside the search's chunks, stacked on a
// phone; its pager and its mode switch under the pointer, section after section, the break between record and analysis kept
test('an EPUB section stands as a PDF page: its record above, the book beside its chunks, its pager in place (83.a)', async ({ page }) => {
  await anInventedEpub(page)
  // where the parts stand: the record above the analysis, the book's pane beside the chunks' pane or above it
  const layout = () => page.evaluate(() => {
    const box = (selector: string) => document.querySelector(selector)!.getBoundingClientRect()
    const record = box('.epub-section [data-zone="record"]')
    const analysis = box('.epub-section [data-zone="analysis"]')
    const book = box('[data-part="book-pane"]')
    const chunks = box('[data-zone="analysis"] [data-part="chunks"]')
    const beside = Math.abs(book.top - chunks.top) <= 1 && book.right <= chunks.left
    return { recordAbove: record.bottom <= analysis.top + 1, recordWidth: Math.round(record.width), analysisWidth: Math.round(analysis.width),
      panes: beside ? 'side by side' : chunks.top >= book.bottom - 1 ? 'stacked' : 'overlapping' }
  })
  await page.setViewportSize({ width: 2400, height: 1000 })
  await page.goto(`/#/licensed/epub/${EPUB_KEY}/s2`)
  await settled(page)
  const blocks = page.locator('[data-part="book-pane"] [data-part="epub-blocks"]')
  await expect(blocks).toBeVisible()
  const wide = await layout()
  expect(wide).toMatchObject({ recordAbove: true, panes: 'side by side' })
  expect(wide.recordWidth).toBeLessThanOrEqual(1440)
  expect(wide.analysisWidth).toBeGreaterThan(1440)
  // said once in the record: born digital, read by no model
  await expect(page.locator('[data-part="born-digital"]')).toHaveText('born digital, read by no model, so no check, findings or Lab')
  // the book's blocks in their elements, its images drawn, the chunks beside, every text at the one size
  await expect(blocks.locator('em')).toHaveText('its words')
  await expect(blocks.locator('strong')).toHaveText('runs')
  // a publisher's formula typeset by KaTeX in its line (84.a), its glyphs drawn in KaTeX's own font
  const formula = blocks.locator('[data-part="formula"] .katex-html').first()
  await expect(formula).toBeVisible()
  expect(await formula.locator('.mord').first().evaluate(glyph => getComputedStyle(glyph).fontFamily)).toContain('KaTeX')
  // a formula read from its image, told apart quietly (84.a step 2): a dotted edge in the annotation role, a card that says
  // where it came from
  const read = blocks.locator('[data-part="formula-read"]')
  expect(await read.evaluate(host => {
    const probe = document.createElement('span')
    probe.style.color = 'var(--color-annotation)'
    document.body.append(probe)
    const annotation = getComputedStyle(probe).color
    probe.remove()
    return `${getComputedStyle(host).borderBottomStyle} ${getComputedStyle(host).borderBottomColor === annotation}`
  })).toBe('dotted true')
  await expect(read.locator('.katex-html')).toBeVisible()
  await read.hover()
  await expect(page.locator('[data-part="hover-card"] .card-title')).toHaveText('A formula read from its image')
  await page.mouse.move(0, 0)
  await expect(blocks.locator('ol > li')).toHaveCount(2)
  // the bulleted list inside the second item stands inside it, indented under it (loader 4)
  const nested = blocks.locator('ol > li:nth-child(2) > ul > li > .item')
  await expect(nested).toHaveText(['a nested point', 'another nested point'])
  const [parentX, nestedX] = await Promise.all([blocks.locator('ol > li > .item').nth(1).boundingBox(), nested.first().boundingBox()])
  expect(nestedX!.x).toBeGreaterThan(parentX!.x + 8)
  await expect(blocks.locator('table th')).toHaveAttribute('colspan', '2')
  // a cell spanning two rows stands beside both
  const [spanning, below] = await Promise.all([blocks.locator('td[rowspan="2"]').boundingBox(), blocks.locator('tr').nth(2).boundingBox()])
  expect(spanning!.y + spanning!.height).toBeCloseTo(below!.y + below!.height, 0)
  await expect(blocks.locator('img')).toHaveCount(2)
  for (const image of await blocks.locator('img').all()) {
    await expect.poll(() => image.evaluate(element => (element as HTMLImageElement).naturalWidth), { message: 'an image drew nothing' })
      .toBeGreaterThan(0)
  }
  await expect(page.locator('[data-part="chunks"] .chunks-head')).toHaveText('2 chunks · 120 characters, as indexed')
  expect(await sizesOffScale(page)).toEqual([])
  await page.screenshot({ path: `${SHOTS}/epub_section.png` })
  await page.setViewportSize({ width: 1280, height: 900 })
  // the mode switch under the pointer, raw and back: the raw text a switch away, the readable view never gone for good
  const raw = page.locator('[data-mode="raw"]')
  const rawAt = await raw.boundingBox()
  for (const turn of [1, 2]) {
    await raw.click()
    await expect(page.locator('[data-part="section-text"]')).toBeVisible()
    await expect(blocks).toHaveCount(0)
    inPlace(await raw.boundingBox(), rawAt, `raw, turn ${turn}`)
    await page.locator('[data-mode="readable"]').click()
    await expect(blocks).toBeVisible()
    inPlace(await raw.boundingBox(), rawAt, `readable, turn ${turn}`)
  }
  // previous and next under the pointer, section after section, their heading paths of different lengths; the record above
  // the analysis and the panes side by side on every one
  for (const [side, order] of [['next', [2, 3]], ['previous', [2, 1]]] as const) {
    const control = page.locator(`[data-part="${side}"]`)
    const at = await control.boundingBox()
    for (const index of order) {
      await control.click()
      await expect(page.locator('.view-title')).toHaveText(EPUB_PATHS[index]!)
      inPlace(await control.boundingBox(), at, `${side} before s${index + 1}`)
      expect(await layout(), `s${index + 1}`).toMatchObject({ recordAbove: true, panes: 'side by side' })
    }
  }
  // on a phone the panes stack, and nothing runs out sideways
  await page.setViewportSize({ width: 390, height: 900 })
  expect(await layout()).toMatchObject({ recordAbove: true, panes: 'stacked' })
  expect(await page.evaluate(() => document.documentElement.scrollWidth > document.documentElement.clientWidth)).toBe(false)
  await page.screenshot({ path: `${SHOTS}/epub_section_phone.png` })
  // and the check sees the layout broken where it is: the analysis set above the record, the panes forced side by side
  await page.addStyleTag({ content: '.epub-section { display: flex; flex-direction: column-reverse; } '
    + '[data-part="side-by-side"] { grid-template-columns: minmax(0, 1fr) minmax(0, 1fr) !important; }' })
  expect(await layout()).toMatchObject({ recordAbove: false, panes: 'side by side' })
})

// Every box in the analysis, to a tenth of a pixel and from the analysis's own corner, so a scroll to the control moves none:
// what an outline must never move (86.a, the operator: "the frame may move nothing in the design")
async function analysisBoxes(page: Page, root = '[data-part="analysis"]'): Promise<string[]> {
  return page.locator(root).first().evaluate(analysis => {
    const corner = analysis.getBoundingClientRect()
    return [...analysis.querySelectorAll('*')].map(element => {
      const box = element.getBoundingClientRect()
      return [box.x - corner.x, box.y - corner.y, box.width, box.height].map(value => value.toFixed(1)).join(',')
    })
  })
}

// what stands outlined: the book's blocks by the chunks they name, the chunks by their number, and how the first is drawn
async function coverLit(page: Page, root = '[data-part="analysis"]'): Promise<{ blocks: (string | null)[], chunks: (string | null)[], drawn: string[] }> {
  return page.locator(root).first().evaluate(analysis => {
    const lit = [...analysis.querySelectorAll(':is([data-part="epub-blocks"], [data-part="original"]) .cover-lit')]
    const chunks = [...analysis.querySelectorAll('[data-part="chunks"] .chunk.cover-lit')]
    const probe = document.createElement('span')
    probe.style.color = 'var(--color-annotation)'
    document.body.append(probe)
    const annotation = getComputedStyle(probe).color
    probe.remove()
    return { blocks: lit.map(element => element.getAttribute('data-chunks')), chunks: chunks.map(element => element.getAttribute('data-chunk')),
      drawn: [...new Set([...lit, ...chunks].map(element => {
        const style = getComputedStyle(element)
        return `${style.outlineStyle} ${style.outlineWidth} ${style.outlineColor === annotation ? 'annotation' : style.outlineColor}`
      }))] }
  })
}

const NONE_LIT = { blocks: [], chunks: [], drawn: [] }
const DASHED = ['dashed 2px annotation']

// 86.a (the operator, 5 Dec): the pointer on a chunk outlines every block of the book it holds, on a block the chunks that hold
// it, as a PDF page frames a block's box on its image; in the annotation's role, dashed, and nothing moves by a pixel
test('an EPUB chunk outlines the blocks it holds and a block the chunks that hold it, nothing moving (86.a)', async ({ page }) => {
  await anInventedEpub(page)
  await page.goto(`/#/licensed/epub/${EPUB_KEY}/s2`)
  await settled(page)
  const blocks = page.locator('[data-part="epub-blocks"]')
  await expect(blocks.locator('img')).toHaveCount(2)
  // measured once every image stands: a lazy one arriving as a hover scrolls to it moves what is below it, an outline never
  await expect.poll(() => blocks.locator('img').evaluateAll(images => images.every(image => (image as HTMLImageElement).naturalWidth > 0)))
    .toBe(true)
  await page.mouse.move(0, 0)
  const still = await analysisBoxes(page)
  // chunk 2: the list's second item, which chunk 1 holds too, the two items nested in it, the table's three rows and the
  // figure, and the chunk itself
  await page.locator('[data-part="chunks"] .chunk[data-chunk="2"]').hover()
  await expect.poll(() => coverLit(page)).toEqual({ blocks: ['1 2', '2', '2', '2', '2', '2', '2'], chunks: ['2'], drawn: DASHED })
  expect(await analysisBoxes(page), 'a box moved under the outline').toEqual(still)
  await page.screenshot({ path: `${SHOTS}/epub_cover.png` })
  await page.mouse.move(0, 0)
  await expect.poll(() => coverLit(page)).toEqual(NONE_LIT)
  // the list's second item, its own text and not the list inside it: it and both chunks that hold it
  await blocks.locator('li > .item').nth(1).hover()
  await expect.poll(() => coverLit(page)).toEqual({ blocks: ['1 2'], chunks: ['1', '2'], drawn: DASHED })
  expect(await analysisBoxes(page), 'a box moved under the outline').toEqual(still)
  await page.mouse.move(0, 0)
  await expect.poll(() => coverLit(page)).toEqual(NONE_LIT)
  // and the check sees a frame that moves things: a border in the outline's place
  await page.addStyleTag({ content: '.cover-lit { border: 2px solid; }' })
  await page.locator('[data-part="chunks"] .chunk[data-chunk="2"]').hover()
  await expect.poll(() => coverLit(page)).toMatchObject({ chunks: ['2'] })
  expect(await analysisBoxes(page)).not.toEqual(still)
})

// 86.a in an HTML section, on the free Wikipedia set as the API marks its original: every block a chunk holds, as the API names
// it, outlined while the pointer is on the chunk; a block's chunks while it is on the block; nothing moving
test('an HTML chunk outlines the blocks of the original it holds and a block its chunks, nothing moving (86.a)', async ({ page, request }) => {
  const WIKIPEDIA = 'wikipedia_trading_set'
  const work = await (await request.get(`/api/free/html/${WIKIPEDIA}`)).json() as { why_not: string | null, rows: { label: string, chunks: number }[] }
  test.skip(Boolean(work.why_not), 'no search index on this machine, as on a clone')
  const row = work.rows.find(one => one.chunks >= 3)!
  const section = await (await request.get(`/api/free/html/${WIKIPEDIA}/sections/${row.label}`)).json() as { original: string | null }
  test.skip(!section.original, 'no raw file to strip on this machine')
  // the blocks chunk 2 holds, as the API marked them, in the original's order
  const marks = [...section.original!.matchAll(/data-chunks="([^"]+)"/g)].map(found => found[1]!)
  const heldBy2 = marks.filter(mark => mark.split(' ').includes('2'))
  expect(heldBy2.length).toBeGreaterThan(0)
  await page.goto(`/#/free/html/${WIKIPEDIA}/${row.label}`)
  await settled(page)
  const entry = `[data-entry="${row.label}"]`
  await expect(page.locator(`${entry} [data-part="original"] [data-chunks]`)).toHaveCount(marks.length)
  await page.mouse.move(0, 0)
  const still = await analysisBoxes(page, entry)
  await page.locator(`${entry} [data-part="chunks"] .chunk[data-chunk="2"]`).hover()
  await expect.poll(() => coverLit(page, entry)).toEqual({ blocks: heldBy2, chunks: ['2'], drawn: DASHED })
  expect(await analysisBoxes(page, entry), 'a box moved under the outline').toEqual(still)
  await page.screenshot({ path: `${SHOTS}/html_cover.png` })
  await page.mouse.move(0, 0)
  await expect.poll(() => coverLit(page, entry)).toEqual(NONE_LIT)
  // the first block chunk 2 holds: it and the chunks it names
  await page.locator(`${entry} [data-part="original"] [data-chunks~="2"]`).first().hover()
  await expect.poll(() => coverLit(page, entry)).toEqual({ blocks: [heldBy2[0]], chunks: heldBy2[0]!.split(' '), drawn: DASHED })
  expect(await analysisBoxes(page, entry), 'a box moved under the outline').toEqual(still)
  await page.mouse.move(0, 0)
  await expect.poll(() => coverLit(page, entry)).toEqual(NONE_LIT)
})

// 88.a (the operator on a note's mark, 5 Dec: "a reference to 11: where to?"): the pointer resting on a mark shows its note's
// text in a card, and a click leads to the block the link names, in its section, brought into view and outlined as a chunk's
// blocks are, the layout not moved by the outline
test('a note\'s mark shows its note and leads to its block, brought into view and outlined, nothing moved (88.a)', async ({ page }) => {
  await anInventedEpub(page)
  // the target section as it stands without a target: its boxes, from the analysis's own corner
  await page.goto(`/#/licensed/epub/${EPUB_KEY}/s3`)
  await settled(page)
  const images = page.locator('[data-part="epub-blocks"] img')
  await expect.poll(() => images.evaluateAll(all => all.length > 0 && all.every(image => (image as HTMLImageElement).naturalWidth > 0))).toBe(true)
  const plain = await analysisBoxes(page)
  await page.goto(`/#/licensed/epub/${EPUB_KEY}/s2`)
  await settled(page)
  // the note's text in its card under the pointer
  const mark = page.locator('[data-part="note-mark"]')
  await mark.hover()
  const card = page.locator('[data-part="hover-card"]')
  await expect(card.locator('.card-title')).toHaveText('Note 7')
  await expect(card.locator('[data-part="note-text"]')).toHaveText(EPUB_NOTE)
  await expect(card).toBeInViewport()
  // a click leads to the block, the second row of the next section's table
  await mark.click()
  await expect.poll(() => decodeURIComponent(page.url())).toContain(`#/licensed/epub/${EPUB_KEY}/s3?block=6`)
  await settled(page)
  const target = page.locator('[data-part="epub-blocks"] .block-target')
  await expect(target).toHaveCount(1)
  await expect(target).toHaveAttribute('data-blocks', '6')
  await expect(target).toBeInViewport()
  expect(await target.evaluate(row => `${getComputedStyle(row).outlineStyle} ${getComputedStyle(row).outlineWidth}`)).toBe('dashed 2px')
  await page.mouse.move(0, 0)
  await expect.poll(() => images.evaluateAll(all => all.every(image => (image as HTMLImageElement).naturalWidth > 0))).toBe(true)
  expect(await analysisBoxes(page), 'a box moved under the target\'s outline').toEqual(plain)
  // and the check sees a frame that moves things: a border in the outline's place
  await page.addStyleTag({ content: '.block-target { border: 2px solid; }' })
  expect(await analysisBoxes(page)).not.toEqual(plain)
})

// 179 (the operator: "Lab has no indentation ... the same style and indentation concept"): every fold is the one FoldSection, its
// content exactly one indent step right of its title at every depth, and the folds of one depth at one x
async function foldsOffStep(page: Page): Promise<string[]> {
  return page.evaluate(() => {
    const probe = document.createElement('div')
    probe.style.width = 'var(--indent-step)'
    document.body.append(probe)
    const step = probe.getBoundingClientRect().width
    probe.remove()
    const off: string[] = []
    const rows = new Map<Element | null, number[]>()
    for (const fold of document.querySelectorAll<HTMLDetailsElement>('details.fold[open]:not(.flat):not(.mark-in-title)')) {
      const title = fold.querySelector(':scope > summary .fold-title')!.getBoundingClientRect().left
      const body = fold.querySelector<HTMLElement>(':scope > .fold-body')!
      const start = body.getBoundingClientRect().left + parseFloat(getComputedStyle(body).paddingLeft)
      const name = fold.className
      if (Math.abs(start - title - step) > 1) off.push(`${name}: content at ${Math.round(start - title)} px from its title, not ${step}`)
      // folds that are siblings in one container stand at one x
      const at = fold.getBoundingClientRect().left
      rows.set(fold.parentElement, [...rows.get(fold.parentElement) ?? [], at])
    }
    for (const [parent, xs] of rows) {
      if (Math.max(...xs) - Math.min(...xs) > 1) off.push(`folds in ${parent?.className ?? 'a container'} at x ${xs.map(Math.round).join(', ')}`)
    }
    return off
  })
}

test('every fold sets its content one indent step right of its title, and folds side by side stand at one x', async ({ page }) => {
  test.setTimeout(180_000)
  const views = [`/#/free/sources/${FINANCE}/page/5`, '/#/calls', '/#/errors', '/#/overview', '/#/shelf',
    '/#/free/html/wikipedia_trading_set/s1']
  const off: string[] = []
  let looked = 0
  for (const view of views) {
    await page.goto(view)
    await settled(page, OVERVIEW_LOADS)
    await openEveryFold(page)
    looked += await page.locator('details.fold[open]:not(.flat):not(.mark-in-title)').count()
    off.push(...(await foldsOffStep(page)).map(found => `${view}: ${found}`))
  }
  expect(off).toEqual([])
  expect(looked).toBeGreaterThan(5)
  // and the check sees a fold whose content stands at its title, as the Lab's once did: the details' fold, a moment
  await page.goto(`/#/free/sources/${FINANCE}/page/5`)
  await settled(page)
  await page.locator('details.details').evaluate(element => { (element as HTMLDetailsElement).open = true })
  await page.addStyleTag({ content: 'details.details > .fold-body { padding-left: 0 !important; }' })
  expect((await foldsOffStep(page)).join(' ')).toMatch(/details[^:]*: content at -?\d+ px from its title/)
})

// 159.a: at a phone's width no view scrolls sideways; a table or a grid wider than the window scrolls in its own box
test('no view scrolls sideways at 390 px, its tables scrolling in their own boxes', async ({ page, request }) => {
  test.setTimeout(180_000)
  await mockLibrarian(page)  // the Librarian with an answer, from the invented librarian (L1.a)
  const runs = (await (await request.get('/api/runs')).json() as { runs: { knowledge_base: string, run_id: number }[] }).runs
  const views = ['/#/overview', '/#/sources', '/#/shelf', `/#/free/sources/${FINANCE}`, `/#/free/sources/${FINANCE}/page/5`,
    '/#/pages?knowledge_base=free&state=issue', '/#/issues', '/#/errors', '/#/runs', '/#/prompts?version=judge%2F2', '/#/calls',
    '/#/librarian?tool=search&query=kelly', '/#/free/html/wikipedia_trading_set', '/#/free/html/wikipedia_trading_set/s1',
    ...runs.slice(-1).map(run => `/#/${run.knowledge_base}/runs/${run.run_id}`)]
  const sideways = () => page.evaluate(() => document.documentElement.scrollWidth > document.documentElement.clientWidth)
  await page.setViewportSize({ width: 390, height: 900 })
  const wide: string[] = []
  for (const view of views) {
    await page.goto(view)
    await settled(page, OVERVIEW_LOADS)
    if (await sideways()) wide.push(view)
  }
  expect(wide).toEqual([])
  // and the check sees a page that does scroll sideways
  await page.evaluate(() => document.querySelector('main')!.append(Object.assign(document.createElement('div'), { style: 'width: 2000px; height: 1px' })))
  expect(await sideways()).toBe(true)
})

type Box = { x: number, y: number, width: number, height: number }

// a control clicked again and again stays under the pointer: its box within a pixel of where it stood (the operator, 10 Nov)
function inPlace(box: Box | null, at: Box | null, what: string): void {
  expect(box, what).not.toBeNull()
  for (const side of ['x', 'y', 'width', 'height'] as const) {
    expect(Math.abs(box![side] - at![side]), `${what}: ${side}`).toBeLessThanOrEqual(1)
  }
}

// The operator, 10 Nov: "page forward and back jumps when clicked ... something like that must always be tested": next three times and back
// again, across neighbours whose titles and numbers differ in length, the boxes never move
test('previous and next stay under the pointer, article after article and page after page', async ({ page, request }) => {
  const WIKIPEDIA = 'wikipedia_trading_set'
  const work = await (await request.get(`/api/free/html/${WIKIPEDIA}`)).json() as {
    why_not: string | null, outline: { title: string, parent: string | null, label: string | null, first: string | null }[]
  }
  const pageTurns = async (titles: (string | RegExp)[], start: string): Promise<void> => {
    await page.goto(start)
    await settled(page)
    await expect(page.locator('.view-title')).toHaveText(titles[0])
    for (const [side, order] of [['next', titles.slice(1)], ['previous', titles.slice(0, -1).reverse()]] as const) {
      const control = page.locator(`[data-part="${side}"]`)
      const at = await control.boundingBox()
      for (const title of order) {
        await control.click()
        await expect(page.locator('.view-title')).toHaveText(title)
        inPlace(await control.boundingBox(), at, `${side} before ${title}`)
      }
    }
  }
  // the HTML view: four articles in a row, their titles of different lengths
  const tops = work.outline.filter(node => node.parent === null && (node.label ?? node.first))
  if (!work.why_not && tops.length >= 4) {
    const four = tops.slice(1, 5)
    expect(new Set(four.map(node => node.title.length)).size).toBeGreaterThan(1)
    await pageTurns(four.map(node => node.title), `/#/free/html/${WIKIPEDIA}/${four[0].label ?? four[0].first}`)
  }
  // the PDF page view: four pages in a row, from a one-digit page to a two-digit one where the work has them
  const numbers = [7]
  while (numbers.length < 4) {
    const detail = await (await request.get(`/api/free/works/${KELLY}/pages/${numbers.at(-1)}`)).json() as { next_page: number | null }
    if (detail.next_page === null) break
    numbers.push(detail.next_page)
  }
  test.skip(numbers.length < 4, 'the work has no four pages in a row')
  await pageTurns(numbers.map(number => new RegExp(`^\\s*PDF page ${number}(\\s|$)`)), `/#/free/sources/${KELLY}/page/${numbers[0]}`)
  await page.screenshot({ path: `${SHOTS}/pager.png` })
})

// The operator on accounting p. 305 (10 Nov): the description has no box and frames the figure it describes, dashed; the figure's
// eleven T-accounts stand as eleven boxes, as the reader grouped them
test('a description frames the figure it describes, and a grouped figure shows each container in its own box', async ({ page, request }) => {
  const ACCOUNTING = 'openstax_principles_of_accounting_v1'
  type Block = { id: string, block_class: string, text: string | null, attrs: Record<string, string>, bbox: number[] | null }
  const detail = await (await request.get(`/api/free/works/${ACCOUNTING}/pages/305`)).json() as { reading: { blocks: Block[] } | null }
  const blocks = detail.reading?.blocks ?? []
  const description = blocks.find(block => block.block_class === 'description' && !block.bbox && block.attrs.of)
  const grouped = blocks.find(block => block.attrs.grouped === '1' && block.text)
  test.skip(!description || !grouped, 'the export no longer holds this page as read on 10 Nov')
  await page.goto(`/#/free/sources/${ACCOUNTING}/page/305`)
  await settled(page)
  await page.locator(`[data-block="${description!.id}"]`).hover()
  const box = page.locator('.block-box.described')
  await expect(box).toBeVisible()
  await expect(box.locator('.block-box-label')).toHaveText(`${description!.id} describes ${description!.attrs.of}`)
  const containers = grouped!.text!.split(/\n[ \t]*\n/).filter(group => group.trim()).length
  await expect(page.locator(`[data-block="${grouped!.id}"] .text-group`)).toHaveCount(containers)
  await expect(page.locator(`[data-block="${grouped!.id}"] .block-attrs`)).toContainText('grouped=1')
  await page.screenshot({ path: `${SHOTS}/page_grouped_figure.png` })
})

test('the frame takes its name from the app config, names the page on show, and holds every view in a grouped menu', async ({ page, request }) => {
  const app = await (await request.get('/api/app')).json() as { title: string, subtitle: string | null }
  const detail = await (await request.get(`/api/free/works/${KELLY}/pages/7`)).json() as { title: string }
  await page.goto(`/#/free/sources/${KELLY}/page/7`)
  await settled(page)
  await expect(page.locator('.frame-title')).toContainText(app.title)
  await expect(page.locator('.frame-view')).toHaveText(`${detail.title} p. 7`)
  await expect(page).toHaveTitle(`${app.title} · ${detail.title} p. 7`)
  const button = page.getByRole('button', { name: 'Menu' })
  await button.click()
  await expect(page.locator('#frame-menu [data-group]')).toHaveCount(4)
  await page.screenshot({ path: `${SHOTS}/frame_menu.png` })
  await page.keyboard.press('Escape')
  await expect(page.locator('#frame-menu')).toHaveCount(0)
  await button.click()
  await page.locator('#frame-menu').getByRole('link', { name: 'Errors' }).click()
  await expect(page).toHaveURL(/#\/errors$/)
  await expect(page.locator('#frame-menu')).toHaveCount(0)
  await expect(page).toHaveTitle(`${app.title} · Errors`)
})

// 181.a (the operator on finance p. 5: "you see what the old judge looked like, applied to the page"): any judgement is shown on the
// page as it judged, the view marked as not the standing one (the annotation role, dashed, its glyph and words), and back; since
// #18 from its row in the page's form, beneath the reading it judged, and a reading other than the one shown by its own show
test('a judgement from the page\'s form is shown on the page as it judged, marked as recalled, and the standing view comes back', async ({ page, request }) => {
  const form = await formOf(request, FINANCE, 5)
  const shown = form.lab.find(reading => reading.shown)!
  const judge2 = shown.verdicts.find(one => one.version === 'judge/2' && !one.show_why_not)!
  expect(judge2.recall).toBeTruthy()
  const recalled = async (on: boolean) => {
    await expect(page.locator('[data-part="analysis"] h2 [data-part="show-standing"]')).toHaveCount(on ? 1 : 0)
    await expect(page.locator('[data-part="recall-chip"]')).toHaveCount(0)
    await expect(page.locator('[data-part="analysis"][data-overlay="yes"]')).toHaveCount(on ? 1 : 0)
    if (on) {
      const frame = await page.locator('[data-part="analysis"]').evaluate(element => getComputedStyle(element).outlineStyle)
      expect(frame).toBe('dashed')
    }
  }
  await page.goto(`/#/free/sources/${FINANCE}/page/5`)
  await settled(page)
  await recalled(false)
  // judge/2, a prototype's trial in the Lab: its finding on b12 struck by code, in the three voices, the code's ruling among them
  await page.locator('[data-part="page-form"] [data-tab="lab"]').click()
  await page.locator(`[data-part="page-form"] tbody[data-reading="${shown.key}"] tr.verdict-row:has(a.version:text-is("judge/2")) [data-part="recall"]`)
    .first().click()
  // the address names it, so it can be sent: the router keeps its colons and its slash as they are
  await expect.poll(() => decodeURIComponent(page.url())).toContain(`judgement=${judge2.recall}`)
  await settled(page)
  await recalled(true)
  await expect(page.locator('[data-part="analysis-recalled"]')).toContainText('recalled, not the standing view: judge/2 (prototype, never counts) on reading')
  // the row it came from framed, dashed, saying it is on the page
  const source = page.locator('[data-part="page-form"] tr.recalled-source')
  await expect(source).toHaveCount(1)
  await expect(source.locator('[data-part="recalled-here"]')).toHaveText('on the page')
  expect(await source.evaluate(element => getComputedStyle(element).outlineStyle)).toBe('dashed')
  await expect(page.locator('[data-part="analysis"] [data-block="b12"] [data-voice="code"]')).toHaveCount(1)
  await page.locator('[data-part="analysis"] [data-block="b12"]').hover()
  await expect(page.locator('.block-box.recalled')).toHaveCount(1)
  await page.screenshot({ path: `${SHOTS}/page_recalled.png` })
  // another reading shown alone: by its own show, or by its address where its show is greyed for its judges' (42.a) or is
  // its one judge's (23.a); no judge's findings on its blocks
  const other = form.readings.find(reading => !reading.shown && reading.recall)
  if (other) {
    await page.locator('[data-part="page-form"] [data-tab="readings"]').click()
    if (other.show_why_not || other.show_judge_recall) await page.goto(`/#/free/sources/${FINANCE}/page/5?judgement=${encodeURIComponent(other.recall!)}`)
    else await page.locator(`[data-part="page-form"] tbody[data-reading="${other.key}"] [data-part="show-reading"]`).click()
    await expect.poll(() => decodeURIComponent(page.url())).toContain(`judgement=${other.recall}`)
    await settled(page)
    await recalled(true)
    await expect(page.locator('[data-part="analysis-recalled"]')).toContainText('served before')
    await expect(page.locator('[data-part="analysis"] .block-findings [data-finding]')).toHaveCount(0)
  }
  // and back: the standing view, unmarked
  await page.locator('[data-part="show-standing"]').click()
  await settled(page)
  await recalled(false)
  await expect(page).not.toHaveURL(/judgement=/)
})

// 181.a (the operator on finance p. 5): the analysis, the original beside its reading, stands under a heading and a rule of its own,
// below the record and the page's form (#18), so it no longer runs on from them
test('a page sets its analysis apart under a heading and a rule, below everything that is said of the page', async ({ page }) => {
  await page.goto(`/#/free/sources/${FINANCE}/page/5`)
  await settled(page)
  const analysis = page.locator('[data-part="analysis"]')
  await expect(analysis.locator('h2.analysis-title')).toContainText('Analysis')
  // told by its form (179): a rule through the middle of its heading
  expect(await analysis.locator('h2.analysis-title').evaluate(element => getComputedStyle(element, '::after').borderTopStyle)).toBe('solid')
  // the image and the reading stand inside it, and everything said of the page above it
  await expect(analysis.locator('figure.original')).toHaveCount(1)
  await expect(analysis.locator('.reading')).toHaveCount(1)
  const top = (await analysis.boundingBox())!.y
  for (const above of ['[data-part="page-form"]', 'details.details']) {
    const box = await page.locator(above).first().boundingBox()
    if (box) expect(box.y + box.height).toBeLessThanOrEqual(top + 1)
  }
})

test('a page opens on one line of what matters, its details folded until asked for and then remembered', async ({ page }) => {
  await page.goto(`/#/free/sources/${KELLY}/page/7`)
  await settled(page)
  // the line is seen without scrolling, and so is the start of the original and its reading
  await expect(page.locator('.summary')).toBeInViewport()
  await expect(page.locator('.summary .image-mark.same')).toBeVisible()
  await expect(page.locator('.side-by-side')).toBeInViewport()
  // the readable view alone: no raw text beneath it (it stood there while "as served" was off, found 21 Nov); and the check
  // finds the raw text where it is, on "raw"
  await expect(page.locator('ol.blocks')).toBeVisible()
  await expect(page.locator('pre.raw')).toHaveCount(0)
  await page.locator('.mode button', { hasText: 'raw' }).click()
  await expect(page.locator('pre.raw')).toHaveCount(1)
  await page.locator('.mode button', { hasText: 'readable' }).click()
  const details = page.locator('details.details')
  await expect(details).not.toHaveAttribute('open')
  await page.screenshot({ path: `${SHOTS}/page_summary.png` })

  await details.locator('summary').click()
  await expect(details).toHaveAttribute('open')
  // the browser sets `open` at once but fires `toggle`, which stores the choice, as a task of its own: a reload before it
  // would lose the choice, so the check waits for the store (the cause of a check that failed now and then, 2026-11-06)
  await expect.poll(() => page.evaluate(() => localStorage.getItem('settings.v1'))).toContain('"pageDetailsOpen":true')
  await page.reload()
  await settled(page)
  await expect(page.locator('details.details')).toHaveAttribute('open')
  await page.screenshot({ path: `${SHOTS}/page_details.png` })
})

// The operator, 2026-11-10: a chapter opened, a page clicked, and on coming back it was folded again; now it stays open
test('a chapter the reader opened stands open again on coming back from one of its pages', async ({ page }) => {
  await page.goto('/#/free/sources/openstax_principles_of_finance_2e')
  await settled(page)
  // the first chapter that holds pages of its own: its table shows once it is open
  const chapter = page.locator('.outline > details[data-unit]:not([data-unit="outside"])').filter({ has: page.locator('> .fold-body > .unit-body > [data-part="own-pages"]') }).first()
  const unit = await chapter.getAttribute('data-unit')
  await chapter.locator('> summary').click()
  await chapter.locator('> .fold-body > .unit-body > [data-part="own-pages"] a').first().click()
  await expect(page).toHaveURL(/\/page\/\d+$/)
  await page.goBack()
  await settled(page)
  await expect(page.locator(`[data-unit="${unit}"]`)).toHaveAttribute('open', '')
})

// The EU regulation's recital heading is a unit title longer than a line: it wrapped below its marker, which stood alone
test('a chapter whose title is longer than a line keeps its marker beside it', async ({ page, request }) => {
  const EU = 'eu_delegated_regulation_2017_565'
  const response = await request.get(`/api/free/works/${EU}/pages`)
  test.skip(!response.ok(), 'the export holds no EU regulation')
  const { outline } = await response.json() as { outline: { id: string, title: string, parent: string | null }[] }
  const longest = outline.reduce((best, unit) => unit.title.length > best.title.length ? unit : best)
  await page.goto(`/#/free/sources/${EU}`)
  await settled(page)
  // since loader 7 the unit may stand nested, inside folded parents: open them first, the outermost first
  const parents: string[] = []
  for (let id = longest.parent; id; id = outline.find(unit => unit.id === id)?.parent ?? null) parents.unshift(id)
  for (const id of parents) await page.locator(`[data-unit="${id}"] > summary`).click()
  const head = page.locator(`[data-unit="${longest.id}"] > summary`)
  await expect(head).toBeVisible()
  const title = head.locator('.unit-title')
  await expect(title).toHaveText(longest.title)
  const [headBox, titleBox] = [await head.boundingBox(), await title.boundingBox()]
  // the title starts on the row's first line and wraps in its own cell; the marker is the cell's own first character
  // (159.a), so it can never stand alone above a wrapped title
  expect(titleBox!.y - headBox!.y).toBeLessThan(6)
  expect(titleBox!.height).toBeGreaterThan(30)
  // the mark is the title cell's own first element, the one fold's (179)
  expect(await title.locator('.fold-inline-mark').evaluate(element => getComputedStyle(element, '::before').content)).toContain('▸')
  await head.scrollIntoViewIfNeeded()
  await page.screenshot({ path: `${SHOTS}/work_chapters_long_title.png` })
})

// 179 steps 3a and 3b: every data table of every view is the library's, so they share one look; a reading's own table
// stands apart, as it is the page's content, not data
test('every data table of every view is the library\'s table', async ({ page, request }) => {
  test.setTimeout(180_000)
  const runs = (await (await request.get('/api/runs')).json() as { runs: { knowledge_base: string, run_id: number }[] }).runs
  const views = [`/#/free/sources/${FINANCE}`, `/#/free/sources/${FINANCE}/page/5`, '/#/issues', '/#/overview', '/#/runs',
    '/#/calls', '/#/errors', '/#/prompts?version=judge%2F2', '/#/shelf', '/#/sources', '/#/free/html/wikipedia_trading_set',
    ...runs.slice(-1).map(run => `/#/${run.knowledge_base}/runs/${run.run_id}`)]
  const own: string[] = []
  for (const view of views) {
    await page.goto(view)
    await settled(page, OVERVIEW_LOADS)
    await openEveryFold(page)
    if (view.endsWith('/sources/' + FINANCE)) await page.locator('[data-part="routes-toggle"]').click()
    own.push(...(await page.locator('main table:not(.data-table):not(.cells)').evaluateAll(tables =>
      tables.map(table => `${table.className || table.tagName}`))).map(name => `${view}: ${name}`))
  }
  expect(own).toEqual([])
  // and the check sees a table that is not the library's
  await page.evaluate(() => document.querySelector('main')!.append(Object.assign(document.createElement('table'), { className: 'own' })))
  expect(await page.locator('main table:not(.data-table):not(.cells)').count()).toBe(1)
})

// The operator, 2026-11-09: rows ran into each other; every list parts its rows with one fine line, the same token everywhere,
// between rows only, so the first row has none
test('the rows of every list are parted by the same fine line, the chapters included', async ({ page }) => {
  await page.goto('/#/sources')
  await settled(page)
  // the token as the browser computes it, read from an element that wears it
  const token = await page.evaluate(() => {
    const probe = document.createElement('span')
    probe.style.color = 'var(--color-row-rule)'
    document.body.append(probe)
    const colour = getComputedStyle(probe).color
    probe.remove()
    return colour
  })
  const topRule = (selector: string): Promise<string> => page.locator(selector).first().evaluate(element => {
    const style = getComputedStyle(element)
    return `${style.borderTopWidth} ${style.borderTopStyle} ${style.borderTopColor}`
  })
  const expectParted = async (first: string, second: string): Promise<void> => {
    await expect(page.locator(second).first()).toBeVisible()
    expect(await topRule(first)).toMatch(/^0px/)
    expect(await topRule(second)).toBe(`1px solid ${token}`)
  }
  await expectParted('.works tbody tr:nth-child(1) td', '.works tbody tr:nth-child(2) td')
  // a work with many chapters side by side: since loader 7 the Kelly paper's chapters all stand under its title
  await page.goto('/#/free/sources/eu_delegated_regulation_2017_565')
  await settled(page)
  await expectParted('.outline > details:nth-of-type(1)', '.outline > details:nth-of-type(2)')
  await page.goto('/#/issues')
  await settled(page)
  // the first work's group: its title row, then its first page beneath a line
  await expectParted('.grouped-rows tbody:nth-of-type(1) tr:nth-child(1) th', '.grouped-rows tbody:nth-of-type(1) tr:nth-child(2) td')
  await page.screenshot({ path: `${SHOTS}/issues_ruled.png` })

  // a page's details, a key-value list: the same line between its pairs, through both columns
  await page.goto(`/#/free/sources/${KELLY}/page/4`)
  await settled(page)
  await page.locator('details.details > summary').click()
  await expectParted('.details dl > dt:nth-of-type(1)', '.details dl > dt:nth-of-type(2)')
  expect(await topRule('.details dl > dt:nth-of-type(2) + dd')).toBe(`1px solid ${token}`)
  // and every block of the readable reading in a fine box of its own, in the same colour
  const box = await page.locator('.blocks > .block').first().evaluate(element => {
    const style = getComputedStyle(element)
    return [style.borderTopWidth, style.borderRightWidth, style.borderBottomWidth, style.borderLeftWidth, style.borderTopColor].join(' ')
  })
  expect(box).toBe(`1px 1px 1px 1px ${token}`)
  await page.screenshot({ path: `${SHOTS}/page_boxes.png` })
})

// The operator, 16 Nov ("purely visual finalizing only"): the details' stage 3 says one fact a line, each named, as the page's
// head does: why the judge looked, its verdict, and which judge it was; a page it left out says only why
test('the details\' judge stage says why, the verdict and the judge each on a named line, an unjudged page only why', async ({ page, request }) => {
  const FINANCE = 'openstax_principles_of_finance_2e'
  const ACCOUNTING = 'openstax_principles_of_accounting_v1'
  type Detail = { check: { judged: boolean, why_judged: string, verdict: { verdict: string, outcome: string } | null, judge: { version: string | null, model: string } | null } }
  for (const [work, number] of [[FINANCE, 113], [FINANCE, 21], [ACCOUNTING, 524]] as const) {
    const { check } = await (await request.get(`/api/free/works/${work}/pages/${number}`)).json() as Detail
    await page.goto(`/#/free/sources/${work}/page/${number}`)
    await settled(page)
    // the three stages fold open beneath the Check row (H1.a)
    const checkRow = page.locator('[data-label="Check"]')
    if ((await checkRow.getAttribute('open')) === null) await checkRow.locator('> summary .fold-label').click()
    const stage3 = checkRow.locator('[data-stage="3"]')
    const labels = ['Why:', ...(check.verdict ? ['Verdict:'] : []), ...(check.judge ? ['Judge:'] : [])]
    await expect(stage3.locator('.line-label')).toHaveText(labels)
    await expect(stage3.locator('[data-part="stage3-why"] .line-value')).toHaveText(check.why_judged)
    if (check.verdict) await expect(stage3.locator('[data-part="stage3-verdict"] .line-value')).toContainText(`${check.verdict.verdict}, counts as ${check.verdict.outcome}`)
    if (check.judge?.version) await expect(stage3.locator('[data-part="judge-version"]')).toHaveText(check.judge.version)
    // each line below the one before it
    const tops = await stage3.locator('.labelled-line').evaluateAll(lines => lines.map(line => line.getBoundingClientRect().top))
    tops.forEach((top, at) => { if (at > 0) expect(top).toBeGreaterThan(tops[at - 1]) })
    await stage3.scrollIntoViewIfNeeded()
    await checkRow.screenshot({ path: `${SHOTS}/details_stage3_${number}.png` })
  }
})

// 146.a, 147.a, 150.a, #18: the review's showcase page lists every judgement in its form, beneath the reading it judged, each
// saying its kind and its verdict in the API's words, a person's beside the judges'; a void finding named as code's; its
// details give the three stages one by one, then a person
test('a page lists its judgements beneath their readings in its form, and its details give the three stages, then a person', async ({ page, request }) => {
  const detail = await (await request.get(`/api/free/works/${FINANCE}/pages/5`)).json() as {
    form: FormJson, check: { verdict: { findings: { void: boolean }[] } | null }
  }
  const verdicts = detail.form.readings.flatMap(reading => reading.verdicts)
  const trials = detail.form.lab.flatMap(reading => reading.verdicts)
  test.skip(verdicts.length + trials.length < 2, 'the export holds no page judged more than once')
  await page.goto(`/#/free/sources/${FINANCE}/page/5`)
  await settled(page)
  const form = page.locator('[data-part="page-form"]')
  await expect(form.locator('[role="tab"]')).toHaveText([`Readings ${detail.form.readings_count}`, `Lab ${detail.form.lab_count}`,
    `Verdicts ${detail.form.verdicts.count}`])
  // every reading folded open, in Readings and in the Lab: each verdict once, beneath its reading, newest first, its kind and
  // its words the API's, a judge's own word struck where code overruled it
  for (const [tab, held] of [['readings', verdicts], ['lab', trials]] as const) {
    await form.locator(`[data-tab="${tab}"]`).click()
    for (const mark of await form.locator('[data-part="fold-reading"][aria-expanded="false"]:not([disabled])').all()) await mark.click()
    await expect(form.locator('tr.verdict-row')).toHaveCount(held.length)
    await expect(form.locator('tr.verdict-row > td:first-child [data-kind]')).toHaveText(held.map(one => one.kind_said))
    await expect(form.locator('tr.verdict-row .result')).toHaveText(held.map(verdictText))
    // and the reason a column apart, the Verdicts tab's own short form for a judge, a person's reason (47.a)
    await expect(form.locator('tr.verdict-row [data-part="reason"]')).toHaveText(held.map(one => one.reason_said ?? ''))
    await page.screenshot({ path: `${SHOTS}/page_judgements_${tab}.png` })
  }
  // the Verdicts tab: the verdicts as shown, on the served reading (decision 26), its caption the API's, the standing marked
  await form.locator('[data-tab="verdicts"]').click()
  await expect(form.locator('[data-part="verdicts-said"]')).toContainText(detail.form.verdicts.said)
  await expect(form.locator('tr[data-verdict-row]')).toHaveCount(detail.form.verdicts.rows.length)
  expect(await form.locator('tr[data-verdict-row]').evaluateAll(rows => rows.map(row => row.getAttribute('data-standing'))))
    .toEqual(detail.form.verdicts.rows.map(one => String(one.standing)))
  await page.screenshot({ path: `${SHOTS}/page_verdicts.png` })
  await page.locator('[data-label="Check"] > summary .fold-label').click()
  for (const stage of ['1', '2', '3', 'person']) await expect(page.locator(`[data-stage="${stage}"]`)).toBeVisible()
  if (detail.check.verdict?.findings.some(finding => finding.void)) {
    await page.locator('.found-at button').first().click()
    const mark = page.locator('.blocks [data-part="void"]').first()
    await expect(mark).toHaveText("struck: the judge's evidence names no difference")
    // the rule in the library's card (203.a)
    await mark.hover()
    await expect(page.locator('[data-part="hover-card"] [data-row="rule"]')).toContainText('strings it quotes stand in the block and in the PDF\'s text layer')
    await page.screenshot({ path: `${SHOTS}/page_void_finding.png` })
  }
})

// error classes: the findings by kind, block class and work, void apart, stage 2 beside, each class opening its pages
test('the errors list the findings by kind, block class and work, and a class opens its pages', async ({ page, request }) => {
  const { classes } = await (await request.get('/api/error-classes')).json() as {
    classes: { stage: string, void: boolean, source_id: string, pages: number[] }[]
  }
  test.skip(classes.length === 0, 'the export holds no finding')
  await page.goto('/#/errors')
  await settled(page)
  const counting = classes.filter(one => one.stage === 'judge' && !one.void).length
  await expect(page.locator('[data-table="judge"] tbody tr')).toHaveCount(counting)
  await expect(page.locator('[data-table="stage2"] tbody tr')).toHaveCount(classes.filter(one => one.stage === 'stage 2').length)
  const first = page.locator('[data-table="stage2"] tbody tr').first()
  await first.locator('details.pages > summary').click()
  await expect(first.locator('.page-links a').first()).toBeVisible()
  await page.screenshot({ path: `${SHOTS}/errors.png` })
  await first.locator('.page-links a').first().click()
  await expect(page).toHaveURL(/#\/free\/sources\/.+\/page\/\d+$/)
})

// 148.a: every prompt version with its state, its hash as frozen, and its change from the version before, the words marked
test('the prompts stand in a tab per part, a folded row per version, and a version opens to its change', async ({ page, request }) => {
  type File = { part: string | null, sha256: string, frozen_sha256: string | null,
    diff: { parts: { changed: boolean }[] | null }[] | null }
  const { parts, versions } = await (await request.get('/api/prompts')).json() as {
    parts: { key: string, label: string }[], versions: { version: string, state: string, previous: string | null, files: File[] }[]
  }
  await page.goto('/#/prompts')
  await settled(page)
  // a version whose text nobody holds, or a file of no part, stands in a tab of its own (#18)
  const apart = versions.filter(version => !version.files.length || version.files.some(file => !file.part))
  await expect(page.locator('[data-tab]')).toHaveCount(parts.length + (apart.length ? 1 : 0))
  // every file of every version stands once, in the tab of its part, its state beside it
  for (const part of parts) {
    await page.locator(`[data-tab="${part.key}"]`).click()
    const mine = versions.filter(version => version.files.some(file => file.part === part.key))
    await expect(page.locator('tbody.version')).toHaveCount(mine.length)
    for (const version of mine) {
      await expect(page.locator(`tbody[data-version="${version.version}"] [data-part="state"]`)).toHaveText(version.state)
    }
  }
  // the versions without text in that tab, each saying so where its hash would stand
  const textless = versions.filter(version => !version.files.length)
  if (textless.length) {
    await page.locator('[data-tab="other"]').click()
    for (const version of textless) {
      await expect(page.locator(`tbody[data-version="${version.version}"] [data-part="no-text"]`)).toHaveText('no text')
    }
  }
  // a version whose change replaced words in a line: one rewritten whole (page/2 beside page/1) has added and removed lines,
  // and no words to mark
  const changed = versions.find(version => version.previous
    && version.files.some(file => file.diff?.some(line => line.parts?.some(part => part.changed))))
  test.skip(!changed, 'no version changed words in a line of the one before it')
  // a page's link opens the version's tab and row
  await page.goto(`/#/prompts?version=${encodeURIComponent(changed!.version)}`)
  await settled(page)
  await expect(page.locator(`tbody[data-version="${changed!.version}"] .diff .changed`).first()).toBeVisible()
  // the table, an opened version's text included, stays inside the window
  expect(await page.evaluate(() => document.documentElement.scrollWidth <= document.documentElement.clientWidth)).toBe(true)
  await page.screenshot({ path: `${SHOTS}/prompts.png` })
})

// The operator's 6.a: an HTML work opens from Sources as its outline by heading, and a section shows its chunks, each in its box
test('an HTML work opens from Sources by its headings, and a section shows its chunks in boxes', async ({ page, request }) => {
  const WIKIPEDIA = 'wikipedia_trading_set'
  const work = await (await request.get(`/api/free/html/${WIKIPEDIA}`)).json() as {
    why_not: string | null, sections: number, outline: { id: string, title: string, parent: string | null, label: string | null }[]
  }
  test.skip(Boolean(work.why_not), 'no search index on this machine, as on a clone')
  await page.goto('/#/sources')
  await settled(page)
  // its sections in its coverage card (U1.a), as the API counts them
  type Listed = { id: string, ladder: { rungs: { level: string, said: string }[] } | null }
  const listed = (await (await request.get('/api/works')).json() as Listed[]).find(one => one.id === WIKIPEDIA)!
  if (listed.ladder) {
    await page.locator(`tr[data-work="${WIKIPEDIA}"] .ladder-card`).focus()
    await expect(page.locator(`tr[data-work="${WIKIPEDIA}"] [data-row="text served"] .card-said`))
      .toHaveText(listed.ladder.rungs[0]!.said)
  }
  else await expect(page.locator(`tr[data-work="${WIKIPEDIA}"] [data-cell="coverage"]`)).toContainText(`${work.sections} sections by heading`)
  await page.locator(`tr[data-work="${WIKIPEDIA}"] a.work-title`).click()
  await expect(page).toHaveURL(new RegExp(`#/free/html/${WIKIPEDIA}$`))
  await settled(page)
  // a heading without text of its own (rule 4) is no link; its parent opens it
  const algorithmic = work.outline.find(node => node.title === 'Algorithmic trading' && node.parent === null)!
  const history = work.outline.find(node => node.title === 'History' && node.parent === algorithmic.id)!
  expect(history.label).toBeNull()
  await page.locator(`[data-node="${algorithmic.id}"] > summary`).click()
  await expect(page.locator(`[data-node="${history.id}"] > summary .unit-title`)).toHaveText('History')
  await expect(page.locator(`[data-node="${history.id}"] > summary a`)).toHaveCount(0)
  await page.screenshot({ path: `${SHOTS}/html_outline.png` })
  await page.locator(`[data-node="${algorithmic.id}"] > summary a.unit-title`).click()
  await expect(page).toHaveURL(new RegExp(`#/free/html/${WIKIPEDIA}/${algorithmic.label}$`))
  // the whole article opens (the operator, 10 Nov), every section of it with its chunks, the one clicked marked
  const article = await (await request.get(`/api/free/html/${WIKIPEDIA}/articles/${algorithmic.label}`)).json() as {
    entries: { label: string | null, section: { chunks: unknown[], not_found: number } | null }[]
  }
  const labelled = article.entries.filter(entry => entry.label)
  await expect(page.locator('article.entry[data-entry]')).toHaveCount(labelled.length)
  const own = page.locator(`[data-entry="${algorithmic.label}"]`)
  await expect(own).toHaveClass(/chosen/)
  const section = await (await request.get(`/api/free/html/${WIKIPEDIA}/sections/${algorithmic.label}`)).json() as { chunks: unknown[], not_found: number }
  await expect(own.locator('.chunk')).toHaveCount(section.chunks.length)
  expect(section.not_found).toBe(0)
  await expect(page.locator('.chunk')).toHaveCount(article.entries.reduce((sum, entry) => sum + (entry.section?.chunks.length ?? 0), 0))
  // the original beside its chunks, as line 1's function strips it
  await expect(own.locator('[data-part="original"]')).not.toBeEmpty()
  await page.screenshot({ path: `${SHOTS}/html_section.png` })
  // a heading dropped as noise stands greyed at its place, and opens its original with no chunks (the operator's 2.a)
  const outline = (await (await request.get(`/api/free/html/${WIKIPEDIA}`)).json() as { outline: { dropped: string | null }[] }).outline
  const dropped = outline.find(node => node.dropped)
  test.skip(!dropped, 'no raw file to strip on this machine')
  await page.goto(`/#/free/html/${WIKIPEDIA}/${dropped!.dropped}`)
  const entry = page.locator(`[data-entry="${dropped!.dropped}"]`)
  await expect(entry.locator('[data-part="chunks-why-not"]')).toContainText('not indexed')
  await expect(entry.locator('.chunk')).toHaveCount(0)
  await expect(entry).toBeInViewport()
})

// line 1's formula mark (10 Nov): the original typesets a formula once, the chunks keep the LaTeX the index holds, and
// the indexed text's line breaks stand as paragraphs
test('an HTML section typesets its formulas in the original, keeps their LaTeX in the chunks, and parts its paragraphs', async ({ page, request }) => {
  const WIKIPEDIA = 'wikipedia_trading_set'
  const work = await (await request.get(`/api/free/html/${WIKIPEDIA}`)).json() as {
    why_not: string | null, outline: { id: string, title: string, parent: string | null, label: string | null }[]
  }
  test.skip(Boolean(work.why_not), 'no search index on this machine, as on a clone')
  const sharpe = work.outline.find(node => node.title === 'Sharpe ratio' && node.parent === null)
  const definition = work.outline.find(node => node.title === 'Definition' && node.parent === sharpe?.id)
  test.skip(!definition?.label, 'the index holds no Sharpe ratio article')
  const section = await (await request.get(`/api/free/html/${WIKIPEDIA}/sections/${definition!.label}`)).json() as {
    original: string | null, chunks: { text: string }[]
  }
  test.skip(!section.original?.includes('data-tex'), 'no raw file to strip on this machine')
  await page.goto(`/#/free/html/${WIKIPEDIA}/${definition!.label}`)
  await settled(page)
  const own = page.locator(`[data-entry="${definition!.label}"]`)
  // the section asked for comes into view in its article's scroll
  await expect(own).toBeInViewport()
  const formulas = own.locator('[data-part="original"] span[data-tex]')
  await expect(formulas.first().locator('.katex')).toBeVisible()
  // no picture of the formula beside its typesetting: it would show twice
  await expect(own.locator('[data-part="original"] span[data-image*="displaystyle"]')).toHaveCount(0)
  // the dashed line's hint only when asked for
  await expect(page.locator('[data-part="overlap-legend"]')).toHaveCount(0)
  const breaks = section.chunks[0].text.split('\n').length
  await expect(own.locator('.chunk').first().locator('.paragraph')).toHaveCount(breaks)
  await page.screenshot({ path: `${SHOTS}/html_formula.png` })
})

test('a blocked page says why in the provider\'s own words, in its line and in its work\'s list', async ({ page, request }) => {
  const listed = await (await request.get(`/api/free/works/${KELLY}/pages`)).json() as {
    pages: { pdf_page: number, check: { state: string }, error_message: string | null }[]
  }
  const blocked = listed.pages.find(row => row.check.state === 'blocked' && row.error_message)
  test.skip(!blocked, 'the export holds no blocked page with an error message for this work')
  await page.goto(`/#/free/sources/${KELLY}/page/${blocked!.pdf_page}`)
  await settled(page)
  await expect(page.locator('.summary .error-message')).toHaveText(blocked!.error_message!)
  await page.screenshot({ path: `${SHOTS}/page_blocked.png` })
  await page.goto(`/#/free/sources/${KELLY}`)
  await settled(page)
  await asTable(page)
  await expect(page.locator(`tr[data-page="${blocked!.pdf_page}"] .why`)).toHaveText(blocked!.error_message!)
})

test('a page the reader declined says so by its route, where the provider gave no sentence', async ({ page, request }) => {
  const ACCOUNTING = 'openstax_principles_of_accounting_v1'
  const listed = await (await request.get(`/api/free/works/${ACCOUNTING}/pages`)).json() as {
    pages: { pdf_page: number, route: string, error_message: string | null, from_fallback: boolean }[]
  }
  const declined = listed.pages.find(row => row.from_fallback && !row.error_message && row.route.includes('declined'))
  test.skip(!declined, 'the export holds no declined page for this work')
  await page.goto(`/#/free/sources/${ACCOUNTING}`)
  await settled(page)
  await asTable(page)
  await pick(page, 'state', 'blocked')
  await expect(page.locator(`tr[data-page="${declined!.pdf_page}"] .why`)).toHaveText(declined!.route)
  await page.screenshot({ path: `${SHOTS}/work_pages_declined.png` })
})

test('a PDF page opens straight from its number', async ({ page }) => {
  await page.goto(`/#/free/sources/${KELLY}`)
  await settled(page)
  await page.locator('.page-jump input').fill('7')
  await page.locator('.page-jump input').press('Enter')
  await expect(page).toHaveURL(new RegExp(`#/free/sources/${KELLY}/page/7$`))
  await settled(page)
  await expect(page.locator('.original img')).toBeVisible()
})

test('an address from before the knowledge base was part of it still opens its page', async ({ page }) => {
  await page.goto(`/#/sources/${KELLY}/page/7`)
  await expect(page).toHaveURL(new RegExp(`#/free/sources/${KELLY}/page/7$`))
  await settled(page)
  await expect(page.locator('.original img')).toBeVisible()
})

// #18: a page read more than once lists its readings in its form, the one shown marked, each a row of the API's words; what a
// reading was (its key, its purpose, why it was chosen) stands in its card under the pointer, the API's rows, never in a column
test('a page that was read again lists its readings, the one shown marked, its bookkeeping in each row\'s card', async ({ page, request }) => {
  const form = await formOf(request, FINANCE, 5)
  test.skip(form.readings.length < 2, 'the export holds no page read more than once')
  await page.goto(`/#/free/sources/${FINANCE}/page/5`)
  await settled(page)
  const readings = page.locator('[data-part="page-form"] [data-panel="readings"] tbody[data-reading]')
  expect(await readings.evaluateAll(bodies => bodies.map(body => body.getAttribute('data-reading')))).toEqual(form.readings.map(one => one.key))
  await expect(readings.locator('.reading-row .result')).toHaveText(form.readings.map(one => one.result_said))
  // the one shown marked by a glyph and a word, every other a show of its own
  const shown = form.readings.find(one => one.shown)!
  await expect(page.locator(`tbody[data-reading="${shown.key}"] [data-part="shown"]`)).toHaveText('● served')
  // every other reading a show of its own: active; its one judge's, "show judge" (23.a); or greyed where two or more judges
  // beneath it show it with their findings (42.a)
  const others = form.readings.filter(one => !one.shown && one.recall)
  await expect(page.locator('[data-part="page-form"] [data-part="show-reading"]'))
    .toHaveCount(others.filter(one => !one.show_why_not && !one.show_judge_recall).length)
  await expect(page.locator('[data-part="page-form"] [data-part="show-judge"]')).toHaveCount(others.filter(one => one.show_judge_recall).length)
  await expect(page.locator('[data-part="page-form"] [data-part="show-reading-off"]')).toHaveCount(others.filter(one => one.show_why_not).length)
  // its card holds the API's rows, label for label and value for value
  await page.locator(`tbody[data-reading="${shown.key}"] .reading-row .time-cell .hover-card-host`).focus()
  const card = page.locator('[data-part="hover-card"]')
  await expect(card.locator('.card-label')).toHaveText(shown.hover.map(row => row.label))
  await expect(card.locator('.card-value')).toHaveText(shown.hover.map(row => row.value))
  await page.screenshot({ path: `${SHOTS}/page_readings.png` })
  // and the check sees a card that drops a row: its last taken out, a moment
  await card.locator('.card-row').last().evaluate(element => element.remove())
  expect(await card.locator('.card-label').allTextContents()).not.toEqual(shown.hover.map(row => row.label))
})

// 166.a (the operator): a page a person accepted still showed only the judge's "issue"; a person's standing verdict now stands beside
// the state wherever it stands, its reason and note in the hover, counted in the state's chip. p. 635 is accepted, p. 524 noted
test('a person\'s verdict stands beside the state in the page, its work, the Issues and the overview', async ({ page, request }) => {
  const ACCOUNTING = 'openstax_principles_of_accounting_v1'
  type Mark = { standing: string, reason: string | null, note: string | null }
  const markOf = async (pdfPage: number) => (await (await request.get(`/api/free/works/${ACCOUNTING}/pages/${pdfPage}`)).json() as {
    person: Mark, check: { state: string }, listed_state: string })
  const [accepted, noted] = [await markOf(635), await markOf(524)]
  expect(accepted.person.standing).toBe('accepted')
  expect(noted.person.standing).toBe('noted')
  // the page's head: beside the judge's state, the person's word, the reason in the hover
  await page.goto(`/#/free/sources/${ACCOUNTING}/page/635`)
  await settled(page)
  const head = page.locator('.summary [data-person="accepted"]')
  await expect(head).toHaveText('accepted')
  // under the pointer a card of data, no browser tooltip (179): the verdict and its reason
  await head.hover()
  await expect(page.locator('[data-part="hover-card"] [data-row="verdict"] .card-value')).toHaveText('accepted')
  await expect(page.locator('[data-part="hover-card"] [data-row="reason"] .card-value')).toHaveText(accepted.person.reason!)
  await page.screenshot({ path: `${SHOTS}/page_person.png` })
  await page.goto(`/#/free/sources/${ACCOUNTING}/page/524`)
  await settled(page)
  await expect(page.locator('.summary [data-person="noted"]')).toHaveText('noted')
  // the work: each page's row, and a person's verdicts counted once, in their own facet, as many as the API counted (stage C:
  // never again beside a state as well, the viewer's tip 5)
  type Count = { value: string, count: number }
  const summary = (await (await request.get(`/api/free/works/${ACCOUNTING}/pages`)).json() as { summary: { people: Count[] } }).summary
  const accepts = summary.people.find(count => count.value === 'accepted')!
  await page.goto(`/#/free/sources/${ACCOUNTING}`)
  await settled(page)
  await page.locator('.facet-trigger[data-facet="person"]').click()
  await expect(page.locator('.facet-option[data-facet="person"][data-value="accepted"] .facet-count')).toHaveText(String(accepts.count))
  await page.keyboard.press('Escape')
  await asTable(page)
  await expect(page.locator('tr[data-page="635"] [data-person="accepted"]')).toHaveText('accepted')
  await expect(page.locator('tr[data-page="524"] [data-person="noted"]')).toHaveText('noted')
  // the Issues: the mark in its row, in the fold of what a person settled where it is settled (211.a), and "a person" one
  // click away
  await page.goto('/#/issues')
  await settled(page)
  if (noted.listed_state === 'decided_by_a_person') await page.locator('[data-part="decided"] > summary').click()
  await expect(page.locator(`tr[data-page="free/${ACCOUNTING}/524"] [data-person="noted"]`)).toHaveText('noted')
  await pick(page, 'person', 'noted')
  await expect(page.locator(`tr[data-page="free/${ACCOUNTING}/524"]`)).toBeVisible()
  await expect(page.locator('tbody tr[data-page] [data-person="noted"]')).toHaveCount(await page.locator('tbody tr[data-page]').count())
  // the pages a person accepted, through the page list's filter, as many as the API lists (O3.a: the overview's table is gone)
  const acceptedPages = (await (await request.get('/api/pages', { params: { person: 'accepted' } })).json() as { rows: unknown[] }).rows
  await page.goto('/#/pages?person=accepted')
  await settled(page)
  await expect(page.locator('.facet-count-label')).toHaveText(new RegExp(`^${acceptedPages.length.toLocaleString('en')} of `))
})

// 178.a (the operator on finance p. 5, b12: "a pity that 'The judge's evidence:' is not on a new line beneath"): a
// finding speaks with up to three voices and a person with a fourth, each its own labelled line, in this order
test('a finding speaks one voice a line: the judge, the code, the judge\'s evidence, then a person', async ({ page, request }) => {
  // a person's two manual parts (188.a) follow their verdict where they gave them; the assessment names the judge it rates
  const LABELS: Record<string, RegExp> = { judge: /^The judge's finding:$/, code: /^The code's ruling:$/, evidence: /^The judge's evidence:$/,
    // a person's verdict says its moment, and "replaced" where a later one replaced it (45.a)
    person: /^A person's verdict, \d{1,2} Nov, \d{2}:\d{2}(, replaced)?:$/, correction: /^Manual correction by a person:$/,
    assessment: /^A person's assessment of (the judge|judge\/\d+):$/ }
  type Person = { applies: boolean, correction: string | null, judge_assessment: string | null, given_at: string | null }
  type Block = { id: string, findings: { void: boolean, evidence: string | null }[], people: Person[],
    correction: { text: string, given_at: string | null } | null }
  // the correction that stands is drawn first in its block (229.a), so beneath the findings only an earlier one speaks
  const personVoices = (block: Block) => (person: Person) => ['person',
    ...(person.correction && !(block.correction?.text === person.correction && block.correction.given_at === person.given_at) ? ['correction'] : []),
    ...(person.judge_assessment ? ['assessment'] : [])]
  type Shown = { reading: { blocks: Block[] } }
  // each voice's label in order, each lower on the page than the one before it: a line of its own
  async function voicesOf(work: string, pdfPage: number, blockId: string): Promise<string[]> {
    await page.goto(`/#/free/sources/${work}/page/${pdfPage}`)
    await settled(page)
    const voices = page.locator(`[data-block="${blockId}"] .block-findings [data-voice]`)
    await expect(voices.first()).toBeVisible()
    const placed = await voices.evaluateAll(lines => lines.map(line => ({
      voice: line.getAttribute('data-voice')!, label: line.querySelector('.part-label')?.textContent ?? '',
      weight: Number(getComputedStyle(line.querySelector('.part-label')!).fontWeight), top: line.getBoundingClientRect().top })))
    placed.forEach((line, at) => {
      expect(line.label).toMatch(LABELS[line.voice])
      expect(line.weight, `${line.label} in bold`).toBeGreaterThanOrEqual(700)
      if (at > 0) expect(line.top).toBeGreaterThan(placed[at - 1].top)
    })
    // the evidence itself stands beneath its label
    const evidence = page.locator(`[data-block="${blockId}"] .block-findings .evidence`).first()
    const label = page.locator(`[data-block="${blockId}"] .block-findings [data-voice="evidence"]`).first()
    expect((await evidence.boundingBox())!.y).toBeGreaterThan((await label.boundingBox())!.y)
    return placed.map(line => line.voice)
  }
  // finance p. 5, b12: the judge's finding, voided by code, and its evidence; no person has judged it
  const FINANCE_5 = await (await request.get(`/api/free/works/${FINANCE}/pages/5`)).json() as Shown
  const b12 = FINANCE_5.reading.blocks.find(block => block.id === 'b12')!
  expect(b12.findings[0].void).toBe(true)
  expect(await voicesOf(FINANCE, 5, 'b12')).toEqual(['judge', 'code', 'evidence', ...b12.people.filter(one => one.applies).flatMap(personVoices(b12))])
  await page.locator('[data-block="b12"]').scrollIntoViewIfNeeded()
  await page.screenshot({ path: `${SHOTS}/finding_voices.png` })
  // accounting p. 635, b08: the judge's finding and its evidence, then a person's accept
  const ACCOUNTING = 'openstax_principles_of_accounting_v1'
  const p635 = await (await request.get(`/api/free/works/${ACCOUNTING}/pages/635`)).json() as Shown
  const b08 = p635.reading.blocks.find(block => block.id === 'b08')!
  const voices = await voicesOf(ACCOUNTING, 635, 'b08')
  expect(voices).toContain('person')
  expect(voices).toEqual([...b08.findings.flatMap(one => ['judge', ...(one.void ? ['code'] : []), ...(one.evidence ? ['evidence'] : [])]),
    ...b08.people.filter(one => one.applies).flatMap(personVoices(b08))])
})

// 229.a (the operator, 12 Nov: "what you really want to see first is the correction"), after 188.a on finance p. 94, b05 ("both must be marked as a manual change"): a person's correction stands first in its block, marked as manual and
// not served yet, the reader's text muted beneath it; their verdict, its note and their assessment of the judge stay
// beneath the finding's voices, the correction not drawn again there
test('a person\'s correction stands first in its block, the reading muted beneath it, the assessment beneath the finding', async ({ page, request }) => {
  type Person = { block: string | null, applies: boolean, correction: string | null, judge_assessment_text: string | null }
  type Block = { id: string, text: string | null, people: Person[], correction: { text: string } | null }
  const detail = await (await request.get(`/api/free/works/${FINANCE}/pages/94`)).json() as { reading: { blocks: Block[] } }
  const b05 = detail.reading.blocks.find(block => block.id === 'b05')!
  const person = b05.people.find(one => one.applies && one.correction)!
  expect(b05.correction?.text).toBe(person.correction)
  await page.goto(`/#/free/sources/${FINANCE}/page/94`)
  await settled(page)
  const shown = page.locator('[data-block="b05"]')
  const standing = shown.locator('[data-part="standing-correction"]')
  await expect(standing.locator('.part-label').first()).toHaveText('Manual correction by a person')
  await expect(standing.locator('[data-part="correction-given"]')).toContainText('not served yet')
  await expect(standing.locator('[data-part="correction-content"]')).toHaveText(person.correction!)
  expect(await standing.locator('[data-part="correction-content"]').evaluate(element => getComputedStyle(element).borderLeftStyle)).toBe('dashed')
  // the reading beneath, as the reader wrote it, labelled and in the muted colour, never struck
  await expect(standing.locator('[data-part="as-read-said"]')).toHaveText('The reading, as the reader wrote it:')
  const asRead = shown.locator('[data-part="as-read"]')
  await expect(asRead).toHaveText(b05.text!.trim())
  const colour = (selector: string) => page.locator(selector).first().evaluate(element => getComputedStyle(element).color)
  expect(await colour('[data-block="b05"] [data-part="as-read"] .block-body')).toBe(await colour('[data-block="b05"] .block-head'))
  const correctionTop = (await standing.boundingBox())!.y
  expect((await asRead.boundingBox())!.y).toBeGreaterThan(correctionTop)
  const findings = shown.locator('.block-findings')
  expect((await findings.boundingBox())!.y).toBeGreaterThan((await asRead.boundingBox())!.y)
  const voices = await findings.locator('[data-voice]').evaluateAll(lines => lines.map(line => line.getAttribute('data-voice')))
  expect(voices.slice(-2)).toEqual(['person', 'assessment'])
  await expect(findings.locator('[data-part="correction"]')).toHaveCount(0)
  await expect(findings.locator('[data-voice="assessment"] .assessment')).toHaveText(person.judge_assessment_text!)
  await shown.scrollIntoViewIfNeeded()
  await page.screenshot({ path: `${SHOTS}/finding_correction.png` })
})

// 229.a on accounting p. 524: tables corrected over a table the reader marked unreadable, which holds no text to show
// beneath the correction; the line beneath says so rather than label nothing
test('a correction over a table the reader could not read says the reading holds no text there', async ({ page, request }) => {
  const ACCOUNTING = 'openstax_principles_of_accounting_v1'
  type Unread = { id: string, rows: unknown[] | null, text: string | null, segments: unknown[] | null, correction: { rows: unknown[] | null } | null }
  const p524 = await (await request.get(`/api/free/works/${ACCOUNTING}/pages/524`)).json() as { reading: { blocks: Unread[] } }
  const unread = p524.reading.blocks.filter(block => block.correction?.rows && !block.rows && !block.text && !block.segments)
  test.skip(!unread.length, 'accounting p. 524 holds no correction over an unreadable table today')
  await page.goto(`/#/free/sources/${ACCOUNTING}/page/524`)
  await settled(page)
  for (const block of unread) {
    const corrected = page.locator(`[data-block="${block.id}"] [data-part="standing-correction"]`)
    await expect(corrected.locator('[data-part="correction-content"] table.cells tr')).toHaveCount(block.correction!.rows!.length)
    await expect(corrected.locator('[data-part="as-read-said"]')).toHaveText('The reading holds no text for this block.')
  }
  await page.locator(`[data-block="${unread[0].id}"]`).screenshot({ path: `${SHOTS}/correction_over_unreadable.png` })
})

// accounting p. 398, b04: the first verdict given from the page view (verdict 32), a note with a correction of a list item
// that has no finding, which the page did not show before 229.a; it stands first, the person's verdict and note beneath
test('a text correction of a block without findings stands first, its verdict and note beneath (accounting p. 398, b04)', async ({ page, request }) => {
  const ACCOUNTING = 'openstax_principles_of_accounting_v1'
  type Person = { applies: boolean, note: string | null, correction: string | null }
  type Block = { id: string, findings: unknown[], people: Person[], correction: { text: string, rows: unknown[] | null } | null }
  const detail = await (await request.get(`/api/free/works/${ACCOUNTING}/pages/398`)).json() as { reading: { blocks: Block[] } }
  const b04 = detail.reading.blocks.find(block => block.id === 'b04')!
  test.skip(!b04.correction, 'accounting p. 398, b04 carries no correction today')
  expect(b04.findings).toEqual([])
  expect(b04.correction!.rows).toBeNull()
  await page.goto(`/#/free/sources/${ACCOUNTING}/page/398`)
  await settled(page)
  const shown = page.locator('[data-block="b04"]')
  await expect(shown.locator('[data-part="standing-correction"] [data-part="correction-content"]')).toHaveText(b04.correction!.text)
  await expect(shown.locator('[data-part="correction-given"]')).toContainText('not served yet')
  await expect(shown.locator('[data-part="as-read-said"]')).toHaveText('The reading, as the reader wrote it:')
  const person = b04.people.find(one => one.applies && one.correction)!
  await expect(shown.locator('.block-findings [data-part="person-note"]')).toHaveText(person.note!)
  await shown.scrollIntoViewIfNeeded()
  await shown.screenshot({ path: `${SHOTS}/correction_without_findings.png` })
})

// 204.a (the operator on finance p. 119: the correction of a table showed as its HTML source): a table block's correction stands as a
// table, drawn as a reading's table is, dashed as a person's, first in its block (229.a); the page is found at run time,
// among those a person settled
test('a person\'s correction of a table stands as a table, never as its source', async ({ page, request }) => {
  type Detail = { reading: { blocks: { id: string, correction: { rows: unknown[] | null } | null }[] } | null }
  const issues = (await (await request.get('/api/issues')).json() as { rows: { source_id: string, pdf_page: number }[] }).rows
  let found: { work: string, page: number, block: string, rows: number } | null = null
  for (const row of issues) {
    const detail = await (await request.get(`/api/free/works/${row.source_id}/pages/${row.pdf_page}`)).json() as Detail
    const block = detail.reading?.blocks.find(one => one.correction?.rows)
    if (block) {
      found = { work: row.source_id, page: row.pdf_page, block: block.id, rows: block.correction!.rows!.length }
      break
    }
  }
  test.skip(!found, 'no listed page holds a person\'s correction of a table today')
  await page.goto(`/#/free/sources/${found!.work}/page/${found!.page}`)
  await settled(page)
  await page.locator('.mode button', { hasText: 'readable' }).click()
  const correction = page.locator(`[data-block="${found!.block}"] [data-part="standing-correction"] [data-part="correction-content"]`)
  await expect(correction.locator('table.cells tr')).toHaveCount(found!.rows)
  await expect(correction).not.toContainText('<table')
  expect(await correction.evaluate(element => getComputedStyle(element).borderLeftStyle)).toBe('dashed')
  await correction.scrollIntoViewIfNeeded()
  await page.screenshot({ path: `${SHOTS}/finding_table_correction.png` })
})

// line 1 on accounting p. 398 (12 Nov): a cell's <br>, which page/1 allows, drew as a space, so a journal entry read as if
// both amounts stood on one line. The break is drawn now; a table without one is drawn as before (Kelly p. 7)
test('a line break in a table cell is drawn as a line, and a table without one as before', async ({ page, request }) => {
  const ACCOUNTING = 'openstax_principles_of_accounting_v1'
  type Cell = { segments: { kind: string, content: string }[] }
  type Detail = { reading: { blocks: { id: string, rows: Cell[][] | null }[] } }
  const p398 = await (await request.get(`/api/free/works/${ACCOUNTING}/pages/398`)).json() as Detail
  const b05 = p398.reading.blocks.find(block => block.id === 'b05')!
  const breaks = b05.rows!.map(row => row.map(cell => cell.segments.filter(segment => segment.kind === 'br').length))
  expect(breaks.flat().some(count => count > 0)).toBe(true)
  await page.goto(`/#/free/sources/${ACCOUNTING}/page/398`)
  await settled(page)
  const table = page.locator('[data-block="b05"] table.cells')
  expect(await table.locator('tr').evaluateAll(rows => rows.map(row => [...row.children].map(cell => cell.querySelectorAll('br').length)))).toEqual(breaks)
  // the debit account on one line, the credit account on the next: the first cell is two lines high, its amount beside it
  const lineHeight = await table.locator('td').first().evaluate(cell => parseFloat(getComputedStyle(cell).lineHeight))
  const first = (await table.locator('td').first().boundingBox())!
  expect(first.height).toBeGreaterThan(1.8 * lineHeight)
  await table.scrollIntoViewIfNeeded()
  await page.locator('[data-block="b05"]').screenshot({ path: `${SHOTS}/table_cell_breaks.png` })
  const p7 = await (await request.get(`/api/free/works/${KELLY}/pages/7`)).json() as Detail
  expect(p7.reading.blocks.some(block => block.rows)).toBe(true)
  await page.goto(`/#/free/sources/${KELLY}/page/7`)
  await settled(page)
  await expect(page.locator('table.cells br')).toHaveCount(0)
})

// 213.b (the operator, 12 Nov: "this really is the last proper feature before the freeze"): the check's app is started without
// --allow-verdicts, so a page has no control and the one write route refuses. The dialog's look is checked with the form
// answered as a switched-on app answers it and the correction's preview answered with the cells the API gives for the
// block, and nothing is ever sent. The page is found at run time: one whose first finding names a table
test('a page offers no verdict where the app is read-only, and the panel opens over the page on a block, moving nothing, never sending (V1.a)', async ({ page, request }) => {
  type Block = { id: string, block_class: string, body?: string | null, rows: unknown[] | null,
    correction: { text: string, rows: unknown[] | null } | null }
  type Detail = { focus?: string | null, reading: { blocks: Block[] } | null }
  const form = await (await request.get('/api/verdict')).json() as { enabled: boolean, why_not: string | null }
  expect(form.enabled).toBe(false)
  const refused = await request.post('/api/verdict', { data: { knowledge_base: 'free', work: KELLY, pdf_page: 4, verdict: 'note', reason: 'other', note: 'never sent' } })
  expect(refused.status()).toBe(403)
  const issues = (await (await request.get('/api/issues')).json() as { rows: { source_id: string, pdf_page: number }[] }).rows
  let found: { work: string, page: number, block: Block } | null = null
  for (const row of issues) {
    const detail = await (await request.get(`/api/free/works/${row.source_id}/pages/${row.pdf_page}`)).json() as Detail
    const block = detail.reading?.blocks.find(one => one.id === detail.focus && one.block_class === 'table')
    if (block) {
      found = { work: row.source_id, page: row.pdf_page, block }
      break
    }
  }
  test.skip(!found, 'no listed page has a first finding on a table today')
  // the field starts from the correction that stands for the block (229.a), else from the block's own text
  const prefill = found!.block.correction?.text ?? found!.block.body ?? ''
  const cells = found!.block.correction ? found!.block.correction.rows : found!.block.rows
  await page.setViewportSize({ width: 1280, height: 900 })
  await page.goto(`/#/free/sources/${found!.work}/page/${found!.page}`)
  await settled(page)
  await expect(page.locator('[data-part="give-verdict"]')).toHaveCount(0)
  await expect(page.locator('[data-part="verdict-mark"]')).toHaveCount(0)

  let sent = 0
  await page.route('**/api/verdict', route => {
    if (route.request().method() !== 'GET') {
      sent++
      return route.abort()
    }
    return route.fulfill({ json: { ...form, enabled: true, why_not: null, propose: { available: false, why_not: 'no active correction version' } } })
  })
  await page.route('**/api/verdict/preview', route => route.fulfill({ json: { rows: cells } }))
  await page.route('**/api/verdict/propose', route => {
    sent++
    return route.abort()
  })
  await page.reload()
  await settled(page)
  // where everything stands before the panel opens
  const places = async () => page.evaluate(() => [...['.view-title', '[data-part="page-facts"]', '.reading', '.original-pane'].map(selector => {
    const box = document.querySelector(selector)?.getBoundingClientRect()
    return box ? [Math.round(box.x), Math.round(box.y), Math.round(box.width), Math.round(box.height)].join(',') : 'none'
  }), `page ${document.documentElement.scrollHeight}`])
  const before = await places()
  // the ⚖ on the block the finding names, always shown there, opens the panel on that block
  await page.locator(`[data-block="${found!.block.id}"] [data-part="verdict-mark"]`).click()
  const panel = page.locator('[data-part="verdict-panel"]')
  await expect(panel).toBeVisible()
  expect(await places(), 'the panel moved the page').toEqual(before)
  // once it has slid in (160 ms), it stands against the window's right edge
  await expect.poll(async () => { const box = (await panel.boundingBox())!; return Math.round(box.x + box.width) }).toBe(1280)
  // nothing laid over the rest of the page: a point left of the panel is the page's own, and the page still scrolls
  expect(await page.evaluate(() => document.elementFromPoint(40, 450)?.closest('.page-view') !== null), 'a backdrop covers the page').toBe(true)
  const scrolled = await page.evaluate(async () => {
    const from = window.scrollY
    window.scrollBy(0, 120)
    await new Promise(resolve => requestAnimationFrame(resolve))
    return window.scrollY !== from || document.documentElement.scrollHeight <= window.innerHeight
  })
  expect(scrolled, 'the page beneath does not scroll').toBe(true)
  await expect(page.locator(`[data-block="${found!.block.id}"]`)).toHaveClass(/verdict-about/)
  await expect(panel.locator('[data-part="block"]')).toHaveValue(found!.block.id)
  await expect(panel.locator('[data-part="current-text"]')).toHaveText(prefill)
  await expect(panel.locator('[data-part="correction-field"]')).toHaveValue(prefill)
  if (cells?.length) await expect(panel.locator('[data-part="correction-preview"] table.cells tr')).toHaveCount(cells.length)
  // ✦ propose says why it cannot, and asks nothing
  await expect(panel.locator('[data-part="propose"]')).toBeDisabled()
  await expect(panel.locator('[data-part="propose-why-not"]')).toHaveText('no active correction version')
  // a verdict and a reason before it can be sent; chosen here, and still not sent
  await expect(panel.locator('[data-part="send"]')).toBeDisabled()
  await panel.locator('[data-verdict="note"]').click()
  await panel.locator('[data-part="reason"]').selectOption('reading_wrong')
  await expect(panel.locator('[data-part="send"]')).toBeEnabled()
  await page.screenshot({ path: `${SHOTS}/verdict_panel.png` })
  // Esc with a change asks before it is lost; Keep keeps it, Close closes
  await page.keyboard.press('Escape')
  await expect(panel.locator('[data-part="panel-ask"]')).toBeVisible()
  await panel.locator('[data-part="discard"]').click()
  await expect(panel).toHaveCount(0)
  // on a phone it comes from the window's foot, as wide as the window
  await page.setViewportSize({ width: 390, height: 800 })
  await page.locator('[data-part="give-verdict"]').click()
  await expect.poll(async () => {
    const narrow = (await page.locator('[data-part="verdict-panel"]').boundingBox())!
    return [Math.round(narrow.x), Math.round(narrow.width), Math.round(narrow.y + narrow.height)]
  }).toEqual([0, 390, 800])
  await page.screenshot({ path: `${SHOTS}/verdict_panel_390.png` })
  expect(sent).toBe(0)
})

// The operator on cloud patterns, 21 Nov ("when I ask AI I need an hourglass while it runs"; "Record the verdict should close the
// panel at once and then show a short toast"). Invented answers over a free paper's page, from the browser: the app is
// read-only and calls no model. The page's own blocks give the block's id, never its text
type VerdictFixture = { form: Record<string, unknown>, block: string }
async function verdictFixture(page: Page, request: APIRequestContext): Promise<VerdictFixture> {
  const form = await (await request.get('/api/verdict')).json() as Record<string, unknown>
  const detail = await (await request.get(`/api/free/works/${KELLY}/pages/4`)).json() as { reading: { blocks: { id: string }[] } | null }
  const block = detail.reading?.blocks[0]?.id ?? 'b01'
  await page.setViewportSize({ width: 1280, height: 900 })
  return { form: { ...form, enabled: true, why_not: null, propose: { available: true, why_not: null } }, block }
}

// a verdict the page and the header say waits for the export (E1.a), invented
const WAITS = (block: string) => ({ knowledge_base: 'free', source_id: KELLY, pdf_page: 4, block, verdict: 'note',
  given_at: new Date().toISOString(), by_a_person: true })

function aProposalFor(block: string) {
  return { state: 'proposed', agrees_with_judge: null, agrees_said: null, image_shows: 'an invented reading of the image',
    correction: null, flags: [], why: null, cost_usd: 0.0312, version: 'correction/2', model: 'an-invented-model', diff: [],
    prefill: { verdict: 'note', reason: 'reading_wrong', block, judge_assessment: null, note: 'an invented note from the model',
      correction: null, said: 'filled by an invented model; nothing is recorded until a person records it' } }
}

test('a call a person waits on turns and counts its seconds, still under reduced motion, on Run and on ✦ fill with AI (21 Nov)', async ({ page, request }) => {
  // the verdict's form before the app first loads, which asks for it once on every view (E1.a)
  const { form, block } = await verdictFixture(page, request)
  await page.route('**/api/verdict', route => route.fulfill({ json: form }))
  await page.route('**/api/verdict/preview', route => route.fulfill({ json: { rows: null } }))
  // Run on the Librarian, its call held back for a while
  await mockLibrarian(page)
  await page.route('**/api/librarian/call', async route => {
    await new Promise(resolve => setTimeout(resolve, 2500))
    const body = route.request().postDataJSON() as { tool: string, arguments: Record<string, unknown> }
    return route.fulfill({ json: librarianAnswer(body.tool, body.arguments) })
  })
  const animation = (selector: string) => page.locator(selector).first().evaluate(element => getComputedStyle(element).animationName)
  for (const motion of ['no-preference', 'reduce'] as const) {
    await page.emulateMedia({ reducedMotion: motion })
    await page.goto('/#/librarian?tool=search')
    await settled(page)
    await page.locator('[data-field="query"] input').fill(`kelly ${motion}`)
    await page.locator('[data-part="run"]').click()
    const run = page.locator('[data-part="run"]')
    await expect(run).toBeDisabled()
    await expect(run.locator('[data-part="running-words"]')).toHaveText('calling the librarian … 0 s')
    await expect(run.locator('[data-part="running-words"]')).toHaveText('calling the librarian … 1 s', { timeout: 3000 })
    // the mark turns, and stands still for a reader who asked for less motion, the words counting on
    if (motion === 'reduce') expect(await animation('[data-part="run"] .running-mark')).toBe('none')
    else expect(await animation('[data-part="run"] .running-mark')).not.toBe('none')
    await expect(run).toHaveText('Run', { timeout: 5000 })
  }
  await page.emulateMedia({ reducedMotion: 'no-preference' })
  // ✦ fill with AI, its proposal held back for a while: the panel busy, the button turning and counting, then the form filled
  await page.route('**/api/verdict/propose', async route => {
    await new Promise(resolve => setTimeout(resolve, 2500))
    return route.fulfill({ json: aProposalFor(block) })
  })
  await page.goto(`/#/free/sources/${KELLY}/page/4`)
  await settled(page)
  await page.locator('[data-part="give-verdict"]').click()
  const panel = page.locator('[data-part="verdict-panel"]')
  await panel.locator('[data-part="block"]').selectOption(block)
  await panel.locator('[data-part="propose"]').click()
  await expect(panel).toHaveAttribute('aria-busy', 'true')
  await expect(panel.locator('[data-part="propose"]')).toBeDisabled()
  await expect(panel.locator('[data-part="propose"] [data-part="running-words"]')).toHaveText(/^asking the model … \d+ s$/)
  await page.screenshot({ path: `${SHOTS}/verdict_proposing.png` })
  await expect(panel.locator('[data-part="note"]')).toHaveValue('an invented note from the model', { timeout: 5000 })
  await expect(panel).toHaveAttribute('aria-busy', 'false')
  await expect(panel.locator('[data-part="proposal-cost"]')).toHaveText('0.031 USD')
})

test('a recorded verdict closes the panel, says so in a toast, waits on its page, and the header follows its export to its end (21 Nov, E1.a)', async ({ page, request }) => {
  test.setTimeout(90_000)
  const { form, block } = await verdictFixture(page, request)
  const started = new Date().toISOString()
  const status = (finished: number, running: boolean) => ({ knowledge_base: 'free', running, pending: false, finished, last_error: null,
    last_finished_at: null, started_at: running ? started : null, expected_seconds: running ? 300 : null, waiting: running ? [WAITS(block)] : [] })
  let recorded = false
  let done = false
  let polls = 0
  await page.route('**/api/verdict', route => {
    if (route.request().method() === 'POST') {
      recorded = true
      return route.fulfill({ json: { verdict_id: 41, reading_key: 'k', route_before: 'vision reading', export: status(3, true) } })
    }
    // the export runs for five polls after the record, then has finished
    done = done || (recorded && ++polls > 5)
    return route.fulfill({ json: { ...form, exports: [done ? status(4, false) : status(3, recorded)] } })
  })
  // the page as the API serves it, its recorded verdict waiting until the export has finished
  let loaded = 0
  await page.route(`**/api/free/works/${KELLY}/pages/4`, async route => {
    loaded++
    const response = await route.fetch()
    return route.fulfill({ response, json: { ...await response.json(), waiting: recorded && !done ? [WAITS(block)] : [] } })
  })
  await page.goto(`/#/free/sources/${KELLY}/page/4`)
  await settled(page)
  await expect(page.locator('[data-part="export-badge"]')).toHaveCount(0)
  await page.locator('[data-part="give-verdict"]').click()
  const panel = page.locator('[data-part="verdict-panel"]')
  await panel.locator('[data-part="block"]').selectOption(block)
  await panel.locator('[data-verdict="note"]').click()
  await panel.locator('[data-part="reason"]').selectOption('reading_wrong')
  await panel.locator('[data-part="send"]').click()
  // the panel gone at once, nothing asked; the toast near the top right, a polite status, how long and where to follow it
  await expect(panel).toHaveCount(0)
  const toast = page.locator('[data-toast]')
  await expect(toast.locator('[data-part="toast-text"]')).toHaveText(`Verdict recorded · ${block} · note — the index rebuild may take about 5 minutes`)
  await expect(toast.locator('[data-part="toast-detail"]')).toHaveText('the free export runs in the background: follow it at the hourglass in the header')
  await expect(page.locator('[data-part="toasts"]')).toHaveAttribute('role', 'status')
  // at the right, just beneath the header, so it never covers the hourglass it points to
  const box = (await toast.boundingBox())!
  const head = (await page.locator('.frame-header').boundingBox())!
  expect([Math.round(1280 - box.x - box.width) <= 24, box.y >= head.y + head.height, box.y <= head.y + head.height + 24])
    .toEqual([true, true, true])
  await toast.hover()  // held while pointed at, past its 4 s
  // the page shows the verdict at once, waiting for the export
  await expect(page.locator('[data-label="Check"] [data-part="waiting-verdict"]')).toContainText(`your verdict: note · ${block} · recorded`)
  // the header: the hourglass turning and its clock; a click opens what it serves
  const badge = page.locator('[data-part="export-badge"]')
  await expect(badge.locator('[data-part="export-clock"]')).toHaveText('free export · 1 of about 5 min')
  const animation = () => badge.locator('.hourglass').evaluate(element => getComputedStyle(element).animationName)
  expect(await animation()).not.toBe('none')
  await page.emulateMedia({ reducedMotion: 'reduce' })
  expect(await animation()).toBe('none')
  await page.emulateMedia({ reducedMotion: 'no-preference' })
  await page.screenshot({ path: `${SHOTS}/verdict_toast.png` })
  await badge.locator('[data-part="export-running"]').click()
  await expect(badge.locator('[data-part="export-waiting"]')).toContainText(`${KELLY} · p. 4 · ${block} · note`)
  await badge.locator('[data-part="export-running"]').click()
  await toast.hover()
  // its end: the toast's line, the header's served, the page loaded again and its verdict no longer waiting
  const before = loaded
  await expect(toast.locator('[data-part="toast-detail"]')).toHaveText('served from now on', { timeout: 20_000 })
  await expect(badge.locator('[data-part="export-served"]')).toBeVisible()
  await expect.poll(() => loaded).toBeGreaterThan(before)
  await expect(page.locator('[data-part="waiting-verdict"]')).toHaveCount(0)
  await expect(toast).toHaveCount(1)
  // the header's served stands its 4 s and goes; and the check sees a toast go where none holds it, the pointer away
  await expect(badge).toHaveCount(0, { timeout: 5000 })
  await page.mouse.move(10, 890)
  await expect(toast).toHaveCount(0, { timeout: 4500 })
})

// 202.a, #18: a judge's rules for the reader stand beneath the judgement that proposed them in the page's form, read-only, never
// applied; the page is found at run time among those listed
test('a judge\'s rules for the reader stand beneath its judgement in the page\'s form, never applied', async ({ page, request }) => {
  const issues = (await (await request.get('/api/issues')).json() as { rows: { source_id: string, pdf_page: number }[] }).rows
  let found: { work: string, page: number, tab: 'readings' | 'lab', reading: FormReadingJson, rule: string } | null = null
  for (const row of issues) {
    const form = await formOf(request, row.source_id, row.pdf_page)
    for (const tab of ['readings', 'lab'] as const) {
      const reading = form[tab].find(one => one.verdicts.some(verdict => verdict.rules.length))
      if (reading && !found) {
        found = { work: row.source_id, page: row.pdf_page, tab, reading, rule: reading.verdicts.find(verdict => verdict.rules.length)!.rules[0].rule! }
      }
    }
    if (found) break
  }
  test.skip(!found, 'no listed page holds a judge\'s rules for the reader today')
  await page.goto(`/#/free/sources/${found!.work}/page/${found!.page}`)
  await settled(page)
  const form = page.locator('[data-part="page-form"]')
  await form.locator(`[data-tab="${found!.tab}"]`).click()
  const body = form.locator(`tbody[data-reading="${found!.reading.key}"]`)
  const mark = body.locator('[data-part="fold-reading"]')
  if (await mark.getAttribute('aria-expanded') === 'false') await mark.click()
  const rules = body.locator('[data-part="reader-rules"]').first()
  await expect(rules.locator('.part-label')).toHaveText('Proposals for the reader, never applied:')
  await expect(rules.locator('.rule-text').first()).toHaveText(found!.rule)
  // the row above it is the verdict that proposed them, a judge's
  const above = await rules.evaluate(element => element.closest('tr')!.previousElementSibling?.querySelector('[data-kind]')?.getAttribute('data-kind'))
  expect(above).toBe('judge')
  await rules.scrollIntoViewIfNeeded()
  await page.screenshot({ path: `${SHOTS}/page_reader_rules.png` })
})

// 210.a, #18: a reading read beside the pipeline (a reader prototype's, a test reading) stands in the Lab, never among the
// readings, and shows on the page by its own show; the page is found at run time among those listed
test('a reading read beside the pipeline stands in the Lab, never among the readings, and shows on the page', async ({ page, request }) => {
  const issues = (await (await request.get('/api/issues')).json() as { rows: { source_id: string, pdf_page: number }[] }).rows
  let found: { work: string, page: number, reading: FormReadingJson } | null = null
  for (const row of issues) {
    const form = await formOf(request, row.source_id, row.pdf_page)
    const pipeline = new Set(form.readings.map(one => one.key))
    // its own show active: not greyed for its judges (42.a), nor taken by its one judge's (23.a)
    const reading = form.lab.find(one => one.recall && !one.show_why_not && !one.show_judge_recall && !pipeline.has(one.key))
    if (reading) {
      found = { work: row.source_id, page: row.pdf_page, reading }
      break
    }
  }
  test.skip(!found, 'no listed page holds a reading read beside the pipeline today')
  const lab = found!.reading
  await page.goto(`/#/free/sources/${found!.work}/page/${found!.page}`)
  await settled(page)
  const form = page.locator('[data-part="page-form"]')
  await expect(form.locator(`[data-panel="readings"] tbody[data-reading="${lab.key}"]`)).toHaveCount(0)
  await form.locator('[data-tab="lab"]').click()
  const row = form.locator(`[data-panel="lab"] tbody[data-reading="${lab.key}"] .reading-row`)
  await expect(row.locator('[data-kind]')).toHaveText('reading')
  await expect(row.locator('.result')).toHaveText(lab.result_said)
  await row.locator('[data-part="show-reading"]').click()
  await settled(page)
  await expect(page.locator('[data-part="analysis-recalled"]')).toContainText(`(${lab.test_reading ? 'test reading' : 'prototype'}), never served`)
  // the Lab stays open on the reading shown, its row framed
  await expect(form.locator('[data-tab="lab"]')).toHaveAttribute('aria-selected', 'true')
  await expect(form.locator(`tbody[data-reading="${lab.key}"] tr.reading-row.recalled-source`)).toHaveCount(1)
  await page.screenshot({ path: `${SHOTS}/page_lab_reading.png` })
})

// #18 (the operator, 10 Nov: "something like that must always be tested"): a page's form, its tabs and a reading's fold clicked
// again and again, never moves a control: each tab's box and the fold's mark stay within a pixel of where they stood
test('a page\'s form keeps its tabs and its folds under the pointer, tab after tab and fold after fold (#18)', async ({ page, request }) => {
  const form = await formOf(request, FINANCE, 5)
  await page.setViewportSize({ width: 1280, height: 900 })
  await page.goto(`/#/free/sources/${FINANCE}/page/5`)
  await settled(page)
  const tabs = ['readings', 'lab', 'verdicts']
  const tab = (name: string) => page.locator(`[data-part="page-form"] [data-tab="${name}"]`)
  await tab('readings').scrollIntoViewIfNeeded()
  const boxes = () => Promise.all(tabs.map(name => tab(name).boundingBox()))
  const at = await boxes()
  for (const name of ['lab', 'verdicts', 'readings', 'verdicts', 'lab', 'readings']) {
    await tab(name).click()
    const now = await boxes()
    tabs.forEach((one, index) => inPlace(now[index], at[index], `the ${one} tab after ${name}`))
  }
  // a reading's fold mark, folded and opened again and again, stays where it is
  const reading = form.readings.find(one => one.verdicts.length)!
  const mark = page.locator(`[data-part="page-form"] tbody[data-reading="${reading.key}"] [data-part="fold-reading"]`)
  const markAt = await mark.boundingBox()
  for (let time = 1; time <= 4; time++) {
    await mark.click()
    inPlace(await mark.boundingBox(), markAt, `the fold's mark after click ${time}`)
  }
  await page.screenshot({ path: `${SHOTS}/page_form_tabs.png` })
  // and the check sees a control that moves: the tab picked made wider, a moment
  await page.addStyleTag({ content: '[data-part="page-form"] [role="tab"][aria-selected="true"] { padding-right: 3rem !important; }' })
  await tab('lab').click()
  const moved = await boxes()
  expect(moved[2]!.x - at[2]!.x).toBeGreaterThan(1)
})

// 27.a (the operator): the way back from a recall stands at the start of the analysis's head line, before the words whose length
// varies, so it stays under the pointer from one recall to the next; and 26: while recalled, the Verdicts tab holds the recall's
// own verdicts, the tab framed as the analysis is, and the row shown is framed in whichever tab holds it
test('the way back from a recall stays under the pointer, recall after recall, and the row framed is the one shown (26, 27.a)', async ({ page, request }) => {
  const form = await formOf(request, FINANCE, 5)
  // every active way in (42.a): the judges' shows with findings, in Readings and in the Lab, and a reading's own where active
  // and its own, not its one judge's (23.a: that is the judge's recall, reached here through the judge's row)
  const other = form.readings.find(reading => !reading.shown && reading.recall && !reading.show_why_not && !reading.show_judge_recall)
  const held = (tab: 'readings' | 'lab') => form[tab].flatMap(reading => reading.verdicts
    .filter(verdict => verdict.recall && !verdict.show_why_not).map(verdict => ({ tab, key: reading.key, verdict })))
  const judgements = [...held('readings'), ...held('lab')]
  test.skip(judgements.length < 2, 'finance p. 5 holds no two judgements to recall today')
  await page.setViewportSize({ width: 1280, height: 900 })
  await page.goto(`/#/free/sources/${FINANCE}/page/5`)
  await settled(page)
  const back = page.locator('[data-part="analysis"] h2 [data-part="show-standing"]')
  // in the analysis's own coordinates: a recall link clicked above may scroll the window, and the form above is as tall as
  // its tab (the trials stand in the Lab since 37.a, so the recalls here cross tabs), which moves the whole analysis, not
  // the way back within its head line
  const placeOf = () => back.evaluate(element => {
    const box = element.getBoundingClientRect()
    const analysis = element.closest('[data-part="analysis"]')!.getBoundingClientRect()
    return { x: box.x - analysis.x, y: box.y - analysis.y, width: box.width, height: box.height }
  })
  const recalls: { recall: string, click: () => Promise<void> }[] = [
    ...judgements.map(({ tab, key, verdict }) => ({ recall: verdict.recall!, click: async () => {
      await page.locator(`[data-part="page-form"] [data-tab="${tab}"]`).click()
      // a reading other than the served one is folded until opened
      const mark = page.locator(`[data-part="page-form"] tbody[data-reading="${key}"] [data-part="fold-reading"]`)
      if (await mark.getAttribute('aria-expanded') === 'false') await mark.click()
      await page.locator(`[data-part="page-form"] tbody[data-reading="${key}"] tr.verdict-row:has(a.version:text-is("${verdict.version}"))`)
        .filter({ has: page.locator(`[data-part="recall"][href*="${verdict.recall!}"]`) })
        .locator('[data-part="recall"]').first().click()
    } })),
    ...(other ? [{ recall: other.recall!, click: async () => {
      await page.locator('[data-part="page-form"] [data-tab="readings"]').click()
      await page.locator(`[data-part="page-form"] tbody[data-reading="${other.key}"] [data-part="show-reading"]`).click()
    } }] : []),
  ]
  let at: Box | null = null
  const said = new Set<string>()
  for (const one of [...recalls, ...recalls]) {
    const api = await recallOf(request, FINANCE, 5, one.recall)
    await one.click()
    await expect.poll(() => decodeURIComponent(page.url())).toContain(`judgement=${one.recall}`)
    await settled(page)
    // measured once the recall's own words stand beside it, not while it loads
    await expect(page.locator('[data-part="analysis-recalled"]')).toHaveText(`recalled, not the standing view: ${api.said}`)
    said.add(api.said)
    const now = await placeOf()
    if (at) inPlace(now, at, `the way back after ${one.recall}`)
    else at = now
    // the row shown framed, dashed, and no other: in Readings, the row its show was clicked on
    const framed = page.locator('[data-part="page-form"] tr.recalled-source')
    await expect(framed).toHaveCount(1)
    await expect(framed.locator('[data-part="recalled-here"]')).toHaveCount(1)
    expect(await framed.evaluate(element => getComputedStyle(element).outlineStyle)).toBe('dashed')
    // the Verdicts tab: the recall's own verdicts, its caption and count the API's, the tab and its table framed; for a
    // trial none, the tab greyed in its place (38.a)
    const tab = page.locator('[data-part="page-form"] [data-tab="verdicts"]')
    if (api.verdicts.why_not) {
      await expect(tab).toHaveText('Verdicts –')
      await expect(tab).toBeDisabled()
      continue
    }
    await expect(tab).toHaveText(`Verdicts ${api.verdicts.count}`)
    await expect(tab).toHaveAttribute('data-overlay', 'yes')
    await tab.click()
    await expect(page.locator('[data-part="verdicts-said"]')).toContainText(api.verdicts.said)
    await expect(page.locator('tr[data-verdict-row]')).toHaveCount(api.verdicts.rows.length)
    expect(await page.locator('[data-part="verdicts-panel"]').evaluate(element => getComputedStyle(element).outlineStyle)).toBe('dashed')
    // a verdict row framed only where it is the judgement shown
    await expect(page.locator('tr[data-verdict-row].recalled-source')).toHaveCount(api.verdicts.rows.filter(row => row.recall === one.recall).length)
  }
  // the words beside it varied from recall to recall, so the way back held its place for a reason
  expect(said.size).toBeGreaterThan(1)
  await page.screenshot({ path: `${SHOTS}/page_recalled_verdicts.png` })
  // and the check sees a way back that moves: set after the words, a moment
  await page.addStyleTag({ content: '[data-part="analysis"] h2::after { display: none !important; } [data-part="show-standing"] { order: 3; }' })
  const places = []
  for (const one of recalls) {
    const api = await recallOf(request, FINANCE, 5, one.recall)
    await one.click()
    await expect(page.locator('[data-part="analysis-recalled"]')).toHaveText(`recalled, not the standing view: ${api.said}`)
    places.push((await placeOf()).x)
  }
  expect(Math.max(...places) - Math.min(...places)).toBeGreaterThan(1)
  // and a framed row gone, a moment: the check finds none
  await page.locator('[data-part="page-form"] tr.recalled-source').evaluate(element => element.classList.remove('recalled-source'))
  await expect(page.locator('[data-part="page-form"] tr.recalled-source')).toHaveCount(0)
})

// 30.a (the operator: "when people panic, F5 back to the normal state; it is only history after all"): a reload in the same tab
// returns the standing view, the recall gone from the address and every frame with it; the recall's link opened fresh in a new
// page still shows the recall it names, so it stays shareable. The way back is a real control: a button, its glyph, dashed
test('a reload after a recall returns the standing view, and the recall\'s link opened fresh still shows it (30.a)', async ({ page, context, request }) => {
  const form = await formOf(request, FINANCE, 5)
  const shown = form.readings.find(reading => reading.shown)!
  const judgement = shown.verdicts.find(verdict => verdict.recall && !verdict.show_why_not)!
  const recalled = async (on: Page) => ({
    address: new URL(on.url()).hash.includes('judgement='),
    overlay: await on.locator('[data-part="analysis"][data-overlay="yes"]').count(),
    back: await on.locator('[data-part="show-standing"]').count(),
    framed: await on.locator('[data-part="page-form"] tr.recalled-source').count(),
    tab: await on.locator('[data-part="page-form"] [data-tab="verdicts"][data-overlay="yes"]').count(),
  })
  const RECALLED = { address: true, overlay: 1, back: 1, framed: 1, tab: 1 }
  // where the image and the reading start below the analysis's own top: the way back in its head line must not push them
  const panesAt = () => page.locator('[data-part="analysis"]').evaluate(analysis =>
    Math.round(analysis.querySelector('.side-by-side')!.getBoundingClientRect().top - analysis.getBoundingClientRect().top))
  await page.goto(`/#/free/sources/${FINANCE}/page/5`)
  await settled(page)
  const standing = await panesAt()
  await page.locator(`[data-part="page-form"] tbody[data-reading="${shown.key}"] tr.verdict-row:has(a.version:text-is("${judgement.version}")) [data-part="recall"]`)
    .first().click()
  await expect.poll(() => decodeURIComponent(page.url())).toContain(`judgement=${judgement.recall}`)
  const back = page.locator('[data-part="show-standing"]')
  await expect(back).toBeVisible()
  // counted once the recall has come: its own words in the analysis's head (the way back stands from the address alone)
  const said = `recalled, not the standing view: ${(await recallOf(request, FINANCE, 5, judgement.recall!)).said}`
  await expect(page.locator('[data-part="analysis-recalled"]')).toHaveText(said)
  expect(await recalled(page)).toEqual(RECALLED)
  expect(Math.abs(await panesAt() - standing), 'the image and the reading moved when the way back came').toBeLessThanOrEqual(1)
  // the way back, found at a glance: a button with its glyph and the overlay's dashed border
  expect(await back.evaluate(element => [element.tagName, getComputedStyle(element).borderTopStyle])).toEqual(['BUTTON', 'dashed'])
  await expect(back.locator('svg')).toHaveCount(1)
  await expect(back).toHaveText('Show standing')
  const link = page.url()
  // F5: the standing view, the recall gone from the address, no frame anywhere
  await page.reload()
  await settled(page)
  await expect(page.locator('[data-part="analysis"]')).toBeVisible()
  expect(await recalled(page)).toEqual({ address: false, overlay: 0, back: 0, framed: 0, tab: 0 })
  await page.screenshot({ path: `${SHOTS}/page_reloaded_standing.png` })
  // the link opened fresh in a new page: the recall it names, framed as before
  const fresh = await context.newPage()
  await fresh.goto(link)
  await settled(fresh)
  await expect(fresh.locator('[data-part="analysis-recalled"]')).toHaveText(said)
  expect(await recalled(fresh)).toEqual(RECALLED)
  await fresh.close()
})

// The operator's 29.d, 31.a to 39.a on finance p. 5 (27 Nov, line 1's four points): the Verdicts tab holds 2 as shown; judge/1
// recalled shows the page as it was then, 1 verdict and no person's beneath b12, as no person had judged yet; judge/4, a
// prototype's trial, has none, the tab greyed in its place and the Lab open; and the tabs stay under the pointer, greyed or not.
// Each point beside its own failing case: the standing view holds the person's verdicts the recall must not, and an active tab
test('finance p. 5 as then: Verdicts 2, judge/1 recalled with 1 and no person beneath b12, judge/4 greyed in the Lab (29.d-39.a)', async ({ page, request }) => {
  const form = await formOf(request, FINANCE, 5)
  const served = form.readings.find(reading => reading.shown)!
  const counting = served.verdicts.find(verdict => verdict.kind === 'judge' && verdict.version === 'judge/1')!
  const trial = form.lab.find(reading => reading.shown)!.verdicts.find(verdict => verdict.version === 'judge/4')!
  await page.setViewportSize({ width: 1280, height: 900 })
  await page.goto(`/#/free/sources/${FINANCE}/page/5`)
  await settled(page)
  const tab = (name: string) => page.locator(`[data-part="page-form"] [data-tab="${name}"]`)
  const persons = page.locator('[data-part="analysis"] [data-block="b12"] [data-voice="person"]')
  await expect(tab('verdicts')).toHaveText('Verdicts 2')
  await expect(tab('lab')).toHaveText('Lab 4')
  // the standing view: the person's verdicts stand beneath b12, which the recall of judge/1 must not show
  await expect(persons).not.toHaveCount(0)
  await tab('verdicts').click()
  await expect(page.locator('tr[data-verdict-row]')).toHaveCount(2)
  // judge/1 recalled: as then, at its own moment
  await tab('readings').click()
  await page.locator(`[data-part="page-form"] tbody[data-reading="${served.key}"] tr.verdict-row [data-part="recall"][href*="${counting.recall!}"]`).click()
  await expect(page.locator('[data-part="analysis-recalled"]')).toContainText('judge/1 (counts) on reading 2, the served one')
  await expect(tab('verdicts')).toHaveText('Verdicts 1')
  await expect(persons).toHaveCount(0)
  await tab('verdicts').click()
  await expect(page.locator('[data-part="verdicts-said"]')).toContainText('as then: the verdicts on reading 2 on')
  await expect(page.locator('tr[data-verdict-row] .standing-mark')).toHaveText(['↺ recalled'])
  await page.screenshot({ path: `${SHOTS}/page_as_then.png` })
  // judge/4 recalled from the Lab: no verdict applies, the tab greyed and "–", its card saying why; the Lab stays open
  await tab('lab').click()
  const at = await Promise.all(['readings', 'lab', 'verdicts'].map(name => tab(name).boundingBox()))
  await page.locator(`[data-part="page-form"] tr.verdict-row [data-part="recall"][href*="${trial.recall!}"]`).click()
  await expect(page.locator('[data-part="analysis-recalled"]')).toContainText('judge/4 (prototype, never counts) on reading 2, the served one')
  await expect(tab('verdicts')).toHaveText('Verdicts –')
  await expect(tab('verdicts')).toBeDisabled()
  await expect(tab('lab')).toHaveAttribute('aria-selected', 'true')
  await expect(page.locator('[data-part="page-form"] [data-panel="lab"] tr.recalled-source')).toHaveCount(1)
  await tab('verdicts').locator('xpath=..').hover()
  await expect(page.locator('[data-part="hover-card"] [data-row="why not"]')).toContainText('a trial in the Lab: no verdict applies to it')
  await page.mouse.move(0, 0)
  // the tabs, greyed or not, stay under the pointer, clicked again and again
  for (const name of ['readings', 'lab', 'readings', 'lab']) {
    await tab(name).click()
    const now = await Promise.all(['readings', 'lab', 'verdicts'].map(one => tab(one).boundingBox()))
    now.forEach((box, index) => inPlace(box, at[index]!, `tab ${index} after ${name}`))
  }
  await page.screenshot({ path: `${SHOTS}/page_trial_recalled.png` })
  // and the check sees a greyed tab that moves: made wider, a moment
  await page.addStyleTag({ content: '[data-part="page-form"] [data-off="yes"] { padding-left: 3rem !important; }' })
  expect(Math.abs((await tab('verdicts').boundingBox())!.width - at[2]!.width)).toBeGreaterThan(1)
})

// 42.a, 23.a (the operator, 27 Nov and 6 Dec: "unfolding always costs one more action"): a reading has exactly one active way
// in. Where one judge beneath it, in the same tab, shows the same reading with its findings (a finding struck by code among
// them, 178.a), the reading's own show is that judge's, "show judge", its address the judge row's; where two or more do, its
// show is greyed, its card saying how many, and the person chooses in the opened row; where none does, the judges' shows are
// the greyed ones (decision 25). Finance p. 5: reading 1 takes its judge/1's show. A click on it opens the reading, frames the
// judge's row, says "on the page" in the reading's row, and moves no control: the tabs, the fold mark and the show's cell,
// measured in the page, as a show takes the window to the analysis (43.a), and the tabs clicked again and again while the
// judge is recalled. The served one says "served" (41.a). Ends on its two failing cases: a fold mark moved while the judge is
// recalled, and a reading's way in taken out
test('a reading has one active way in, its one judge\'s show as its own, and a click on it moves no control (42.a, 23.a)', async ({ page, request }) => {
  const form = await formOf(request, FINANCE, 5)
  const earlier = form.readings.find(reading => !reading.shown && reading.show_judge_recall)
  test.skip(!earlier, 'finance p. 5 holds no earlier reading with one judge showing it today')
  const recall = earlier!.show_judge_recall!
  await page.setViewportSize({ width: 1280, height: 900 })
  await page.goto(`/#/free/sources/${FINANCE}/page/5`)
  await settled(page)
  const tabs = ['readings', 'lab', 'verdicts']
  const tab = (name: string) => page.locator(`[data-part="page-form"] [data-tab="${name}"]`)
  // a box in the page's own coordinates: a show scrolls the window, which moves every box in it but no control on the page
  const inPage = (locator: Locator) => locator.evaluate(element => {
    const box = element.getBoundingClientRect()
    return { x: box.x + window.scrollX, y: box.y + window.scrollY, width: box.width, height: box.height }
  })
  // the readings in a tab with no active way in, its verdicts folded open: no active show of its own, no judge's as its own,
  // and no greyed one with two or more judges' shows beneath it to choose from
  const noWayIn = (keys: string[]) => page.locator('[data-part="page-form"] tbody[data-reading]').evaluateAll((bodies, wanted) => bodies
    .filter(body => wanted.includes(body.getAttribute('data-reading')!))
    .filter(body => !body.querySelector('.reading-row :is([data-part="show-reading"], [data-part="show-judge"], [data-part="recalled-here"])')
      && !(body.querySelector('[data-part="show-reading-off"]') && body.querySelectorAll('tr.verdict-row [data-part="recall"]').length > 1))
    .map(body => body.getAttribute('data-reading')), keys)
  const at = await Promise.all(tabs.map(name => tab(name).boundingBox()))
  for (const name of ['readings', 'lab'] as const) {
    await tab(name).click()
    for (const mark of await page.locator('[data-part="fold-reading"][aria-expanded="false"]:not([disabled])').all()) await mark.click()
    await expect(page.locator('[data-part="page-form"] [data-part="shown"]')).toHaveText(['● served'])
    const wanted = form[name].filter(one => !one.shown && one.recall).map(one => one.key)
    expect(await noWayIn(wanted), `a reading in ${name} with no active way in`).toEqual([])
    const now = await Promise.all(tabs.map(one => tab(one).boundingBox()))
    now.forEach((box, index) => inPlace(box, at[index]!, `the ${tabs[index]} tab after ${name}`))
  }
  // reading 1: its show is its judge's, the judge row's own address, and no greyed show beside it
  await tab('readings').click()
  const body = page.locator(`[data-part="page-form"] tbody[data-reading="${earlier!.key}"]`)
  const show = body.locator('.reading-row [data-part="show-judge"]')
  await expect(show).toHaveText(earlier!.show_judge_said!)
  await expect(body.locator('[data-part="show-reading-off"]')).toHaveCount(0)
  const judgeRow = body.locator(`tr.verdict-row:has([data-part="recall"][href*="${recall}"])`)
  await expect(judgeRow).toHaveCount(1)
  expect(await show.getAttribute('href')).toBe(await judgeRow.locator('[data-part="recall"]').getAttribute('href'))
  // folded, then shown by its judge
  const mark = body.locator('[data-part="fold-reading"]')
  if (await mark.getAttribute('aria-expanded') === 'true') await mark.click()
  await expect(mark).toHaveAttribute('aria-expanded', 'false')
  const controls = () => Promise.all([...tabs.map(name => inPage(tab(name))), inPage(mark), inPage(body.locator('.reading-row > td:last-child'))])
  const before = await controls()
  await show.click()
  await expect.poll(() => decodeURIComponent(page.url())).toContain(`judgement=${recall}`)
  await settled(page)
  await expect(page.locator('[data-part="analysis-recalled"]')).toBeVisible()
  await expect(mark).toHaveAttribute('aria-expanded', 'true')
  // the judge's row framed, the one framed on the page, its own show now "on the page" as the reading's is
  await expect(page.locator('[data-part="page-form"] tr.recalled-source')).toHaveCount(1)
  await expect(body.locator('tr.verdict-row.recalled-source [data-part="recalled-here"]')).toHaveCount(1)
  await expect(body.locator('.reading-row [data-part="recalled-here"]')).toContainText('on the page')
  const after = await controls()
  after.forEach((box, index) => inPlace(box, before[index]!, `control ${index} after show judge`))
  // the tabs clicked again and again while the judge is recalled stay under the pointer
  for (const name of ['lab', 'verdicts', 'readings', 'lab', 'readings']) {
    await tab(name).click()
    const now = await Promise.all(tabs.map(one => inPage(tab(one))))
    now.forEach((box, index) => inPlace(box, before[index]!, `the ${tabs[index]} tab after ${name}, recalled`))
  }
  await page.screenshot({ path: `${SHOTS}/page_show_judge.png` })
  // and the check sees a control that moves: the fold mark of the reading on the page pushed aside, a moment
  await page.addStyleTag({ content: '[data-part="page-form"] .reading-row:has([data-part="recalled-here"]) .fold-mark { margin-left: 3rem !important; }' })
  expect((await inPage(mark)).x - before[3]!.x).toBeGreaterThan(1)
  // and a reading left with no way in: back on the standing view, its judge's show taken out, a moment
  await page.locator('[data-part="analysis"] h2 [data-part="show-standing"]').click()
  await expect(show).toHaveCount(1)
  await show.evaluate(element => element.remove())
  expect(await noWayIn([earlier!.key])).toEqual([earlier!.key])
})

// 24.a (the operator, 6 Dec: a page opened on "Readings 0", and its "Lab 1" went unseen): a tab with nothing in it keeps its
// place, greyed, its card saying why; a page opens on Readings where it holds rows; a tab the person picked stays open from
// page to page while it holds rows, and is let go on a page where it holds none, the view choosing again from there. Kelly
// pp. 4 to 8 hold Lab readings, more, more, none, some. On a page with the Lab greyed, the tabs stay under the pointer, clicked
// again and again. Ends on its failing case: the greyed tab made wider
test('a tab picked stays open from page to page while it holds rows, an empty one greyed in its place with its card (24.a)', async ({ page, request }) => {
  const forms = await Promise.all([4, 5, 6, 7, 8].map(at => formOf(request, KELLY, at)))
  test.skip(forms.some(form => !form.readings_count) || forms.map(form => form.lab_count > 0).join() !== 'true,true,true,false,true',
    'Kelly pp. 4 to 8 no longer hold Lab readings, then none, then some')
  await page.setViewportSize({ width: 1280, height: 900 })
  await page.goto(`/#/free/sources/${KELLY}/page/4`)
  await settled(page)
  const tabs = ['readings', 'lab', 'verdicts']
  const tab = (name: string) => page.locator(`[data-part="page-form"] [data-tab="${name}"]`)
  const open = page.locator('[data-part="page-form"] [role="tab"][aria-selected="true"]')
  const turn = async (side: 'next' | 'previous', to: number) => {
    await page.locator(`[data-part="${side}"]`).click()
    await expect.poll(() => page.url()).toContain(`/page/${to}`)
    await settled(page)
  }
  // p. 4: the view's own choice, Readings, as it holds rows
  await expect(open).toHaveAttribute('data-tab', 'readings')
  // the person picks the Lab: it stays open on pp. 5 and 6, which hold Lab readings too
  await tab('lab').click()
  for (const to of [5, 6]) {
    await turn('next', to)
    await expect(open).toHaveAttribute('data-tab', 'lab')
  }
  // p. 7 holds none: the Lab greyed in its place, its card saying why, and Readings open
  await turn('next', 7)
  await expect(open).toHaveAttribute('data-tab', 'readings')
  await expect(tab('lab')).toHaveText('Lab 0')
  await expect(tab('lab')).toBeDisabled()
  await tab('lab').locator('xpath=..').hover()
  await expect(page.locator('[data-part="hover-card"] [data-row="why not"]')).toContainText('no Lab reading of this page')
  await page.mouse.move(0, 0)
  // p. 8 holds Lab readings again, but the pick was let go on p. 7: the view chooses, Readings
  await turn('next', 8)
  await expect(open).toHaveAttribute('data-tab', 'readings')
  // back on p. 7: the tabs, greyed or not, stay under the pointer, clicked again and again
  await turn('previous', 7)
  const at = await Promise.all(tabs.map(name => tab(name).boundingBox()))
  for (const name of ['verdicts', 'readings', 'verdicts', 'readings']) {
    await tab(name).click()
    const now = await Promise.all(tabs.map(one => tab(one).boundingBox()))
    now.forEach((box, index) => inPlace(box, at[index]!, `the ${tabs[index]} tab after ${name}`))
  }
  await page.screenshot({ path: `${SHOTS}/page_tab_greyed.png` })
  // and the check sees a greyed tab that moves: made wider, a moment
  await page.addStyleTag({ content: '[data-part="page-form"] [data-off="yes"] { padding-left: 3rem !important; }' })
  expect(Math.abs((await tab('lab').boundingBox())!.width - at[1]!.width)).toBeGreaterThan(1)
})

// 29.a (the operator, 6 Dec: a person should see why a Lab reading the judge passed is not served): a local reading says the
// glyph witness's word beside the judge's, its glyph and words, the warning role where it marked blocks, each block a link
// that recalls the reading and shows the block; quiet where clean. The free mirror holds no witness yet and licensed pages
// stay out of the checks, so Kelly p. 5's own form is served with invented words on three of its Lab readings, and the block
// link recalls a real free reading. The link and the tabs stay under the pointer. Ends on its failing case: the word made
// wider while its reading is recalled
test('a local reading says the glyph witness\'s word, and a block it marked recalls the reading and shows the block (29.a)', async ({ page, request }) => {
  const form = await formOf(request, KELLY, 5)
  const lab = form.lab.filter(one => one.recall && !one.shown).slice(0, 3)
  test.skip(lab.length < 3, 'Kelly p. 5 holds fewer than three Lab readings today')
  const [marked, clean, unseen] = lab as [FormReadingJson, FormReadingJson, FormReadingJson]
  const recalled = await recallOf(request, KELLY, 5, marked.recall!) as unknown as { reading: { blocks: { id: string }[] } | null }
  const block = recalled.reading?.blocks[Math.floor(recalled.reading.blocks.length / 2)]?.id
  test.skip(!block, 'the Lab reading on Kelly p. 5 holds no block today')
  const words: Record<string, object> = {
    [marked.key]: { state: 'marked', said: 'not served: witness marked', blocks: [block], not_served: true,
      hover: [{ label: 'state', value: 'marked' }, { label: 'marked', value: block }] },
    [clean.key]: { state: 'clean', said: 'witness clean', blocks: [], not_served: false, hover: [{ label: 'state', value: 'clean' }] },
    [unseen.key]: { state: 'unseen', said: 'not witnessed', blocks: [], not_served: false, hover: [{ label: 'state', value: 'not witnessed' }] },
  }
  await page.route(new RegExp(`/api/free/works/${KELLY}/pages/5(\\?.*)?$`), async route => {
    const response = await route.fetch()
    const body = await response.json() as { form: { lab: { key: string }[] } }
    body.form.lab = body.form.lab.map(one => ({ ...one, witness: words[one.key] ?? null }))
    await route.fulfill({ response, json: body })
  })
  await page.setViewportSize({ width: 1280, height: 900 })
  await page.goto(`/#/free/sources/${KELLY}/page/5`)
  await settled(page)
  const tabs = ['readings', 'lab', 'verdicts']
  const tab = (name: string) => page.locator(`[data-part="page-form"] [data-tab="${name}"]`)
  await tab('lab').click()
  const witness = (key: string) => page.locator(`[data-part="page-form"] tbody[data-reading="${key}"] [data-part="witness"]`)
  // each its glyph first and its words; the blocks it marked after them, each a link
  await expect(witness(marked.key)).toHaveText(`not served: witness marked ${block}`)
  await expect(witness(clean.key)).toHaveText('witness clean')
  await expect(witness(unseen.key)).toHaveText('not witnessed')
  for (const key of [marked.key, clean.key, unseen.key]) {
    expect(await witness(key).evaluate(element => element.firstElementChild?.tagName.toLowerCase())).toBe('svg')
  }
  // the warning's role on the word that marked, the secondary ink on the clean one, measured against the tokens
  const ink = (key: string, token: string) => witness(key).evaluate((element, role) => {
    const probe = document.createElement('span')
    probe.style.color = `var(${role})`
    element.parentElement!.appendChild(probe)
    const wanted = getComputedStyle(probe).color
    probe.remove()
    return getComputedStyle(element).color === wanted
  }, token)
  expect([await ink(marked.key, '--color-warning'), await ink(clean.key, '--color-text-secondary'), await ink(clean.key, '--color-warning')])
    .toEqual([true, true, false])
  // the block link: the reading recalled, the block shown on it, the Lab still open; nothing moved, in the page's coordinates
  const inPage = (locator: Locator) => locator.evaluate(element => {
    const box = element.getBoundingClientRect()
    return { x: box.x + window.scrollX, y: box.y + window.scrollY, width: box.width, height: box.height }
  })
  const link = witness(marked.key).locator(`[data-witness-block="${block}"]`)
  const controls = () => Promise.all([...tabs.map(name => inPage(tab(name))), inPage(link)])
  const before = await controls()
  for (let time = 1; time <= 2; time++) {
    await link.click()
    await expect.poll(() => decodeURIComponent(page.url())).toContain(`judgement=${marked.recall}`)
    await settled(page)
    await expect(page.locator('[data-part="analysis-recalled"]')).toBeVisible()
    await expect(page.locator(`[data-part="analysis"] [data-block="${block}"]`).first()).toHaveClass(/highlighted/)
    await expect(tab('lab')).toHaveAttribute('aria-selected', 'true')
    const after = await controls()
    after.forEach((box, index) => inPlace(box, before[index]!, `control ${index} after click ${time}`))
  }
  await page.screenshot({ path: `${SHOTS}/page_glyph_witness.png` })
  // and the check sees a word that moves: made wider while its reading is recalled, a moment
  await page.addStyleTag({ content: '[data-part="page-form"] tr.recalled-source .witness { padding-left: 3rem !important; }' })
  expect((await inPage(link)).x - before[3]!.x).toBeGreaterThan(1)
})

// 43.a (the operator on finance p. 5: b12 clicked "did nothing": it was framed and at the reading's top already, and the window
// stood still): a click on a block link always answers where it is seen. The window goes to the analysis, as show does; the
// block stands in view in the reading and in the image; and its frame flashes once, in the accent, again on a second click,
// moving nothing. The link stays where it is in the page. Shown failing first on the build before: the window stood still
test('a click on a block link brings the analysis, the block in both panes, and a flash of its frame, every time (43.a)', async ({ page, request }) => {
  const form = await formOf(request, FINANCE, 5)
  const served = form.readings.find(reading => reading.shown)!
  const person = served.verdicts.find(verdict => verdict.kind === 'person' && verdict.block === 'b12')
  test.skip(!person, 'finance p. 5 holds no person\'s verdict on b12 today')
  await page.setViewportSize({ width: 1280, height: 900 })
  await page.goto(`/#/free/sources/${FINANCE}/page/5`)
  await settled(page)
  const link = page.locator(`[data-part="page-form"] tbody[data-reading="${served.key}"] tr.verdict-row [data-jump="b12"]`).first()
  const inPage = () => link.evaluate(element => {
    const box = element.getBoundingClientRect()
    return { x: box.x + window.scrollX, y: box.y + window.scrollY, width: box.width, height: box.height }
  })
  const before = await inPage()
  const box = page.locator('[data-part="analysis"] .block-box[data-box="b12"]')
  const block = page.locator('[data-part="analysis"] .reading [data-block="b12"]')
  for (const time of [1, 2]) {
    await link.scrollIntoViewIfNeeded()
    await link.click()
    // the window at the analysis, as show brings it: its top at the window's top, or the window as far down as the page goes
    // (on finance p. 5 the page ends 91 px short of that, for show as for this), and b12 in both panes
    const atAnalysis = () => page.locator('[data-part="analysis"]').evaluate(element => {
      const top = element.getBoundingClientRect().top
      const end = document.documentElement.scrollHeight - window.innerHeight
      return top >= -2 && (top <= 2 || window.scrollY >= end - 1)
    })
    await expect.poll(atAnalysis, { message: `the window stood still on click ${time}` }).toBe(true)
    await expect(box).toBeInViewport()
    await expect(block).toBeInViewport()
    // the frame flashes, and goes quiet again
    await expect(box).toHaveAttribute('data-flash', 'yes')
    await expect(block).toHaveAttribute('data-flash', 'yes')
    await expect(box).not.toHaveAttribute('data-flash', 'yes', { timeout: 3000 })
    inPlace(await inPage(), before, `the block link after click ${time}`)
  }
  // in the accent's role, never the overlay's pink, by a shadow that moves nothing
  await link.scrollIntoViewIfNeeded()
  await link.click()
  // the flash's own animation (its name scoped by the build), on a frame that is not the overlay's
  expect(await box.evaluate(element => getComputedStyle(element).animationName)).toMatch(/^block-flash/)
  await expect(box).not.toHaveClass(/recalled/)
  await page.screenshot({ path: `${SHOTS}/page_block_flash.png` })
  // with reduced motion: the same answer without movement, a thicker frame for a moment
  await page.emulateMedia({ reducedMotion: 'reduce' })
  await expect(box).not.toHaveAttribute('data-flash', 'yes', { timeout: 3000 })
  await link.scrollIntoViewIfNeeded()
  await link.click()
  await expect(box).toHaveAttribute('data-flash', 'yes')
  expect(await box.evaluate(element => [getComputedStyle(element).animationName, getComputedStyle(element).outlineWidth])).toEqual(['none', '4px'])
})

// 45.a (the operator on finance p. 5, b12): a block's verdicts by people are told apart: each says its moment first, the
// newest on top, its assessment of the judge indented beneath it, and one a later verdict replaced says "replaced" and recedes,
// never hidden. 46.a: the standing judgement's show on the served reading is greyed where its moment is the page now, active
// where people judged after it (judge/1 on finance p. 5); a free page of the first kind is found at run time
test('a block\'s verdicts by people say their moment, newest first, a replaced one receding; a judge whose then is now is greyed (45.a, 46.a)', async ({ page, request }) => {
  type Person = { given_at: string, replaced_said?: string | null, applies: boolean }
  const detail = await (await request.get(`/api/free/works/${FINANCE}/pages/5`)).json() as {
    reading: { blocks: { id: string, people: Person[] }[] }, form: FormJson
  }
  const people = detail.reading.blocks.find(block => block.id === 'b12')!.people.filter(person => person.applies)
  test.skip(people.length < 2, 'finance p. 5 holds fewer than two verdicts on b12 today')
  await page.setViewportSize({ width: 1280, height: 900 })
  await page.goto(`/#/free/sources/${FINANCE}/page/5`)
  await settled(page)
  const voices = page.locator('[data-part="analysis"] .reading [data-block="b12"] li.person')
  await expect(voices).toHaveCount(people.length)
  // each says its moment first, the API's, newest on top, a person's time in words
  expect(await voices.locator('[data-part="person-head"] time').evaluateAll(times => times.map(one => one.getAttribute('datetime'))))
    .toEqual(people.map(person => person.given_at))
  await expect(voices.first().locator('[data-part="person-head"]')).toContainText(/^A person's verdict, \d{1,2} Nov, \d{2}:\d{2}:$/)
  // the replaced one says so, the API's word, and recedes; the one that stands does not
  expect(await voices.evaluateAll(items => items.map(item => item.querySelector('[data-part="replaced"]')?.textContent ?? null)))
    .toEqual(people.map(person => person.replaced_said ?? null))
  const ink = (at: number) => voices.nth(at).locator('[data-voice="person"]').evaluate(element => getComputedStyle(element).color)
  expect(await ink(1)).not.toBe(await ink(0))
  // the assessment of the judge beneath its own verdict, a step further in
  const head = (await voices.first().locator('[data-voice="person"]').boundingBox())!
  const assessment = voices.first().locator('[data-voice="assessment"]')
  if (await assessment.count()) {
    const below = (await assessment.boundingBox())!
    expect(below.y).toBeGreaterThan(head.y)
    expect(below.x).toBeGreaterThan(head.x + 4)
  }
  await voices.first().scrollIntoViewIfNeeded()
  await page.screenshot({ path: `${SHOTS}/page_b12_verdicts.png` })
  // judge/1 on the served reading: people judged after it, so its moment is not now and its show is active
  const served = detail.form.readings.find(reading => reading.shown)!
  const judge = served.verdicts.find(verdict => verdict.kind === 'judge')!
  expect(judge.show_why_not ?? null).toBeNull()
  await expect(page.locator(`[data-part="page-form"] tbody[data-reading="${served.key}"] tr.verdict-row [data-part="recall"]`)).toHaveCount(1)
  // and the check sees a replaced verdict left unsaid: its word taken out, a moment
  await voices.nth(1).locator('[data-part="replaced"]').evaluate(element => element.remove())
  expect(await voices.evaluateAll(items => items.map(item => item.querySelector('[data-part="replaced"]')?.textContent ?? null)))
    .not.toEqual(people.map(person => person.replaced_said ?? null))

  // a free page whose standing judgement's moment is the page now: its show greyed, its card saying so, the tabs in place
  const SAME = 'no difference: this is what the page shows now'
  const { classes } = await (await request.get('/api/error-classes')).json() as { classes: { stage: string, source_id: string, pages: number[] }[] }
  let now: { work: string, page: number, key: string } | null = null
  for (const [work, pdfPage] of classes.filter(one => one.stage === 'judge').flatMap(one => one.pages.map(at => [one.source_id, at] as const))) {
    const form = await formOf(request, work, pdfPage)
    const reading = form?.readings.find(one => one.shown && one.verdicts.some(verdict => verdict.show_why_not === SAME))
    if (reading) {
      now = { work, page: pdfPage, key: reading.key }
      break
    }
  }
  test.skip(!now, 'no free page holds a standing judgement whose moment is the page now today')
  await page.goto(`/#/free/sources/${now!.work}/page/${now!.page}`)
  await settled(page)
  const tab = (name: string) => page.locator(`[data-part="page-form"] [data-tab="${name}"]`)
  const at = await Promise.all(['readings', 'lab', 'verdicts'].map(name => tab(name).boundingBox()))
  const off = page.locator(`[data-part="page-form"] tbody[data-reading="${now!.key}"] tr.verdict-row [data-part="show-off"]`).first()
  await expect(off.locator('button')).toBeDisabled()
  await off.hover()
  await expect(page.locator('[data-part="hover-card"] [data-row="why not"] .card-value')).toHaveText(SAME)
  await page.mouse.move(0, 0)
  // a tab with nothing in it is greyed and cannot be clicked (24.a): the ones with rows are clicked, every one held in place
  for (const name of ['lab', 'verdicts', 'readings', 'lab', 'readings']) {
    if (await tab(name).isEnabled()) await tab(name).click()
    const boxes = await Promise.all(['readings', 'lab', 'verdicts'].map(one => tab(one).boundingBox()))
    boxes.forEach((box, index) => inPlace(box, at[index]!, `tab ${index} after ${name}`))
  }
  await page.screenshot({ path: `${SHOTS}/page_judge_as_now.png` })
})

// 47.a (the operator): in Readings and Lab the result is one word, a judge's own struck right behind it, and its reason a
// column of its own, as the Verdicts tab parts them; the table no wider, nothing wrapping, the tabs in place. Finance p. 5:
// judge/1 "ok bad" and "wrong word, struck by code", the persons "accept" and "name misread", judge/4 "ok" and "invented, minor"
test('Readings and Lab part a result from its reason, the struck word right behind it, nothing wrapping (47.a)', async ({ page, request }) => {
  const form = await formOf(request, FINANCE, 5)
  const verdicts = await (await request.get(`/api/free/works/${FINANCE}/pages/5`)).json() as { form: FormJson }
  for (const width of [1280, 1400]) {
    await page.setViewportSize({ width, height: 900 })
    await page.goto(`/#/free/sources/${FINANCE}/page/5`)
    await settled(page)
    const tab = (name: string) => page.locator(`[data-part="page-form"] [data-tab="${name}"]`)
    const at = await Promise.all(['readings', 'lab', 'verdicts'].map(name => tab(name).boundingBox()))
    for (const name of ['readings', 'lab'] as const) {
      await tab(name).click()
      for (const mark of await page.locator('[data-part="fold-reading"][aria-expanded="false"]:not([disabled])').all()) await mark.click()
      const panel = page.locator(`[data-part="page-form"] [data-panel="${name}"]`)
      await expect(panel.locator('thead th')).toHaveText(['Kind', 'Time', 'Model', 'Cost', 'Version', 'Result', 'Reason', 'Show'])
      const held = form[name].flatMap(reading => reading.verdicts)
      // the struck word right behind the result, in its own cell: the gap from the word's end to the struck word's start
      for (const row of await panel.locator('tr.verdict-row:has(s[data-part="overruled"])').all()) {
        await expect(row.locator('.result s[data-part="overruled"]')).toHaveCount(1)
        const gap = await row.locator('.result').evaluate(cell => {
          const text = [...cell.childNodes].find(node => node.nodeType === Node.TEXT_NODE && node.textContent!.trim())!
          const range = document.createRange()
          range.selectNodeContents(text)
          return cell.querySelector('s')!.getBoundingClientRect().left - range.getBoundingClientRect().right
        })
        expect(gap, 'the struck word stands right behind the result').toBeGreaterThanOrEqual(0)
        expect(gap, 'the struck word stands right behind the result').toBeLessThanOrEqual(12)
      }
      await expect(panel.locator('tr.verdict-row [data-part="reason"]')).toHaveText(held.map(one => one.reason_said ?? ''))
      // nothing wraps: every row of a reading and its verdicts one line, the table no wider than its box
      const heights = await panel.locator('tr.reading-row, tr.verdict-row').evaluateAll(rows => rows.map(row => Math.round(row.getBoundingClientRect().height)))
      expect(Math.max(...heights) - Math.min(...heights), `a row wraps at ${width} px in ${name}`).toBeLessThanOrEqual(2)
      expect(await panel.evaluate(element => {
        const scroller = element.closest('.data-scroll') ?? element.querySelector('.data-scroll') ?? element
        return scroller.scrollWidth - scroller.clientWidth
      })).toBeLessThanOrEqual(0)
      const now = await Promise.all(['readings', 'lab', 'verdicts'].map(one => tab(one).boundingBox()))
      now.forEach((box, index) => inPlace(box, at[index]!, `tab ${index} after ${name} at ${width} px`))
    }
  }
  // the reason is the Verdicts tab's own: judge/1's in both places
  const judge = form.readings.find(reading => reading.shown)!.verdicts.find(one => one.kind === 'judge')!
  expect(verdicts.form.verdicts.rows.find(row => row.recall === judge.recall)!.reason ?? null).toBe(judge.reason_said ?? null)
  await page.screenshot({ path: `${SHOTS}/page_result_reason.png` })
  // and the check sees a row that wraps: the reason held to a narrow box, a moment
  await page.addStyleTag({ content: '[data-part="page-form"] [data-part="reason"] { display: block; max-width: 3rem; }' })
  const narrow = await page.locator('[data-part="page-form"] [data-panel] tr.verdict-row').evaluateAll(rows => rows.map(row => Math.round(row.getBoundingClientRect().height)))
  expect(Math.max(...narrow) - Math.min(...narrow)).toBeGreaterThan(2)
})

// 52.a, 53.a (the operator on finance p. 446: every PaddleOCR row read "paddleocr-vl-1.6 · paddleocr-vl/pipeline", V9 and V13 not
// told apart): a Lab reading names its parameter set as its version, on one line, the set's runtime, stages and limits in its
// card, and its cells and groups on a line beneath, V9 found though its reading is stored under V8's label (F1). A group link
// opens the group's page, its document and its readings by cell; a version opens its set in the Models view. The API's words
test('a Lab reading names its parameter set, its cells and its groups, each a way to the set and the group (52.a, 53.a)', async ({ page, request }) => {
  const form = await formOf(request, FINANCE, 446)
  const lab = form.lab.filter(reading => reading.parameter_set)
  test.skip(lab.length < 2, 'finance p. 446 holds fewer than two Lab readings with a parameter set today')
  await page.setViewportSize({ width: 1400, height: 900 })
  await page.goto(`/#/free/sources/${FINANCE}/page/446`)
  await settled(page)
  await page.locator('[data-part="page-form"] [data-tab="lab"]').click()
  const panel = page.locator('[data-part="page-form"] [data-panel="lab"]')
  const sets = panel.locator('[data-part="parameter-set"]')
  // every Lab reading by its own set, the API's, each once: two of one model and one cell told apart
  await expect(sets).toHaveText(lab.map(reading => reading.parameter_set!))
  expect(new Set(lab.map(reading => reading.parameter_set)).size).toBe(lab.length)
  // each on one line
  expect(await sets.evaluateAll(links => links.filter(link => link.getClientRects().length > 1).map(link => link.textContent))).toEqual([])
  // its card: the API's rows, label for label
  await sets.first().hover()
  await expect(page.locator('[data-part="hover-card"] .card-label')).toHaveText(lab[0]!.parameter_set_hover!.map(row => row.label))
  await page.mouse.move(0, 0)
  // its cells beneath, all of them where several cells produced it alike: V9's reading stored under V8's label is found
  const origins = panel.locator('[data-part="reading-origin"] [data-part="cell"]')
  await expect(origins).toHaveText(form.lab.filter(reading => reading.groups?.length).map(reading => (reading.cells ?? [reading.cell!]).join(', ')))
  const v9 = form.lab.find(reading => (reading.cells ?? []).includes('LAB-PADDLE-V9-MP'))
  if (v9) await expect(panel.locator(`tbody[data-reading="${v9.key}"] [data-part="cell"]`)).toContainText('LAB-PADDLE-V9-MP')
  await page.screenshot({ path: `${SHOTS}/page_lab_sets.png` })
  // and the check sees a set that is not the API's: one version's text changed, a moment
  await sets.first().evaluate(link => { link.textContent = 'an invented set' })
  expect(await sets.allTextContents()).not.toEqual(lab.map(reading => reading.parameter_set))
  await page.reload()
  await settled(page)
  await page.locator('[data-part="page-form"] [data-tab="lab"]').click()

  // a group link opens the group's page: the export's words, its document, its readings by cell, each a way onto its page
  const grouped = form.lab.find(reading => reading.groups?.length)!
  const group = grouped.groups![0]!
  await panel.locator(`tbody[data-reading="${grouped.key}"] [data-part="group-link"]`).first().click()
  await expect(page).toHaveURL(new RegExp(`#/free/groups/${group.group_id}$`))
  const api = await (await request.get(`/api/free/groups/${group.group_id}`)).json() as { name: string, cells: { cell: string, count: number }[] }
  await expect(page.locator('[data-part="group-name"]')).toContainText(api.name)
  await expect(page.locator('[data-part="group-document"] h1')).toBeVisible()
  expect(await page.locator('tbody[data-cell]').evaluateAll(bodies => bodies.map(body => body.getAttribute('data-cell'))))
    .toEqual(api.cells.map(cell => cell.cell))
  await expect(page.locator('[data-part="member-show"]')).toHaveCount(api.cells.reduce((sum, cell) => sum + cell.count, 0))
  await expect(page.locator('[data-part="member-show"]').first()).toHaveAttribute('href', /\?judgement=[0-9a-f]+$/)
  await page.screenshot({ path: `${SHOTS}/group_page.png` })

  // a version opens its set in the Models view, marked and open, its groups links again
  await page.goto(`/#/free/sources/${FINANCE}/page/446`)
  await settled(page)
  await page.locator('[data-part="page-form"] [data-tab="lab"]').click()
  await sets.first().click()
  await expect(page).toHaveURL(/#\/models\?set=/)
  const chosen = page.locator(`tbody.chosen[data-set="${lab[0]!.parameter_set}"]`)
  await expect(chosen.locator('[data-part="set-details"]')).toBeVisible()
  await page.screenshot({ path: `${SHOTS}/models.png` })
})

// decision 25 (the operator: "no difference: this judgement found nothing; use show on its reading"): a show that would change
// nothing keeps its place and its box in the column, greyed and disabled, and the card under the pointer says why in the API's words
test('a show that would change nothing keeps its box, greyed, its card saying why (decision 25)', async ({ page, request }) => {
  const form = await formOf(request, FINANCE, 5)
  const holds = (one: FormReadingJson) => one.verdicts.some(verdict => verdict.show_why_not) && one.verdicts.some(verdict => verdict.recall && !verdict.show_why_not)
  const tab = form.readings.some(holds) ? 'readings' : 'lab'
  const reading = form[tab].find(holds)
  test.skip(!reading, 'no reading on the page holds a judgement that found nothing beside one that found something')
  const why = reading!.verdicts.find(verdict => verdict.show_why_not)!.show_why_not!
  await page.setViewportSize({ width: 1280, height: 900 })
  await page.goto(`/#/free/sources/${FINANCE}/page/5`)
  await settled(page)
  await page.locator(`[data-part="page-form"] [data-tab="${tab}"]`).click()
  const body = page.locator(`[data-part="page-form"] tbody[data-reading="${reading!.key}"]`)
  const mark = body.locator('[data-part="fold-reading"]')
  if (await mark.getAttribute('aria-expanded') === 'false') await mark.click()
  const off = body.locator('[data-part="show-off"]').first()
  const button = off.locator('button')
  const active = body.locator('[data-part="recall"]').first()
  await expect(button).toBeDisabled()
  await expect(button).toHaveText('show')
  expect(await button.getAttribute('title')).toBeNull()
  // its box where an active show stands, in the same column, as wide as its word
  const box = (await button.boundingBox())!
  const beside = (await active.boundingBox())!
  expect(Math.abs(box.x - beside.x), 'the greyed show starts where an active one does').toBeLessThanOrEqual(1)
  expect(Math.abs(box.width - beside.width), 'the greyed show is as wide as an active one').toBeLessThanOrEqual(2)
  // greyed: another ink than an active show's
  const ink = (element: Element) => getComputedStyle(element).color
  expect(await button.evaluate(ink)).not.toBe(await active.evaluate(ink))
  // the card waits for the pointer resting on it, then says why
  await off.hover()
  await expect(page.locator('[data-part="hover-card"] [data-row="why not"] .card-value')).toHaveText(why)
  await page.screenshot({ path: `${SHOTS}/page_show_off.png` })
  // and the check sees a show taken out of its place: hidden, a moment
  await page.mouse.move(0, 0)
  await page.addStyleTag({ content: '[data-part="show-off"] { display: none !important; }' })
  expect(await button.boundingBox()).toBeNull()
})

// 184 (the operator on finance p. 5: "I would rather have this line with labels"): the page's record as labelled lines, each block of
// its findings a jump. And each thing said once, the labels and values in two columns (the operator, 11 Nov: "best overview"):
// a person's accept before the state, which recedes; no "Why:" and no outcome where the person's line and the note beneath
// the block say it; the values in one place from page to page
test('a page says its record in the rows every page has, each thing once, a person\'s accept first in its Check line', async ({ page }) => {
  await page.goto(`/#/free/sources/${FINANCE}/page/5`)
  await settled(page)
  const facts = page.locator('[data-part="page-facts"]')
  // always the same rows in one order (H1.a); the page's own ladder among them (V2.a)
  await expect(facts.locator('.fold.labelled > .fold-row > .fold-label')).toHaveText(RECORD_ROWS)
  expect(await facts.locator('.fold-label').first().evaluate(element => Number(getComputedStyle(element).fontWeight))).toBeGreaterThanOrEqual(700)
  await expect(facts.locator('[data-label="Check"] .state-mark')).toHaveClass(/quiet/)
  await expect(facts.locator('[data-part="check-line"] > *').first()).toHaveAttribute('data-part', 'person-verdict')
  const findings = facts.locator('[data-label="Findings"]')
  await expect(findings.locator('[data-jump="b12"]')).toBeVisible()
  await expect(findings.locator('[data-said]')).toHaveText('struck by code')
  // a block whose findings code voided keeps the flag, receding with the ruling (the operator, 12 Nov)
  await expect(findings.locator('[data-finding-at="b12"]')).toHaveClass(/void/)
  await expect(findings.locator('[data-part="findings-outcome"]')).toHaveCount(0)
  // every line starts where the others do, and where a page with other words in its rows has its own
  const starts = () => facts.locator('.fold.labelled > .fold-row > .fold-title')
    .evaluateAll(values => values.map(value => Math.round(value.getBoundingClientRect().left)))
  const here = await starts()
  expect(new Set(here).size).toBe(1)
  await page.screenshot({ path: `${SHOTS}/page_facts.png` })
  await page.goto(`/#/free/sources/${KELLY}/page/7`)
  await settled(page)
  await expect(facts.locator('[data-part="person-verdict"]')).toHaveCount(0)
  expect(new Set([...here, ...(await starts())]).size).toBe(1)
})

// The operator, 12 Nov, on accounting p. 524: "Findings in the header should get the red flag or red text ... so that they catch the eye at once by their colour". A block in the head wears the look its finding wears beneath it: the same flag in the
// same colour, the severity's word too. The page is found at run time among those listed, one with a standing major finding
test('the head names a block\'s findings in the look they have beneath the block', async ({ page, request }) => {
  type Detail = { findings_at: { block: string, severity: string | null }[] | null }
  const issues = (await (await request.get('/api/issues')).json() as { rows: { source_id: string, pdf_page: number }[] }).rows
  let found: { work: string, page: number, block: string } | null = null
  for (const row of issues) {
    const detail = await (await request.get(`/api/free/works/${row.source_id}/pages/${row.pdf_page}`)).json() as Detail
    const major = detail.findings_at?.find(one => one.severity === 'major')
    if (major) {
      found = { work: row.source_id, page: row.pdf_page, block: major.block }
      break
    }
  }
  test.skip(!found, 'no listed page holds a standing major finding today')
  await page.goto(`/#/free/sources/${found!.work}/page/${found!.page}`)
  await settled(page)
  await page.locator('.mode button', { hasText: 'readable' }).click()
  const colourOf = (selector: string) => page.locator(selector).first().evaluate(element => getComputedStyle(element).color)
  const head = `[data-label="Findings"] [data-finding-at="${found!.block}"]`
  await expect(page.locator(`${head} [data-severity]`)).toHaveText('major')
  const beneath = `[data-block="${found!.block}"] .block-findings li.major`
  expect(await colourOf(`${head} .finding-mark`)).toBe(await colourOf(`${beneath} .finding-mark`))
  expect(await colourOf(`${head} [data-severity]`)).toBe(await colourOf(`${beneath} .severity`))
  // and it is not the text's own colour: it stands out
  expect(await colourOf(`${head} .finding-mark`)).not.toBe(await colourOf('[data-label="Findings"] .fold-label'))
  await page.locator('[data-part="page-facts"]').screenshot({ path: `${SHOTS}/page_head_findings.png` })
})

// 186 (the operator: "can already be focused right on entry"): a page with findings opens on the first, framed on the
// image and in view in the reading's own pane, the record above it unmoved; a page without opens at its top
test('a page opens on its first finding in its reading pane, and a page without findings at its top', async ({ page, request }) => {
  type Detail = { focus: string | null }
  const p94 = await (await request.get(`/api/free/works/${FINANCE}/pages/94`)).json() as Detail
  expect(p94.focus).toBe('b05')
  await page.goto(`/#/free/sources/${FINANCE}/page/94`)
  await settled(page)
  await expect(page.locator('.block-box[data-box="b05"]')).toBeVisible()
  await expect(page.locator('[data-block="b05"]')).toHaveClass(/highlighted/)
  // the window did not move: the record stands where it did
  expect(await page.evaluate(() => window.scrollY)).toBe(0)
  // a link from the Issues carries the block it opens on, and a reload keeps it
  await page.goto(`/#/free/sources/${FINANCE}/page/94?focus=b05`)
  await settled(page)
  await page.reload()
  await settled(page)
  await expect(page.locator('.block-box[data-box="b05"]')).toBeVisible()
  await page.goto('/#/issues')
  await settled(page)
  await expect(page.locator(`tr[data-page="free/${FINANCE}/94"] a`)).toHaveAttribute('href', /focus=b05/)
  // an ok page without findings: nothing framed, the window at its top
  await page.goto(`/#/free/sources/${KELLY}/page/7`)
  await settled(page)
  await expect(page.locator('.block-box')).toHaveCount(0)
  expect(await page.evaluate(() => window.scrollY)).toBe(0)
})

// The operator on finance p. 408: the finding on b10 showed no person's verdict, as the walk's named b05 only; a verdict on the page
// as a whole now speaks for a finding no verdict names. And the head says the accept once, the page protected (191.a)
test('a page verdict speaks for a finding no verdict names, and the head says the accept once and the page protected', async ({ page }) => {
  await page.goto(`/#/free/sources/${FINANCE}/page/408`)
  await settled(page)
  await page.locator('.mode button', { hasText: 'readable' }).click()
  const voice = (block: string) => page.locator(`[data-block="${block}"] .block-findings [data-voice="person"]`)
  await expect(voice('b05').locator('.person-standing')).toHaveText('accepted')
  // each with its moment (45.a)
  await expect(voice('b05').locator('.part-label')).toHaveText(/^A person's verdict, \d{1,2} Nov, \d{2}:\d{2}:$/)
  await expect(voice('b10').locator('.person-standing')).toHaveText('accepted')
  await expect(voice('b10').locator('.part-label')).toHaveText(/^A person's verdict on the page, \d{1,2} Nov, \d{2}:\d{2}:$/)
  // the note stands once: the Check line says the accept by the person's mark (H1.a: no sentence above the record, no words
  // that say it again), the note stands beneath the block the verdict speaks for, and the route says no why of its own
  const check = page.locator('[data-label="Check"] [data-part="check-line"]')
  await expect(check.locator('[data-part="person-verdict"] .person-standing')).toHaveText('accepted')
  await expect(check.locator('[data-part="check-said"]')).toHaveCount(0)
  await expect(page.locator('[data-part="said"]')).toHaveCount(0)
  await expect(page.locator('[data-block="b10"] [data-part="person-note"]')).toContainText('All 100 portfolio values')
  await expect(page.locator('[data-label="Route"] .route-why')).toHaveCount(0)
  await expect(check.locator('[data-part="protected"]')).toHaveText('protected')
  await expect(check).not.toContainText('another reason')
})

// 2c and 194.a (the operator on finance pp. 94 and 387): a figure's labels run on in one line and fold beyond a dozen, a photo's
// always; a photo on a chapter opener is chapter art, folded and quiet; a grouped figure keeps its boxes
test('a figure\'s labels run on and fold, chapter art folds quietly, and a grouped figure keeps its boxes', async ({ page }) => {
  await page.goto(`/#/free/sources/${FINANCE}/page/387`)
  await settled(page)
  await page.locator('.mode button', { hasText: 'readable' }).click()
  const art = page.locator('[data-block="b01"] details.labels-fold')
  await expect(art).not.toHaveAttribute('open')
  await expect(art.locator('> summary')).toHaveText(/^Chapter art · \d+ labels read from the photo$/)
  await page.goto(`/#/free/sources/${FINANCE}/page/94`)
  await settled(page)
  await page.locator('.mode button', { hasText: 'readable' }).click()
  const chart = page.locator('[data-block="b03"] [data-part="figure-labels"]')
  const [height, lineHeight] = await chart.evaluate(element => [element.getBoundingClientRect().height, parseFloat(getComputedStyle(element).lineHeight)])
  expect(height).toBeLessThanOrEqual(lineHeight * 2 + 4)
  await page.goto('/#/free/sources/openstax_principles_of_accounting_v1/page/305')
  await settled(page)
  await page.locator('.mode button', { hasText: 'readable' }).click()
  await expect(page.locator('[data-block="b03"] .text-group')).toHaveCount(11)
})

// 190.a (the operator on finance p. 136): a glossary entry's term stands in its attribute, and the readable mode showed the
// definition alone; the term now stands in bold before it, as the core's quotable text has it
test('a glossary entry shows its term in bold before its definition', async ({ page }) => {
  await page.goto(`/#/free/sources/${FINANCE}/page/136`)
  await settled(page)
  await page.locator('.mode button', { hasText: 'readable' }).click()
  const body = page.locator('[data-block="b19"] .block-body')
  const term = body.locator('[data-part="entry-term"]')
  await expect(term).toHaveText('accrual-basis accounting')
  expect(await term.evaluate(element => Number(getComputedStyle(element).fontWeight))).toBeGreaterThanOrEqual(700)
  await expect(body).toHaveText(/^accrual-basis accounting: an accounting system/)
})

// 172.a (the operator): an index, contents, front or back matter, a cover, a blank page or an exercise page is a category of its own,
// marked quietly beside the state, a facet with nothing chosen; in the Issues such pages stand last, noted, not repaired
test('a page that is not content says its category beside its state, and the lists narrow by it', async ({ page, request }) => {
  const ACCOUNTING = 'openstax_principles_of_accounting_v1'
  type Row = { pdf_page: number, category: string | null, page_kind: string | null, category_said: string | null }
  type Count = { value: string, count: number }
  const work = await (await request.get(`/api/free/works/${ACCOUNTING}/pages`)).json() as { pages: Row[], summary: { categories: Count[] } }
  const index = work.pages.find(row => row.category === 'index')!
  const exercises = work.summary.categories.find(count => count.value === 'exercise')!
  // the page's head: the category beside the state; its hover says what it means, the API's line (177.a), and what the
  // reader called the page
  expect(index.category_said).toBeTruthy()
  await page.goto(`/#/free/sources/${ACCOUNTING}/page/${index.pdf_page}`)
  await settled(page)
  await page.locator('.summary [data-category="index"]').hover()
  const card = page.locator('[data-part="hover-card"]')
  await expect(card.locator('[data-row="means"] .card-value')).toHaveText(index.category_said!)
  await expect(card.locator('[data-row="the reader called it"] .card-value')).toHaveText(index.page_kind!.replace(/_/g, ' '))
  // the work: every category a value of its facet, none chosen; a pick narrows the table to exactly its pages
  await page.goto(`/#/free/sources/${ACCOUNTING}`)
  await settled(page)
  await asTable(page)
  await page.locator('.facet-trigger[data-facet="category"]').click()
  await expect(page.locator('.facet-option[data-facet="category"]')).toHaveCount(work.summary.categories.length)
  await expect(page.locator('.facet-option[data-facet="category"].chosen')).toHaveCount(0)
  await page.keyboard.press('Escape')
  await expect(page.locator(`tr[data-page="${index.pdf_page}"] [data-category="index"]`)).toHaveText('index')
  await pick(page, 'category', 'exercise')
  await expect(page.locator('tbody tr[data-page]')).toHaveCount(exercises.count)
  await expect(page.locator('tbody tr[data-page] [data-category="exercise"]')).toHaveCount(exercises.count)
  // the Issues: the open pages that are not content after the rest, under their own heading, as the API ordered them; a
  // page a person settled stands in its own fold below (211.a)
  type Issue = { source_id: string, pdf_page: number, apart: boolean, listed_state: string }
  const issues = (await (await request.get('/api/issues')).json() as { rows: Issue[] }).rows
  await page.goto('/#/issues')
  await settled(page)
  const apart = page.locator('[data-part="apart"] tbody tr[data-page]')
  const SETTLED = ['decided_by_a_person', 'decided_by_an_automated_review']
  const open = issues.filter(row => !SETTLED.includes(row.listed_state ?? ''))
  const apartCount = open.filter(row => row.apart).length
  await expect(apart).toHaveCount(apartCount)
  // the heading only where such a page waits: on 18 Nov the last one, accounting p. 338, got a valid reading
  await expect(page.locator('[data-part="apart"] h2')).toHaveCount(apartCount ? 1 : 0)
  if (apartCount) await expect(page.locator('[data-part="apart"] h2')).toContainText('Not content: noted, not repaired')
  // every list stands in one grid, the settled pages' folds opened, a person's and an automated review's: their State,
  // Reasons and Why columns start at one x
  const folds = [['decided_by_a_person', 'decided'], ['decided_by_an_automated_review', 'reviewed']]
    .filter(([state]) => issues.some(row => row.listed_state === state))
  for (const [, part] of folds) await page.locator(`[data-part="${part}"] > summary`).click()
  const lists = (open.some(row => !row.apart) ? 1 : 0) + (apartCount ? 1 : 0) + folds.length
  for (const column of [2, 3, 4]) {
    const at = await page.locator(`.grouped-rows thead th:nth-child(${column})`).evaluateAll(cells => cells.map(cell => cell.getBoundingClientRect().left))
    expect(at).toHaveLength(lists)
    expect(Math.max(...at) - Math.min(...at)).toBeLessThanOrEqual(1)
  }
  await page.screenshot({ path: `${SHOTS}/issues_apart.png`, fullPage: true })
  // the exercise pages through the page list's filter, as many as the API lists (O3.a: the overview's table is gone)
  const exercise = (await (await request.get('/api/pages', { params: { category: 'exercise' } })).json() as { rows: unknown[] }).rows
  await page.goto('/#/pages?category=exercise')
  await settled(page)
  await expect(page.locator('.facet-count-label')).toHaveText(new RegExp(`^${exercise.length.toLocaleString('en')} of `))
})

// The operator on accounting p. 524: its head "reads as code", and its readings said "attempt 0, 1, 0, 2". The sentence and each
// reading's number and words are the API's, the core's words for what a reading was (86efdb2); checked against its JSON
test('a page not served says why in its Check line\'s words, and its readings stand numbered, each saying what it was', async ({ page, request }) => {
  const ACCOUNTING = 'openstax_principles_of_accounting_v1'
  type Shown = { check_said: string | null, form: FormJson }
  const api = await (await request.get(`/api/free/works/${ACCOUNTING}/pages/524`)).json() as Shown
  expect(api.check_said).toMatch(/^not served: .+; the PDF's text layer is served instead$/)
  await page.goto(`/#/free/sources/${ACCOUNTING}/page/524`)
  await settled(page)
  // the sentence that stood above the record is the Check line's words now (H1.a)
  await expect(page.locator('[data-label="Check"] [data-part="check-said"]')).toHaveText(`· ${api.check_said!}`)
  await expect(page.locator('[data-part="said"]')).toHaveCount(0)
  // the readings in the API's order, its result in its words; what each was (its purpose, the reader's own count) stands in its
  // card, not in the line (#18)
  const readings = page.locator('[data-part="page-form"] [data-panel="readings"] tbody[data-reading]')
  expect(await readings.evaluateAll(bodies => bodies.map(body => body.getAttribute('data-reading')))).toEqual(api.form.readings.map(one => one.key))
  await expect(readings.locator('.reading-row .result')).toHaveText(api.form.readings.map(one => one.result_said))
  const first = api.form.readings[0]
  await readings.first().locator('.reading-row .time-cell .hover-card-host').focus()
  await expect(page.locator('[data-part="hover-card"] .card-label')).toHaveText(first.hover.map(row => row.label))
  await page.screenshot({ path: `${SHOTS}/page_not_served.png` })
})

test('a table wider than its column stays inside the column', async ({ page }) => {
  await page.goto(`/#/free/sources/${FINANCE}/page/119`)
  await settled(page)
  // the page opens on its reading, as every page does (227.a)
  await expect(page.locator('.mode button', { hasText: 'readable' })).toHaveAttribute('aria-pressed', 'true')
  const overflow = await page.locator('.reading').evaluate(reading => {
    const edge = reading.getBoundingClientRect().right
    return [...reading.querySelectorAll('.table-scroll')].map(scroller => scroller.getBoundingClientRect().right - edge)
  })
  expect(overflow.length).toBeGreaterThan(0)
  expect(Math.max(...overflow)).toBeLessThanOrEqual(1)
})

test('a block under the pointer is framed on the original exactly where the reader placed it', async ({ page, request }) => {
  type Detail = { trace: { image_size: number[] }, reading: { blocks: { id: string, bbox: number[] | null }[] } }
  const detail = await (await request.get(`/api/free/works/${KELLY}/pages/7`)).json() as Detail
  const [width, height] = detail.trace.image_size
  const placed = detail.reading.blocks.filter(block => block.bbox)
  await page.goto(`/#/free/sources/${KELLY}/page/7`)
  await settled(page)

  // the first table: its frame must sit on the image's pixels the reader named, within two pixels
  const table = placed.find(block => block.id === 'b04') ?? placed[0]
  await page.locator(`[data-block="${table.id}"]`).hover()
  const frame = page.locator(`[data-box="${table.id}"]`)
  await expect(frame).toBeVisible()
  const image = (await page.locator('.page-frame img').boundingBox())!
  const drawn = (await frame.boundingBox())!
  const [x0, y0, x1, y1] = table.bbox!
  expect(Math.abs(drawn.x - (image.x + x0 / width * image.width))).toBeLessThanOrEqual(2)
  expect(Math.abs(drawn.y - (image.y + y0 / height * image.height))).toBeLessThanOrEqual(2)
  expect(Math.abs(drawn.width - (x1 - x0) / width * image.width)).toBeLessThanOrEqual(2)
  expect(Math.abs(drawn.height - (y1 - y0) / height * image.height)).toBeLessThanOrEqual(2)
  // its stroke stands outside the box: a box hugs the printed text, and a stroke drawn inside it covered the glyphs' outer
  // pixels, which read as a box a little off (the operator, 18 Nov)
  expect(await frame.evaluate(element => {
    const style = getComputedStyle(element)
    return [style.borderTopWidth, style.borderLeftWidth, style.outlineWidth, style.outlineStyle]
  })).toEqual(['0px', '0px', '2px', 'solid'])
  await page.screenshot({ path: `${SHOTS}/page_box.png` })

  // the last placed block lies low on the page: its frame is brought into the original's view
  const last = placed.at(-1)!
  await page.locator(`[data-block="${last.id}"]`).scrollIntoViewIfNeeded()
  await page.locator(`[data-block="${last.id}"]`).hover()
  await expect(page.locator(`[data-box="${last.id}"]`)).toBeInViewport()
  await page.screenshot({ path: `${SHOTS}/page_box_low.png` })
})

test('formulas are typeset with KaTeX and its fonts arrive', async ({ page }) => {
  await page.goto(`/#/free/sources/${KELLY}/page/4`)
  await settled(page)
  await expect(page.locator('.katex-display').first()).toBeVisible()
  await expect(page.locator('.katex-error')).toHaveCount(0)
  expect(await page.evaluate(() => document.fonts.ready.then(() => document.fonts.check('16px KaTeX_Main')))).toBe(true)
  await page.locator('.reading').screenshot({ path: `${SHOTS}/page_formulas.png` })
})

test('the raw reading is shown as text, exactly as stored', async ({ page }) => {
  await page.goto(`/#/free/sources/${KELLY}/page/4`)
  await settled(page)
  await page.locator('.mode button', { hasText: 'raw' }).click()
  await expect(page.locator('pre.raw')).toContainText(':::')
})

// 228.a (the operator on accounting p. 398: "then the only thing that still confuses me is that the error stands at the top, although I entered a correction"; on p. 338: "line 86? then please line numbers in the read-only editor too"): a validator's error stands on
// the block it names, in a finding's look, muted and saying so where a person has looked; each error in the list above
// jumps to its block and opens the raw text at its line, marked, the lines numbered as the validator counts them in a
// gutter the copied text leaves out
test('a validator\'s error stands on its block, muted once a person looked, and opens the raw text at its numbered line', async ({ page, request }) => {
  const ACCOUNTING = 'openstax_principles_of_accounting_v1'
  type Placed = { said: string, message: string, block: string | null, line: number | null, at_line?: number | null, looked: string | null,
    corrected: boolean }
  type Detail = { raw: string, reading: { error_places: Placed[] } }
  const colour = (selector: string) => page.locator(selector).first().evaluate(element => getComputedStyle(element).color)
  const p398 = await (await request.get(`/api/free/works/${ACCOUNTING}/pages/398`)).json() as Detail
  const b04 = p398.reading.error_places.find(error => error.block === 'b04')
  test.skip(!b04 || !b04.looked, 'accounting p. 398 holds no error on b04 a person looked at today')
  await page.goto(`/#/free/sources/${ACCOUNTING}/page/398`)
  await settled(page)
  // on its block: the flag and the message, muted, saying who looked
  const onBlock = page.locator('[data-block="b04"] [data-part="block-errors"] li').first()
  await expect(onBlock.locator('.error-message')).toHaveText(b04!.message)
  await expect(onBlock.locator('[data-part="error-looked"]')).toHaveText(`a person noted${b04!.corrected ? ' and corrected' : ''} b04`)
  expect(await colour('[data-block="b04"] [data-part="block-errors"] .error-message')).toBe(await colour('[data-block="b04"] .block-head'))
  // in the list: the error as the validator wrote it, muted the same way, its block a jump and its line a way to the raw text
  const listed = page.locator('[data-part="parse-errors"] li').first()
  await expect(listed.locator('.error-said')).toHaveText(b04!.said)
  await expect(listed.locator('[data-part="error-looked"]')).toContainText('a person noted')
  await page.locator('[data-part="parse-errors"]').screenshot({ path: `${SHOTS}/errors_listed.png` })
  await onBlock.locator('[data-part="show-raw"]').click()
  // the raw text opens at the fault's own line where page/1.4 names it in its message, else at the line the block opens on
  const at = b04!.at_line ?? b04!.line
  const marked = page.locator('pre.raw .numbered-line.marked')
  await expect(marked).toHaveAttribute('data-line', String(at))
  await expect(page.locator(`pre.raw .numbered-line[data-line="${b04!.line}"]`)).toContainText('#b04')
  await expect(marked).toBeInViewport()
  // every line an error names, marked as the API spans it (its block, from the opening fence to the closing one), here
  // quietly, as a person has looked at b04's error; the core's own data, where the unit tests invent theirs
  const spanned = new Set((p398.reading.error_places as (Placed & { lines?: number[] | null })[]).flatMap(error => {
    const [from, to] = error.lines ?? (error.line ? [error.line, error.line] : [1, 0])
    return [...Array.from({ length: to - from + 1 }, (_, step) => from + step), ...(error.at_line ? [error.at_line] : [])]
  }))
  await expect(page.locator('pre.raw [data-mark]')).toHaveCount(spanned.size)
  await expect(page.locator(`pre.raw .numbered-line[data-line="${at}"]`)).toHaveAttribute('data-mark', 'error-looked')
  // the gutter's number is the line's, and none of it is text: the pre holds the reading as stored, a selection copies it
  expect(await marked.evaluate(line => getComputedStyle(line, '::before').content)).toBe(`"${at}"`)
  expect(await page.locator('pre.raw').evaluate(pre => pre.textContent)).toBe(p398.raw)
  const copied = await page.locator('pre.raw').evaluate(pre => {
    const range = document.createRange()
    range.selectNodeContents(pre)
    const selection = window.getSelection()!
    selection.removeAllRanges()
    selection.addRange(range)
    return selection.toString()
  })
  expect(copied.replace(/\n+$/, '')).toBe(p398.raw.replace(/\n+$/, ''))
  await page.locator('pre.raw').screenshot({ path: `${SHOTS}/raw_numbered.png` })
})

test('a validator\'s error nobody looked at stands red, on its block and in the raw text as a compiler marks it', async ({ page, request }) => {
  // accounting p. 338 as read until 18 Nov, when a valid direct reading replaced it: skipped while no free page holds such
  // errors; the unit tests hold the marks on an invented reading
  const ACCOUNTING = 'openstax_principles_of_accounting_v1'
  type Placed = { said: string, message: string, block: string | null, line: number | null, at_line?: number | null, looked: string | null,
    corrected: boolean }
  type Detail = { raw: string, reading: { error_places: Placed[] } | null }
  const colour = (selector: string) => page.locator(selector).first().evaluate(element => getComputedStyle(element).color)
  const p338 = await (await request.get(`/api/free/works/${ACCOUNTING}/pages/338`)).json() as Detail
  test.skip(!p338.reading, 'accounting p. 338 has no reading today')
  const lineOnly = p338.reading!.error_places.find(error => !error.block && error.line)
  const b13 = p338.reading!.error_places.find(error => error.block === 'b13')
  test.skip(!lineOnly || !b13 || Boolean(b13.looked), 'accounting p. 338 holds no such errors today')
  await page.goto(`/#/free/sources/${ACCOUNTING}/page/338`)
  await settled(page)
  expect(await colour('[data-block="b13"] [data-part="block-errors"] .error-message')).not.toBe(await colour('[data-block="b13"] .block-head'))
  await expect(page.locator('[data-block="b13"] [data-part="error-looked"]')).toHaveCount(0)
  const alone = page.locator('[data-part="parse-errors"] li', { hasText: lineOnly!.said })
  await expect(alone.locator('[data-part="error-block"]')).toHaveCount(0)
  await alone.locator('[data-part="show-raw"]').click()
  await expect(page.locator('pre.raw .numbered-line.marked')).toHaveAttribute('data-line', String(lineOnly!.line))
  await expect(page.locator('pre.raw .numbered-line.marked')).toBeInViewport()
  // as a compiler marks an error (line 1's A.a, 18 Nov): b13's whole block from its opening fence to its closing one, the
  // named line strongest and in the error's colour, and the line named alone; nothing else
  const [first, last] = (b13 as Placed & { lines: number[] }).lines
  const named = page.locator(`pre.raw .numbered-line[data-line="${b13!.at_line ?? b13!.line}"]`)
  await expect(named).toHaveAttribute('data-mark', 'error-named')
  await expect(page.locator(`pre.raw .numbered-line[data-line="${last}"]`)).toHaveAttribute('data-mark', 'error-block')
  await expect(page.locator(`pre.raw .numbered-line[data-line="${last}"]`)).toHaveText(/^:::\s*$/)
  expect(first).toBe(b13!.line)
  const marked338 = new Set((p338.reading!.error_places as (Placed & { lines: number[] | null })[]).flatMap(error => {
    const [from, to] = error.lines ?? (error.line ? [error.line, error.line] : [1, 0])
    return Array.from({ length: to - from + 1 }, (_, at) => from + at)
  }))
  await expect(page.locator('pre.raw [data-mark]')).toHaveCount(marked338.size)
  expect(await named.evaluate(line => getComputedStyle(line, '::before').color)).toBe(await colour('[data-part="parse-errors"] li'))
  await named.scrollIntoViewIfNeeded()
  await page.locator('pre.raw').screenshot({ path: `${SHOTS}/raw_error_block.png` })
})

test('a page without a reading shows what serves it in its place in its coverage, named, and offers no tab', async ({ page, request }) => {
  // the Kelly paper's page 3: the provider blocked its reading, so its text layer serves it (21 Nov: the quoted tab is gone)
  type Detail = { reading: unknown | null, ladder: { served_by: string | null } | null }
  const detail = await (await request.get(`/api/free/works/${KELLY}/pages/3`)).json() as Detail
  test.skip(detail.reading !== null || !detail.ladder?.served_by, 'Kelly p. 3 is no longer a page without a reading served by its text layer')
  await page.goto(`/#/free/sources/${KELLY}/page/3`)
  await settled(page)
  await expect(page.locator('.mode button')).toHaveCount(0)
  const coverage = page.locator('[data-label="Coverage"]')
  await coverage.locator('> summary .fold-label').click()
  const served = coverage.locator('[data-part="served-text"]')
  await expect(served.locator('.fold-title').first()).toHaveText(`text served: ${detail.ladder!.served_by}`)
  await served.locator('summary').click()
  await expect(served.locator('.served-body, .served-none')).toBeVisible()
  await page.screenshot({ path: `${SHOTS}/page_served_by_text_layer.png` })
})

// 227.a (the operator, 12 Nov): every page with a reading opens on it, one served from its text layer too, so the switch a person
// uses page after page never moves; the head says what is served, and the quoted text is one click away. Accounting
// p. 398 is served from its text layer (its reading stayed malformed), Kelly p. 4 from its reading
test('a page served from its text layer opens on its reading as a served page does, and says nothing of it is served', async ({ page, request }) => {
  const ACCOUNTING = 'openstax_principles_of_accounting_v1'
  type Detail = { from_fallback: boolean, reading: unknown | null }
  const textLayer = await (await request.get(`/api/free/works/${ACCOUNTING}/pages/398`)).json() as Detail
  test.skip(!textLayer.from_fallback || !textLayer.reading, 'accounting p. 398 is no longer a text-layer page with a reading')
  for (const [work, number, buttons] of [[ACCOUNTING, 398, ['readable', 'raw']], [KELLY, 4, ['readable', 'raw', 'as served']]] as const) {
    await page.goto(`/#/free/sources/${work}/page/${number}`)
    await settled(page)
    await expect(page.locator('.mode button')).toHaveText([...buttons])
    await expect(page.locator('.mode button', { hasText: 'readable' })).toHaveAttribute('aria-pressed', 'true')
  }
  // on the text-layer page the head says what is served, and "as served" says the reading is not (21 Nov)
  await page.goto(`/#/free/sources/${ACCOUNTING}/page/398`)
  await settled(page)
  await expect(page.locator('[data-part="page-facts"]')).toContainText('text layer')
  await expect(page.locator('[data-part="as-served-off"]')).toContainText('nothing of the reading is served')
  await page.screenshot({ path: `${SHOTS}/page_text_layer_readable.png` })
})

test('a finding of the judge stands beneath the block it names, and the line above leads to it', async ({ page, request }) => {
  // a page chosen by its state when the check runs, not by its number: a person's walk changes the real pages
  type Issue = { source_id: string, pdf_page: number, from_fallback: boolean, focus: string | null }
  const issues = (await (await request.get('/api/issues')).json() as { rows: Issue[] }).rows
  const chosen = issues.find(row => row.from_fallback && row.focus)
  test.skip(!chosen, 'the export holds no page served from its text layer with a finding on a block')
  const detail = await (await request.get(`/api/free/works/${chosen!.source_id}/pages/${chosen!.pdf_page}`)).json() as {
    reading: { blocks: { id: string, findings: unknown[] }[] } | null
  }
  const named = detail.reading?.blocks.find(block => block.findings.length > 0)
  test.skip(!named, 'the export holds no finding with a block on this page')
  await page.goto(`/#/free/sources/${chosen!.source_id}/page/${chosen!.pdf_page}`)
  await settled(page)
  // a page the judge found bad is served from its text layer, and opens on its reading as every page does (227.a)
  await expect(page.locator('.mode button', { hasText: 'readable' })).toHaveAttribute('aria-pressed', 'true')
  const block = page.locator(`[data-block="${named!.id}"]`)
  await expect(block.locator('.block-findings [data-finding]')).toHaveCount(named!.findings.length)
  await page.locator('.found-at button', { hasText: named!.id }).click()
  await expect(block).toHaveClass(/highlighted/)
  // marked is not enough: the reader has to see it without searching, from its start: its top in the window. A share of the
  // block stood for that before the page's record grew to labelled lines (184); a tall block below them shows its start,
  // not half of itself
  const startInView = async () => {
    const box = (await block.boundingBox())!
    expect(box.y).toBeGreaterThanOrEqual(-1)
    expect(box.y).toBeLessThan(page.viewportSize()!.height - 40)
  }
  await startInView()
  // → now (43.a): every block link takes the window to the analysis, as show does, so the head's line no longer stays in
  // sight (its rule of 4 Nov, "only the reading's column scrolls", reversed); the analysis stands at the window's top, or the
  // window as far down as the page goes
  expect(await page.locator('[data-part="analysis"]').evaluate(element => {
    const top = element.getBoundingClientRect().top
    return top >= -2 && (top <= 2 || window.scrollY >= document.documentElement.scrollHeight - window.innerHeight - 1)
  })).toBe(true)
  // a pixel of slack: the scroll lands the top on a subpixel (measured -0.22 px)
  expect((await block.boundingBox())!.y).toBeGreaterThanOrEqual(-1)
  await page.screenshot({ path: `${SHOTS}/page_finding.png` })

  // a second click brings the block back after the reader scrolled away, and so does a click from the raw text
  await page.locator('.reading').evaluate(reading => reading.scrollTo({ top: reading.scrollHeight }))
  await expect(block).not.toBeInViewport()
  await page.locator('.found-at button', { hasText: named!.id }).click()
  await expect(block).toBeInViewport()
  await startInView()
  await page.locator('.mode button', { hasText: 'raw' }).click()
  await page.locator('.found-at button', { hasText: named!.id }).click()
  await expect(block).toBeInViewport()
  await startInView()
  // and the window at the analysis again (43.a)
  expect(await page.locator('[data-part="analysis"]').evaluate(element => {
    const top = element.getBoundingClientRect().top
    return top >= -2 && (top <= 2 || window.scrollY >= document.documentElement.scrollHeight - window.innerHeight - 1)
  })).toBe(true)
})

type IssueRow = { knowledge_base: string, source_id: string, pdf_page: number, route: string, from_fallback: boolean,
  route_why: string | null, check: { state: string }, listed_state: string }

// The operator's 24.a: the walk through the issues goes page, back, next page; the choice made above the list must survive it
test('the issues list the pages to look at, one click from each, and keep their choice on the way back', async ({ page, request }) => {
  const issues = await (await request.get('/api/issues')).json() as { rows: IssueRow[] }
  test.skip(issues.rows.length === 0, 'no page needs a look on this machine')
  await page.goto('/#/issues')
  await settled(page)
  await expect(page.locator('.view-title')).toHaveText('Issues')
  await expect(page.locator('tbody tr[data-page]')).toHaveCount(issues.rows.length)
  // a state the open list holds, as the facet narrows by it: the state a page is listed in (211.a)
  const state = issues.rows.find(row => row.listed_state !== 'decided_by_a_person')!.listed_state
  const chosen = issues.rows.filter(row => row.listed_state === state).length
  await pick(page, 'state', state)
  await expect(page).toHaveURL(new RegExp(`#/issues\\?state=${state}$`))
  await expect(page.locator('tbody tr[data-page]')).toHaveCount(chosen)
  await page.locator('tbody tr[data-page] a').first().click()
  await expect(page).toHaveURL(/#\/free\/sources\/.+\/page\/\d+$/)
  await page.goBack()
  await expect(page.locator('tbody tr[data-page]')).toHaveCount(chosen)
  await page.screenshot({ path: `${SHOTS}/issues.png` })
})

// The operator's 25.a: a reading the judge found bad that the search serves all the same says why, by its route
test('a page the judge found bad but whose reading is served says why in the issues', async ({ page, request }) => {
  const issues = await (await request.get('/api/issues')).json() as { rows: IssueRow[] }
  // an open one where there is, else one a person settled, in its fold (211.a): its row says the same
  const candidates = issues.rows.filter(row => row.check.state === 'issue' && !row.from_fallback)
  const served = candidates.find(row => row.listed_state === 'issue') ?? candidates[0]
  test.skip(!served, 'the export holds no issue whose reading is served')
  await page.goto('/#/issues')
  await settled(page)
  if (served!.listed_state === 'decided_by_a_person') await page.locator('[data-part="decided"] > summary').click()
  const row = page.locator(`[data-page="${served!.knowledge_base}/${served!.source_id}/${served!.pdf_page}"]`)
  // the route's why on the row, the whole route in its card (159.a, 203.a), no browser tooltip
  const why = served!.route_why ?? served!.route
  await expect(row.locator('.why')).toHaveText(why)
  await expect(row.locator('.why [title]')).toHaveCount(0)
  await row.locator('.why .route-why').hover()
  await expect(page.locator('[data-part="hover-card"] [data-row="route"] .card-value')).toHaveText(served!.route)
  await row.scrollIntoViewIfNeeded()
  await page.screenshot({ path: `${SHOTS}/issues_served_despite.png` })
})

// The Librarian in the browser check (L1.a): the app runs with --no-librarian, so these tools and answers come from the
// browser and no check reaches the librarian or a model. Invented words over a free work, so a screenshot holds no licensed
// text; the tools' names and their arguments are the server's.
function aField(name: string, kind: string, extra: Record<string, unknown> = {}) {
  return { name, kind, required: false, default: null, server_default: null, choices: [], minimum: null, maximum: null, description: null,
    folded: false, ...extra }
}

function aLibrarianTool(name: string, fields: ReturnType<typeof aField>[], extra: Record<string, unknown> = {}) {
  return { name, label: ({ search: 'search (BM25)', semantic_search: 'semantic (hybrid)' } as Record<string, string>)[name] ?? name, description: `Invented: what ${name} does. Local, no model, milliseconds, free.`, cost_said: 'local · no model · milliseconds · free',
    fields, folded_title: null, input_schema: {}, ...extra }
}

const REQUIRED = { required: true }
const LIBRARIAN = { enabled: true, url: 'http://librarian:8765/mcp', why_not: null, tools: [
  aLibrarianTool('works', []),
  aLibrarianTool('search_works', [aField('query', 'text', REQUIRED), aField('corpus', 'text', { default: 'all', server_default: 'all' }),
    aField('hits', 'integer', { default: 10, server_default: 10, minimum: 1, maximum: 50 })]),
  aLibrarianTool('search', [aField('query', 'text', REQUIRED), aField('corpus', 'text', { default: 'all', server_default: 'all' }),
    aField('hits', 'integer', { default: 6, server_default: 6, minimum: 1, maximum: 50 }), aField('work', 'text')]),
  aLibrarianTool('semantic_search', [aField('question', 'text', REQUIRED), aField('hits', 'integer', { default: 10, server_default: 10 }),
    aField('search_query', 'text', { folded: true }), aField('concept_query', 'text', { folded: true }),
    aField('keywords', 'list', { folded: true }), aField('router', 'boolean', { default: false, server_default: true })],
  { folded_title: 'your own translation, which spares the router', cost_said: 'about two seconds · a paid API · a fraction of a cent' }),
  aLibrarianTool('toc', [aField('work', 'text', REQUIRED), aField('depth', 'integer', { default: 2, server_default: 2 })]),
  aLibrarianTool('open_page', [aField('work', 'text', REQUIRED), aField('page', 'text', REQUIRED),
    aField('printed', 'boolean', { default: false, server_default: false })]),
  aLibrarianTool('page_image', [aField('work', 'text', REQUIRED), aField('page', 'text', REQUIRED)]),
] }
const LIBRARIAN_HIT = { rank: 1, knowledge_base: 'free', work: 'carta-conversano-kelly-2020', title: 'Practical Implementation of the Kelly Criterion',
  edition_said: '2020', page: '3', page_said: 'PDF p. 3', section: '2 The model', score: 9.12, snippet: 'the optimal strategy is to bet a fraction of wealth',
  text: null, route: 'vision reading', licence: 'CC BY 4.0', terms_missing: [], view: `/free/sources/${KELLY}/page/3` }

// what the invented librarian answers each tool, in the API's shape: its head, its parts, the answer as it came
function librarianAnswer(tool: string, args: Record<string, unknown>) {
  const quick = { seconds: 0.036, model_ran: false, model_said: 'no model' }
  if (tool === 'works') {
    return { tool, arguments: args, head: { state: 'found', count: '2 works', ...quick }, answer: { result: [] }, works: [
      { work: 'carta-conversano-kelly-2020', title: 'Practical Implementation of the Kelly Criterion', edition_said: '2020', knowledge_base: 'free',
        licence: 'CC BY 4.0', route: 'vision reading', pages: 12, subject: 'How big a bet should be.', kept_for: null, kept_editions: [] },
      { work: 'an-invented-glossary', title: 'An Invented Glossary', edition_said: null, knowledge_base: 'free', licence: 'CC BY 4.0',
        route: 'html, parsed by section', pages: 40, subject: null, kept_for: null, kept_editions: [] }] }
  }
  if (tool === 'search') {
    return { tool, arguments: args, head: { state: 'found', count: '1 hit', ...quick }, hits: [LIBRARIAN_HIT],
      answer: { state: 'found', query: args.query, corpus: 'all', hits: [{ title: LIBRARIAN_HIT.title, page: { label: '3', pdf: '3' } }] } }
  }
  if (tool === 'semantic_search') {
    const routed = args.router === true
    return { tool, arguments: args, answer: { state: 'found', question: args.question, relevance: 0.41, relevance_floor: 0.45, below_floor: true },
      head: { state: 'found', count: '1 hit', relevance: 0.41, relevance_floor: 0.45, below_floor: true, seconds: 2.04,
        floor_said: 'below the floor (0.410 < 0.450): the books likely say nothing on this', model_ran: routed,
        model_said: routed ? 'a model ran: an-invented-model' : 'no model ran' },
      plan: routed ? { search_query: 'bond discount', concept_query: 'bond pricing', keywords: ['bond', 'discount'], behaviour: 'answer', fell_back: false } : null,
      hits: [{ ...LIBRARIAN_HIT, score: 0.41, text: 'the optimal strategy is to bet a fraction of wealth, the whole chunk of the page' }] }
  }
  return { tool, arguments: args, head: { state: 'nothing found', ...quick }, answer: { state: 'nothing found' } }
}

// the invented librarian on the page's two routes; every call's body as the page sent it
async function mockLibrarian(page: Page, posts: { tool: string, arguments: Record<string, unknown> }[] = []): Promise<void> {
  await page.route('**/api/librarian', route => route.fulfill({ json: LIBRARIAN }))
  await page.route('**/api/librarian/call', route => {
    const body = route.request().postDataJSON() as { tool: string, arguments: Record<string, unknown> }
    posts.push(body)
    return route.fulfill({ json: librarianAnswer(body.tool, body.arguments) })
  })
}

test('the Librarian stands each tool a tab in the server\'s order, a form from its schema, an answer with its raw JSON a click away (L1.a)', async ({ page }) => {
  const posts: { tool: string, arguments: Record<string, unknown> }[] = []
  await mockLibrarian(page, posts)
  await page.setViewportSize({ width: 1280, height: 900 })
  await page.goto('/#/librarian')
  await settled(page)
  // the two search tools by the view's names, the code name in the tab's head (the standing rule)
  await expect(page.locator('[data-part="tabs"] button')).toHaveText(['works', 'search_works', 'search (BM25)', 'semantic (hybrid)', 'toc',
    'open_page', 'page_image'])
  await expect(page.locator('[data-part="tool-name"]')).toHaveText('tool: works')
  // works, which requires nothing, called on the page's own address: a client's first call
  await expect(page.locator('[data-part="works-table"] tr[data-work]')).toHaveCount(2)
  expect(posts).toEqual([{ tool: 'works', arguments: {} }])
  // the tabs stay under the pointer, tab after tab
  const tab = page.locator('[data-tab="search"]')
  const at = await tab.boundingBox()
  for (const name of ['toc', 'semantic_search', 'works', 'page_image', 'search']) {
    await page.locator(`[data-tab="${name}"]`).click()
    expect(await tab.boundingBox(), `the tabs moved after ${name}`).toEqual(at)
  }
  // search: its form from its schema, Run, the hit as a card, its page a link into this view, the address naming the call
  await expect(page.locator('[data-part="tool-name"]')).toHaveText('tool: search')
  await page.locator('[data-field="query"] input').fill('kelly fraction')
  await page.locator('[data-part="run"]').click()
  await expect(page.locator('[data-hit="1"] [data-part="hit-page"]')).toHaveAttribute('href', `#/free/sources/${KELLY}/page/3`)
  await expect(page).toHaveURL(/#\/librarian\?tool=search&query=kelly(\+|%20)fraction$/)
  expect(posts.at(-1)).toEqual({ tool: 'search', arguments: { query: 'kelly fraction' } })
  const raw = page.locator('[data-part="raw-json"]')
  await raw.locator('summary').click()
  expect(JSON.parse(await raw.locator('pre').textContent() ?? '')).toMatchObject({ state: 'found', query: 'kelly fraction' })
  await page.screenshot({ path: `${SHOTS}/librarian_search.png` })
  // F5 makes the same call again from the address; a tab alone that requires an argument makes none
  const made = posts.length
  await page.reload()
  await settled(page)
  await expect(page.locator('[data-hit="1"]')).toBeVisible()
  expect(posts.slice(made)).toEqual([{ tool: 'search', arguments: { query: 'kelly fraction' } }])
  await page.locator('[data-tab="toc"]').click()
  await expect(page).toHaveURL(/tool=toc$/)
  expect(posts.length).toBe(made + 1)
  // and the check sees the tabs move where they do: a line set before them, a moment
  await page.evaluate(() => document.querySelector('[data-part="tabs"]')!.before(Object.assign(document.createElement('p'), {
    textContent: 'a line that pushes the tabs down' })))
  expect(await tab.boundingBox()).not.toEqual(at)
})

test('semantic_search keeps the router off by default and passes it through, its relevance below the floor in the warning role (L1.a)', async ({ page }) => {
  const posts: { tool: string, arguments: Record<string, unknown> }[] = []
  await mockLibrarian(page, posts)
  await page.goto('/#/librarian?tool=semantic_search')
  await settled(page)
  const router = page.locator('[data-field="router"] input')
  await expect(router).not.toBeChecked()
  expect(posts).toEqual([])  // a tab alone calls nothing that requires an argument
  // the caller's own translation folded beneath
  await expect(page.locator('[data-part="folded-fields"] summary')).toHaveText('your own translation, which spares the router')
  await page.locator('[data-field="question"] input').fill('what is a bond discount?')
  await page.locator('[data-part="run"]').click()
  await expect(page.locator('[data-part="model"]')).toHaveText('no model ran')
  expect(posts.at(-1)).toEqual({ tool: 'semantic_search', arguments: { question: 'what is a bond discount?', router: false } })
  await expect(page.locator('[data-part="plan"]')).toHaveCount(0)
  // below the floor in words and in the warning role, apart from the head's other words
  const floor = page.locator('[data-part="floor"]')
  await expect(floor).toContainText('below the floor')
  const colour = (selector: string) => page.locator(selector).first().evaluate(element => getComputedStyle(element).color)
  expect(await colour('[data-part="floor"]')).not.toBe(await colour('[data-part="count"]'))
  // the whole chunk folded beneath its card
  await page.locator('[data-part="whole-chunk"] summary').click()
  await expect(page.locator('[data-part="whole-chunk"] .chunk-text')).toContainText('the whole chunk of the page')
  await page.screenshot({ path: `${SHOTS}/librarian_semantic.png` })
  // ticked, the router reaches the librarian as true, and the plan it made stands
  await router.check()
  await page.locator('[data-part="run"]').click()
  await expect(page.locator('[data-part="plan"]')).toContainText('bond discount')
  expect(posts.at(-1)).toEqual({ tool: 'semantic_search', arguments: { question: 'what is a bond discount?', router: true } })
  await expect(page).toHaveURL(/router=true/)
})

test('a librarian that does not answer is said in words, and without its fixtures the page calls nothing (L1.a)', async ({ page }) => {
  await page.route('**/api/librarian', route => route.fulfill({ json: { enabled: true, url: 'http://librarian:8765/mcp', tools: [],
    why_not: 'The librarian does not answer at http://librarian:8765/mcp: ConnectError: connection refused' } }))
  await page.goto('/#/librarian')
  await settled(page)
  await expect(page.locator('[data-part="why-not"]')).toContainText('does not answer')
  await expect(page.locator('[data-part="tabs"]')).toHaveCount(0)
  // the app of the browser check runs with --no-librarian: the page says so, and no call can reach the librarian
  await page.unroute('**/api/librarian')
  await page.reload()
  await settled(page)
  await expect(page.locator('[data-part="why-not"]')).toContainText('--no-librarian')
})

test('the calls list who asked what, and an answered page opens its view', async ({ page, request }) => {
  type Answered = { view: { pdf_page: number } | null }
  const listed = await (await request.get('/api/calls')).json() as { why_not: string | null, calls: { answered: Answered[] }[] }
  test.skip(Boolean(listed.why_not), 'no call log on this machine, as on a clone')
  await page.goto('/#/calls')
  await settled(page)
  await expect(page.locator('.call-rows tbody tr')).toHaveCount(listed.calls.length)
  await page.screenshot({ path: `${SHOTS}/calls.png` })
  // a page's link: a call that answered with a work (its contents, say) links to the work, which is no page (16 Nov)
  const linked = page.locator('.answered:not(details) a[href*="/page/"]').first()
  test.skip(await linked.count() === 0, 'no listed call names a page the export holds on its line')
  await linked.click()
  await expect(page).toHaveURL(/\/page\/\d+$/)
})

// The view's part is that a reason opens the work's pages on that reason's route; that the shelf's count and the export's
// routes agree is the core's, pinned by its own test. The two can part for a while on a machine where the shelf was built
// from an export not yet committed, so the check counts the pages on that route as the API serves them.
test('the shelf shows every work, and a reason opens the work\'s pages on exactly that reason\'s route', async ({ page, request }) => {
  type Reason = { reason: string, count: number, route: string | null }
  type Row = { source_id: string | null, has_pages: boolean, not_passed: Reason[] }
  const shelf = await (await request.get('/api/shelf')).json() as { bases: { knowledge_base: string, why_not: string | null, works: Row[] }[] }
  const free = shelf.bases.find(base => base.knowledge_base === 'free')!
  test.skip(Boolean(free.why_not), 'no shelf built on this machine, as on a clone')
  await page.goto('/#/shelf')
  await settled(page)
  await expect(page.locator('[data-kb="free"] .shelf-rows tbody tr')).toHaveCount(free.works.length)
  await page.screenshot({ path: `${SHOTS}/shelf.png` })
  const row = free.works.find(work => work.has_pages && work.not_passed.some(reason => reason.route))
  test.skip(!row, 'no free work has a reason to open')
  const reason = row!.not_passed.find(item => item.route)!
  const pages = (await (await request.get(`/api/free/works/${row!.source_id}/pages`)).json() as { pages: { route: string }[] }).pages
  await page.locator(`[data-kb="free"] [data-work="${row!.source_id}"] a[data-reason="${reason.reason}"]`).click()
  await settled(page)
  await asTable(page)
  await expect(page.locator('tbody tr[data-page]')).toHaveCount(pages.filter(item => item.route === reason.route).length)
})

test('an automated review\'s verdict is named so, never a person\'s, and settles its page in a fold of its own (18 Nov)', async ({ page, request }) => {
  // the operator's 2.a and 3.a: "a person is always manual"; Regulation NMS 600 p. 4 holds the free base's one delegated accept
  const NMS = 'sec_regulation_nms_rule_600_2025'
  type Detail = { person: { by_a_person: boolean } | null, protected: boolean | null, listed_state: string | null }
  const detail = await (await request.get(`/api/free/works/${NMS}/pages/4`)).json() as Detail
  test.skip(!detail.person || detail.person.by_a_person, 'Regulation NMS 600 p. 4 holds no automated review today')
  await page.goto(`/#/free/sources/${NMS}/page/4`)
  await settled(page)
  const facts = page.locator('[data-part="page-facts"]')
  await expect(facts.locator('[data-label="Check"] [data-part="person-verdict"][data-by="Automated review"] [data-icon="review"]')).toBeVisible()
  await expect(facts.locator('[data-part="person-verdict"][data-by="A person"]')).toHaveCount(0)
  await expect(page.locator('[data-part="protected"]')).toHaveCount(detail.protected ? 1 : 0)
  await facts.screenshot({ path: `${SHOTS}/page_automated_review.png` })
  if (detail.listed_state !== 'decided_by_an_automated_review') return
  await page.goto('/#/issues')
  await settled(page)
  await expect(page.locator(`[data-part="reviewed"] tr[data-page="free/${NMS}/4"]`)).toHaveCount(1)
  await expect(page.locator(`[data-part="decided"] tr[data-page="free/${NMS}/4"]`)).toHaveCount(0)
})

// What the sources table gets wrong at a width, as words for a failing check: a cell whose content runs past its column, a
// word split in a fixed column, a row whose cells' ranks differ from the columns', a rank shown or hidden against the
// table's own width, a series' heading past the table, a scroll. The table's ranks (Y1.a, B1.a): rank 5 goes below 80 rem
// of the table's width, 4 below 62, 3 below 48, 2 below 34; a line that ends in an ellipsis must end inside its cell
async function sourcesFaults(page: Page): Promise<string[]> {
  return page.locator('.data-scroll').evaluate(scroll => {
    const found: string[] = []
    const table = scroll.querySelector('table.works')!
    const shown = (cell: Element) => getComputedStyle(cell).display !== 'none'
    const rankOf = (cell: Element) => Number(cell.getAttribute('data-rank') ?? 1)
    const rem = parseFloat(getComputedStyle(document.documentElement).fontSize)
    const width = scroll.getBoundingClientRect().width / rem
    const deepest = width > 80 ? 5 : width > 62 ? 4 : width > 48 ? 3 : width > 34 ? 2 : 1
    const heads = [...table.querySelectorAll('thead th')]
    for (const head of heads) {
      if (shown(head) !== (rankOf(head) <= deepest)) found.push(`"${head.textContent!.trim()}" (rank ${rankOf(head)}) ${shown(head) ? 'shown' : 'hidden'} at ${width.toFixed(1)} rem`)
    }
    const visible = heads.filter(shown)
    const ranks = visible.map(rankOf).join(' ')
    // a heading's words inside its column, and the work's column never squeezed below a readable floor (found 19 Nov: a
    // series' heading spanning more columns than a phone's table keeps squeezed it to a letter, "WorkStructure")
    for (const head of visible) {
      const range = document.createRange()
      range.selectNodeContents(head)
      const box = head.getBoundingClientRect()
      if ([...range.getClientRects()].some(rect => rect.width && rect.right > box.right + 0.5)) found.push(`the heading "${head.textContent!.trim()}" runs out`)
    }
    const work = visible[0]!.getBoundingClientRect().width / rem
    if (work < 8) found.push(`the work's column is ${work.toFixed(1)} rem wide`)
    const FIXED = ['Knowledge base', 'Pages', 'ok', 'ok unjudged', 'issue', 'blocked', 'decided by a person', 'Year', 'Format', 'Topic']
    if (scroll.scrollWidth > scroll.clientWidth) found.push(`the table scrolls ${scroll.scrollWidth - scroll.clientWidth} px sideways`)
    const right = table.getBoundingClientRect().right
    for (const row of table.querySelectorAll('tbody tr')) {
      const name = row.getAttribute('data-work') ?? row.getAttribute('data-series')
      if (row.lastElementChild!.getBoundingClientRect().right > right + 0.5) found.push(`${name}: the row runs past the table`)
      const cells = [...row.children].filter(shown)
      if (cells.map(rankOf).join(' ') !== ranks) found.push(`${name}: its cells' ranks ${cells.map(rankOf).join(' ')} against the columns' ${ranks}`)
      cells.forEach((cell, column) => {
        const box = cell.getBoundingClientRect()
        const inner = box.right - parseFloat(getComputedStyle(cell).paddingRight)
        const clipped = (node: Node) => {
          for (let at = node.parentElement; at && at !== cell; at = at.parentElement) {
            if (getComputedStyle(at).textOverflow === 'ellipsis') return at
          }
          return getComputedStyle(cell).textOverflow === 'ellipsis' ? cell : null
        }
        const walker = document.createTreeWalker(cell, NodeFilter.SHOW_TEXT)
        for (let node = walker.nextNode(); node; node = walker.nextNode()) {
          // a row's card floats over the page by design, fixed to the window, and is no part of its cell's width
          if (node.parentElement!.closest('[data-part="hover-card"]')) continue
          const line = clipped(node)
          // a line that ends in an ellipsis: the line itself inside the cell, its text cut at its end
          const rects = line ? [line.getBoundingClientRect()] : [...(() => {
            const range = document.createRange()
            range.selectNodeContents(node)
            return range.getClientRects()
          })()]
          for (const rect of rects) {
            if (rect.width && (rect.right > (line === cell ? box.right : inner) + 0.5 || rect.left < box.left - 0.5)) found.push(`${name}: "${visible[column]!.textContent!.trim()}" runs out`)
          }
          if (!FIXED.includes(visible[column]!.textContent!.trim())) continue
          for (const word of node.textContent!.matchAll(/\S+/g)) {
            const range = document.createRange()
            range.setStart(node, word.index!)
            range.setEnd(node, word.index! + word[0].length)
            if (range.getClientRects().length > 1) found.push(`${name}: "${visible[column]!.textContent!.trim()}" splits "${word[0]}"`)
          }
        }
      })
    }
    return [...new Set(found)]
  })
}

test('the sources table fits its width from a phone to 2,000 px, giving up columns by rank (18 Nov; Y1.a, B1.a)', async ({ page }) => {
  // the operator, on a 2,000 px window: the licence column was cut and the table's scroll bar lay out of sight at the
  // list's end. An invented work with the longest fields a licensed row has, so the check holds whatever the export holds
  const long = { knowledge_base: 'licensed', id: 'an_invented_work_whose_file_stem_runs_long_without_a_single_space_in_it',
    title: 'An Invented Work With a Title Long Enough to Wrap Over Two or Three Lines of Its Column',
    authors: 'First Author, Second Author, Third Author, Fourth Author', publisher: 'An Invented Publishing House of Some Length',
    year: 2001, edition: '12th', licence: 'private copy (licensed)', format: 'epub', shelf: 'trading_finance',
    notes: 'stand-in file; re-typeset copy; printed pages differ', readings: null, sections: null, chunks: null,
    structure_why_not: null, not_read: 'not read page by page' }
  // and a work of many authors whose states have the longest words a state has (the operator's second finding, 18 Nov:
  // cells ran into their neighbours, "trading_financ|e", "5th editio|n")
  const crowded = { ...long, id: 'another_invented_work', title: 'Another Invented Work', edition: '5th', format: 'pdf', not_read: null,
    authors: 'Author One, Author Two, Author Three, Author Four, Author Five, Author Six, Author Seven (eds.)',
    readings: { pages: 461, states: [{ value: 'ok_unjudged', count: 14 }, { value: 'decided_by_an_automated_review', count: 3 },
      { value: 'issue', count: 9, served: 9 }], routes: [], people: [], reviews: [], categories: [] },
    // its coverage ladder (U1.a), its levels' longest words, so the meters' cell is measured too
    ladder: { unit: 'PDF pages', whole: 461, by_route: {}, held: null, not_served: null, unplaced: {}, states: [], planned: 461,
      passed: 400, built_at: null, rungs: ['text served', 'keyword search', 'semantic search', 'read', 'checked'].map((level, at) => ({
        level, means: '', count: at === 2 ? null : 461 - at * 40, of: 461, by_base: {}, pages_filter: null,
        said: at === 2 ? 'not vectorised yet (#8)' : `${461 - at * 40} of 461 PDF pages` })) } }
  // and two parts of an invented series, its heading open, so a heading and the rows beneath it are measured too
  const part = (number: number) => ({ ...long, id: `an_invented_course_${number}`, title: `Lecture ${number}`, edition: null,
    series: { id: 'an_invented_course', title: 'An Invented Course', part: number, of: 2 } })
  await page.route('**/api/works', async route => {
    const response = await route.fetch()
    await route.fulfill({ response, json: [...await response.json() as object[], long, crowded, part(1), part(2)] })
  })
  await page.goto('/#/sources')
  await settled(page)
  await page.locator('tr.series-head[data-series="series:an_invented_course"] .series-toggle').click()
  const shownAt: Record<number, string[]> = {}
  for (const width of [390, 600, 900, 1100, 1280, 2000]) {
    await page.setViewportSize({ width, height: 900 })
    await page.mouse.move(0, 0)
    expect(await sourcesFaults(page), `the table at ${width} px`).toEqual([])
    // trimmed: a heading with a hint's mark beside its word ends in the space before it
    shownAt[width] = (await page.locator('table.works thead th:visible').allTextContents()).map(heading => heading.trim())
  }
  // the ranks as a reader sees them: at a phone's width the work and its coverage (U1.a), every column on a wide window
  expect(shownAt[390]).toEqual(['Work', 'Coverage'])
  expect(shownAt[2000]).toEqual(['Work', 'Knowledge base', 'Coverage', 'Authors', 'Year', 'Format', 'Topic'])
  await page.screenshot({ path: `${SHOTS}/sources_fit.png` })
  await page.setViewportSize({ width: 390, height: 900 })
  await page.screenshot({ path: `${SHOTS}/sources_fit_phone.png` })
})

// How many lines a cell's content takes: its text's boxes grouped by their top, a glyph a pixel or two off its line's text
// counted with it
function linesOf(cell: Element): number {
  const range = document.createRange()
  range.selectNodeContents(cell)
  const tops = [...range.getClientRects()].filter(rect => rect.width && rect.height).map(rect => rect.top).sort((a, b) => a - b)
  return tops.length ? 1 + tops.slice(1).filter((top, at) => top - tops[at]! > 6).length : 0
}

// The operator, 5 Dec, on the sources list ("mal so – mal so"; "hier total viel, woanders total schlank"): the knowledge base,
// its language and the year each on one line in every row, an edition short in the year's cell and cut with an ellipsis where
// it is long, whole in the row's card; so every row of a one-line title stands as high as the next. Two invented licensed rows
// join the free ones: one with a long edition, one with an ordinal
test('every row of a one-line title stands as high as the next, its knowledge base and its year on one line (5 Dec)', async ({ page }) => {
  const LONG = 'version of Oct 22, 2026 onwards'
  const invented = (id: string, extra: object) => ({ knowledge_base: 'licensed', id, title: `An Invented ${id}`, authors: 'A. Author',
    year: 2026, format: 'pdf', shelf: 'trading_finance', language: 'en', structure: 'not read page by page', not_read: 'not read page by page',
    readings: null, cover: null, ...extra })
  await page.route('**/api/works', async route => {
    const response = await route.fetch()
    await route.fulfill({ response, json: [...await response.json() as object[],
      invented('rule', { edition: LONG, edition_short: LONG, edition_said: LONG }),
      invented('book', { year: 2001, edition: '3rd', edition_short: '3rd ed.', edition_said: '3rd edition' })] })
  })
  await page.goto('/#/sources')
  await settled(page)
  await page.addScriptTag({ content: linesOf.toString() })
  // the rows whose work stands on its title and its id alone, their cells' lines and their heights
  const shape = () => page.locator('table.works').evaluate(table => {
    const plain = [...table.querySelectorAll('tbody tr[data-work]')].filter(row =>
      [...row.querySelector('.work-card')!.children].every(part => part.matches('.work-title, .work-id, .work-summary, .hover-card')))
    return {
      head: linesOf(table.querySelector('th.kb-head')!),
      kb: [...new Set(plain.map(row => linesOf(row.querySelector('.kb-cell')!)))],
      // an empty year is no line at all
      year: [...new Set(plain.map(row => linesOf(row.querySelector('.year-cell')!)))].filter(lines => lines > 0),
      // one height within two pixels: the coverage's meters stand 0.72 px taller than a title and its id, a row's rule a
      // pixel more or less (measured 5 Dec); five lines against one, as the edition stood, is what this holds out
      even: (heights => Math.max(...heights) - Math.min(...heights) <= 2)(plain.map(row =>
        row.getBoundingClientRect().height - parseFloat(getComputedStyle(row.firstElementChild!).borderTopWidth))),
      bases: [...new Set(plain.map(row => row.getAttribute('data-kb')))].sort(),
    }
  })
  for (const width of [1600, 2000]) {
    await page.setViewportSize({ width, height: 900 })
    await page.mouse.move(0, 0)
    expect(await shape(), `at ${width} px`).toEqual({ head: 1, kb: [1], year: [1], even: true, bases: ['free', 'licensed'] })
    // each work's one line under its title (10.a) on one line, cut with an ellipsis where the column is narrower
    const summaries = await page.locator('table.works tbody .work-summary').evaluateAll(all => all.map(line => `${linesOf(line)} ${getComputedStyle(line).textOverflow}`))
    expect(summaries.length, `at ${width} px`).toBeGreaterThan(3)
    expect(new Set(summaries), `at ${width} px`).toEqual(new Set(['1 ellipsis']))
  }
  // the long edition cut in its cell, whole in the row's card; an ordinal short, "3rd ed."
  const rule = page.locator('tr[data-work="rule"]')
  expect(await rule.locator('.year-cell').evaluate(cell => cell.scrollWidth > cell.clientWidth)).toBe(true)
  await expect(page.locator('tr[data-work="book"] .year-cell')).toHaveText('2001 · 3rd ed.')
  await rule.locator('.work-title').hover()
  await expect(rule.locator('[data-part="hover-card"] [data-row="edition"] .card-value')).toHaveText(LONG)
  await page.mouse.move(0, 0)
  // a work's one line whole in its row's card (10.a), as the row holds it before the column cuts it
  const lined = page.locator('table.works tbody tr[data-work]:has(.work-summary)').first()
  const whole = await lined.locator('.work-summary').textContent()
  await lined.locator('.work-title').hover()
  await expect(lined.locator('[data-part="hover-card"] [data-row="summary"] .card-value')).toHaveText(whole!)
  await page.mouse.move(0, 0)
  // and the check sees a cell that wraps where it does, and the row it makes taller: the year's let free to break
  await page.addStyleTag({ content: '.works td.year-cell { white-space: normal !important; }' })
  expect(await shape()).toMatchObject({ even: false })
  expect((await shape()).year).not.toEqual([1])
})

// 89.a and 6.a (the operator, 5 Dec): each row starts with its work's cover, a box of one size from the first frame, so a cover
// arriving moves nothing, large under the pointer; under each title a hairline as long as its share of the largest work shown.
// The free covers are pictures of free works, so this check's screenshot holds nothing of the private collection
test('each work starts with its cover, which moves nothing as it arrives, and a hairline of its extent (89.a, 6.a)', async ({ page, request }) => {
  await page.setViewportSize({ width: 1600, height: 900 })
  // the covers held back a moment, so the table is measured before them and again after
  let release!: () => void
  const held = new Promise<void>(resolve => { release = resolve })
  await page.route('**/api/*/works/*/cover', async route => {
    await held
    await route.continue()
  })
  await page.goto('/#/sources')
  await settled(page)
  const rows = () => page.locator('table.works tbody').evaluate(body => [...body.querySelectorAll('tr')]
    .map(row => [...row.children].map(cell => { const box = cell.getBoundingClientRect(); return `${box.x.toFixed(1)},${box.y.toFixed(1)},${box.width.toFixed(1)},${box.height.toFixed(1)}` }).join(' ')))
  const before = await rows()
  release()
  const thumbs = page.locator('[data-part="cover"]')
  const shownThumbs = await thumbs.evaluateAll(all => all.filter(image => image.getBoundingClientRect().top < innerHeight).length)
  expect(shownThumbs).toBeGreaterThan(3)
  await expect.poll(() => thumbs.evaluateAll(all => all.filter(image => image.getBoundingClientRect().top < innerHeight)
    .every(image => (image as HTMLImageElement).complete && (image as HTMLImageElement).naturalWidth > 0))).toBe(true)
  expect(await rows(), 'a cover moved the table as it arrived').toEqual(before)
  // a cover and a placeholder in one box, as tall as the title and the id beneath it; both kinds stand in the list
  const boxes = await page.locator('table.works').evaluate(table => [...table.querySelectorAll('[data-part="cover"], [data-part="cover-placeholder"]')]
    .map(box => `${box.getAttribute('data-part')} ${Math.round(box.getBoundingClientRect().width)}x${Math.round(box.getBoundingClientRect().height)}`))
  expect(new Set(boxes.map(box => box.split(' ')[0]))).toEqual(new Set(['cover', 'cover-placeholder']))
  expect(new Set(boxes.map(box => box.split(' ')[1])).size).toBe(1)
  // a placeholder is a tile with its format's glyph and the title's first letters, and the pointer on it opens nothing
  const placeholder = page.locator('[data-part="cover-placeholder"]').first()
  await expect(placeholder.locator('svg')).toHaveCount(1)
  await expect(placeholder.locator('.placeholder-letters')).toHaveText(/^\S{1,2}$/)
  await placeholder.hover()
  await page.waitForTimeout(1000)
  await expect(page.locator('[data-part="hover-card"]')).toHaveCount(0)
  // large under the pointer, in a card wholly in the window
  await thumbs.first().hover()
  const large = page.locator('[data-part="hover-card"] [data-part="cover-large"]')
  await expect.poll(() => large.evaluate(image => (image as HTMLImageElement).naturalWidth)).toBeGreaterThan(300)
  await expect(page.locator('[data-part="hover-card"]')).toBeInViewport({ ratio: 1 })
  await page.screenshot({ path: `${SHOTS}/sources_covers.png` })
  await page.mouse.move(0, 0)
  // each hairline as long as the API's share, in the quiet role, never a status colour
  const works = await (await request.get('/api/works')).json() as { id: string, extent: { share: number } | null }[]
  const drawn = await page.locator('table.works tbody tr[data-work] .work-cell.measured .work-title').evaluateAll(titles => titles.map(title => ({
    id: title.closest('tr')!.getAttribute('data-work'), size: getComputedStyle(title).backgroundSize, colour: getComputedStyle(title).backgroundImage })))
  expect(drawn.length).toBeGreaterThan(3)
  for (const line of drawn) {
    const share = works.find(work => work.id === line.id)!.extent!.share
    expect(parseFloat(line.size), line.id!).toBeCloseTo(share * 100, 1)
    expect(line.size).toMatch(/ 2px$/)
  }
  const quiet = await page.evaluate(() => {
    const probe = document.createElement('span')
    probe.style.color = 'var(--color-text-secondary)'
    document.body.append(probe)
    const colour = getComputedStyle(probe).color
    probe.remove()
    return colour
  })
  expect(drawn.every(line => line.colour.includes(quiet))).toBe(true)
})

// 1.a (the operator, 5 Dec: "a clear message, in colour, that does not shift the design"): while the private index is
// rebuilt, a banner over the header's free middle, its glyph, its words and the warning role; no box of the header or the
// view moves as it comes or goes, and it leaves by itself when the run ends. The state is invented, the clock run ahead
test('a banner says the private index is being rebuilt, in the warning role, and moves nothing as it comes and goes (1.a)', async ({ page }) => {
  let state: object | null = null
  await page.route('**/api/index-rebuild', route => route.fulfill({ json: state }))
  await page.clock.install()
  await page.goto('/#/sources')
  await settled(page)
  // every box of the header and the view but the banner's own, from the window's corner
  const boxes = () => page.evaluate(() => [...document.querySelectorAll('header *, main *')].filter(element => !element.closest('.rebuild-banner'))
    .map(element => { const box = element.getBoundingClientRect(); return [box.x, box.y, box.width, box.height].map(value => value.toFixed(1)).join(',') }))
  const without = await boxes()
  const banner = page.locator('[data-part="index-rebuild"]')
  await expect(banner).toHaveCount(0)
  state = { since: new Date(Date.now() - 5 * 60_000).toISOString(), works: ['an-invented-work', 'another-invented-work'], works_said: '2 works' }
  await page.clock.fastForward(30_000)
  await expect(banner).toBeVisible()
  await expect(banner).toHaveText(/^private index being rebuilt · since .+ · 2 works$/)
  // the warning role, on the strip's words and its edge, a glyph beside them; inside the header's own height
  const drawn = await banner.evaluate(strip => {
    const probe = document.createElement('span')
    probe.style.color = 'var(--color-warning)'
    document.body.append(probe)
    const warning = getComputedStyle(probe).color
    probe.remove()
    const header = document.querySelector('header')!.getBoundingClientRect()
    const box = strip.getBoundingClientRect()
    return { colour: getComputedStyle(strip).color === warning, edge: getComputedStyle(strip).borderTopColor === warning,
      glyph: Boolean(strip.querySelector('svg')), inHeader: box.top >= header.top && box.bottom <= header.bottom }
  })
  expect(drawn).toEqual({ colour: true, edge: true, glyph: true, inHeader: true })
  expect(await boxes(), 'a box moved as the banner came').toEqual(without)
  await page.locator('header').screenshot({ path: `${SHOTS}/index_rebuild.png` })
  // the run ends: the next ask finds none, the banner leaves by itself, and nothing moved
  state = null
  await page.clock.fastForward(30_000)
  await expect(banner).toHaveCount(0)
  expect(await boxes()).toEqual(without)
  // and the check sees a banner that takes room where it does: set back into the header's row
  await page.addStyleTag({ content: '.rebuild-banner.hover-card-host { position: static !important; transform: none !important; }' })
  state = { since: new Date().toISOString(), works: ['an-invented-work'], works_said: '1 work' }
  await page.clock.fastForward(30_000)
  await expect(banner).toBeVisible()
  expect(await boxes()).not.toEqual(without)
})

// Y1.a (the operator, 19 Nov): the sources list narrowed by the facet bar, a series' parts under one heading, and a reload
// (F5) that brings the reader back to the bar and the place they left. Three invented licensed parts of an invented series
// join the served list, beside the free catalog's own series (22 Nov)
test('the sources bar narrows without moving, groups a series, and a reload brings the reader back (Y1.a)', async ({ page }) => {
  const part = (number: number) => ({ knowledge_base: 'licensed', id: `an_invented_course_${number}`, title: `Lecture ${number}`,
    authors: 'A. Lecturer', year: 2010 + number, format: 'pdf', shelf: 'trading_finance', structure: 'not read page by page',
    not_read: 'not read page by page', readings: null, series: { id: 'an_invented_course', title: 'An Invented Course', part: number, of: 3 } })
  await page.route('**/api/works', async route => {
    const response = await route.fetch()
    await route.fulfill({ response, json: [...await response.json() as object[], part(2), part(1), part(3)] })
  })
  await page.goto('/#/sources')
  await settled(page)

  // the series: one closed heading with its title and its count, its parts in their order once opened
  const head = page.locator('tr.series-head[data-series="series:an_invented_course"]')
  await expect(head.locator('.series-title')).toHaveText('An Invented Course')
  await expect(head.locator('.series-count')).toHaveText('3 works')
  await expect(page.locator('tr.in-series')).toHaveCount(0)
  const toggle = head.locator('.series-toggle')
  const shut = await toggle.boundingBox()
  await toggle.click()
  await expect(page.locator('tr.in-series')).toHaveCount(3)
  expect(await page.locator('tr.in-series').evaluateAll(rows => rows.map(row => row.getAttribute('data-work'))))
    .toEqual(['an_invented_course_1', 'an_invented_course_2', 'an_invented_course_3'])
  // its toggle stays under the pointer, open or closed
  expect(await toggle.boundingBox()).toEqual(shut)
  // every work stands as a row once the free catalog's own series are open too, the bar's count over all of them; back at the
  // top, where the bar is measured from, since opening the last heading scrolled it into view
  await openSeries(page)
  await page.evaluate(() => window.scrollTo(0, 0))
  const all = await page.locator('tbody tr[data-work]').count()
  await expect(page.locator('.facet-count-label')).toHaveText(`${all} of ${all}`)

  // a facet's panel in the one size, the knowledge base with its glyph; picking a value moves no chip of the bar
  const chips = page.locator('.facet-bar .facet-trigger')
  const before = await chips.evaluateAll(nodes => nodes.map(node => node.getBoundingClientRect().toJSON() as DOMRect))
  await page.locator('.facet-trigger[data-facet="kb"]').click()
  const licensed = page.locator('.facet-option[data-value="licensed"]')
  await expect(licensed.locator('[data-icon="kb-licensed"]')).toBeVisible()
  expect(await sizesOffScale(page)).toEqual([])
  await page.screenshot({ path: `${SHOTS}/sources_bar.png` })
  await licensed.click()
  await expect(page.locator('tbody tr[data-work]')).toHaveCount(3)
  await expect(page.locator('.facet-count-label')).toHaveText(`3 of ${all}`)
  expect(await chips.evaluateAll(nodes => nodes.map(node => node.getBoundingClientRect().toJSON() as DOMRect))).toEqual(before)
  await licensed.click()
  await page.keyboard.press('Escape')
  await expect(page.locator('tbody tr[data-work]')).toHaveCount(all)

  // F5: the reader scrolled down; a reload draws the works and brings them back there, the series still open
  // (a place well down the page, wherever its end is: the rows grow shorter as the list does, B3.a)
  await page.setViewportSize({ width: 1400, height: 600 })
  const place = await page.evaluate(() => Math.floor((document.documentElement.scrollHeight - window.innerHeight) * 0.8))
  expect(place, 'a page long enough to scroll').toBeGreaterThan(200)
  await page.evaluate(top => window.scrollTo(0, top), place)
  await expect.poll(() => page.evaluate(() => JSON.parse(sessionStorage.getItem('scroll.v1') ?? '{}')['/sources'])).toBe(place)
  await page.reload()
  await settled(page)
  await expect.poll(() => page.evaluate(() => window.scrollY)).toBe(place)
  // the invented series still open, its three parts beneath its heading
  await expect(page.locator('tr.in-series[data-work^="an_invented_course_"]')).toHaveCount(3)
  // and the check can tell: a tab that kept no place opens at the top
  await page.evaluate(() => sessionStorage.removeItem('scroll.v1'))
  await page.reload()
  await settled(page)
  expect(await page.evaluate(() => window.scrollY)).toBe(0)

  // the bar too: a pick, a search and a sort survive a reload
  await page.locator('.facet-trigger[data-facet="kb"]').click()
  await licensed.click()
  await page.keyboard.press('Escape')
  await page.locator('.facet-search-toggle').click()
  await page.locator('.facet-search').fill('lecture 2')
  await page.reload()
  await settled(page)
  await expect(page.locator('tbody tr[data-work]')).toHaveCount(1)
  await expect(page.locator('.facet-search')).toHaveValue('lecture 2')
  await expect(page.locator('.facet-trigger[data-facet="kb"] .facet-badge')).toHaveText('1')
  await page.screenshot({ path: `${SHOTS}/sources_bar_reloaded.png` })
})

test('a hover card stands wholly inside the window: beneath its host, above it at the foot, within the sides (20 Nov)', async ({ page }) => {
  // the operator: "denk auch daran dass tooltips immer im Bild sein müssen"; seen on a row near the window's foot
  type Box = { x: number, y: number, width: number, height: number }
  const within = (box: Box, width: number, height: number) => box.x >= 0 && box.y >= 0 && box.x + box.width <= width + 0.5
    && box.y + box.height <= height + 0.5
  await page.setViewportSize({ width: 1280, height: 900 })
  await page.goto('/#/sources')
  await settled(page)
  const cells = page.locator('tr[data-work] [data-cell="coverage"] .ladder-card')
  // the last row whose coverage cell stands wholly in the window: its card opens above it, inside the window
  const tops = await cells.evaluateAll(hosts => hosts.map(host => host.getBoundingClientRect().bottom))
  const last = tops.filter(bottom => bottom <= 900).length - 1
  expect(last, 'no coverage cell near the window\'s foot to try').toBeGreaterThan(3)
  const footHost = cells.nth(last)
  await footHost.hover()
  const footCard = page.locator('tr[data-work] [data-cell="coverage"] [data-part="hover-card"]')
  await expect(footCard).toBeVisible()
  const footBox = (await footCard.boundingBox())!
  const footHostBox = (await footHost.boundingBox())!
  expect(within(footBox, 1280, 900), `the card at the window's foot runs out of it: ${JSON.stringify(footBox)}`).toBe(true)
  expect(footBox.y + footBox.height, 'the card at the window\'s foot does not open above its host').toBeLessThanOrEqual(footHostBox.y)
  await page.screenshot({ path: `${SHOTS}/card_at_the_foot.png` })
  // the first row's opens beneath it
  await page.mouse.move(1, 1)
  await expect(footCard).toHaveCount(0)
  await cells.first().hover()
  await expect(footCard).toBeVisible()
  const firstBox = (await footCard.boundingBox())!
  expect(firstBox.y, 'the first row\'s card does not open beneath it').toBeGreaterThanOrEqual((await cells.first().boundingBox())!.y
    + (await cells.first().boundingBox())!.height)
  expect(within(firstBox, 1280, 900)).toBe(true)
  // placed again while it stands open: the page scrolled under a card the keyboard opened, it keeps to its host, inside
  await page.mouse.move(1, 1)
  await cells.nth(2).focus()
  await expect(footCard).toBeVisible()
  const before = (await footCard.boundingBox())!.y - (await cells.nth(2).boundingBox())!.y
  await page.evaluate(() => window.scrollBy(0, 60))
  await expect.poll(async () => Math.round((await footCard.boundingBox())!.y - (await cells.nth(2).boundingBox())!.y),
    { message: 'the card stayed where it was while its host scrolled' }).toBe(Math.round(before))
  // on a phone the card keeps within the window's sides
  await page.setViewportSize({ width: 390, height: 900 })
  await page.goto('/#/sources')
  await settled(page)
  await page.mouse.move(1, 1)
  await cells.nth(1).focus()
  await expect(footCard).toBeVisible()
  const narrow = (await footCard.boundingBox())!
  expect(within(narrow, 390, 900), `the card runs past the phone's sides: ${JSON.stringify(narrow)}`).toBe(true)
  // where it fits neither above nor beneath, it takes the side with more room, as tall as that room, and scrolls inside, the
  // pointer reaching it there: the one card that does not let the pointer through
  await page.setViewportSize({ width: 1280, height: 260 })
  await page.goto('/#/sources')
  await settled(page)
  await page.locator('tr[data-work]').first().scrollIntoViewIfNeeded()
  const host = cells.first()
  await host.hover()
  await expect(footCard).toBeVisible()
  const short = (await footCard.boundingBox())!
  expect(within(short, 1280, 260), `the card runs out of a short window: ${JSON.stringify(short)}`).toBe(true)
  const scrolls = await footCard.evaluate(card => ({ over: card.scrollHeight > card.clientHeight,
    pointer: getComputedStyle(card).pointerEvents }))
  expect(scrolls, 'a card taller than the room on either side neither scrolls nor takes the pointer').toEqual({ over: true, pointer: 'auto' })
  await page.mouse.move(short.x + short.width / 2, short.y + short.height / 2, { steps: 4 })
  await page.mouse.wheel(0, 80)
  await expect.poll(() => footCard.evaluate(card => card.scrollTop), { message: 'the pointer cannot scroll the card' }).toBeGreaterThan(0)
  await expect(footCard).toBeVisible()
})

test('a work stands once over its editions, its kept edition opens in neutral words, a possible edition calls for a look (E1.a)', async ({ page }) => {
  // invented throughout (251.a): the private collection's families exist only in its local data; the free base has none, so the
  // API's answers are given, the fold itself held by the API's tests
  const levels = ['text served', 'keyword search', 'semantic search', 'read', 'checked']
  const rung = (level: string, count: number | null, said: string) => ({ level, number: levels.indexOf(level) + 1, means: '', count, of: 40,
    share: count === null ? null : Math.round(100 * count / 40), said, by_base: {}, pages_filter: null, warn: false })
  const ladder = (rungs: object[]) => ({ unit: 'PDF pages', whole: 40, by_route: {}, held: null, not_served: null, unplaced: {}, states: [],
    planned: 40, passed: 40, built_at: null, rungs })
  const editions = (current: string | null) => ({ title: 'An Invented Book', serves: 'an_invented_second', chosen: '2026-11-02',
    why: 'an invented reason', said: '2 editions · serves the 2nd edition, 2001', current,
    editions: [{ key: 'an_invented_second', label: '2nd edition, 2001', named: '2nd edition, 2001', format: 'pdf', served: true,
      view: 'pages', id: 'an_invented_second' },
    { key: 'an_invented_third', label: '3rd edition, 2009', named: '3rd edition, 2009', format: 'pdf', served: false,
      view: 'pages', id: 'an_invented_third' }] })
  const work = (id: string, extra: object) => ({ knowledge_base: 'licensed', id, title: 'An Invented Book', authors: null, publisher: null,
    year: 2001, licence: null, format: 'pdf', shelf: null, readings: null, page_list: true,
    ladder: ladder([rung('text served', 40, '40 of 40 PDF pages'), rung('keyword search', 40, '40 of 40 PDF pages'),
      rung('semantic search', 40, '90 chunks over 40 of 40 PDF pages'), rung('read', 0, 'none of 40 PDF pages read yet'),
      rung('checked', 0, '0 of 40 PDF pages checked by the judge or a review')]), ...extra })
  await page.route('**/api/works', async route => {
    const response = await route.fetch()
    await route.fulfill({ response, json: [...await response.json() as object[],
      work('an_invented_second', { editions: editions(null) }),
      work('an_invented_lookalike', { title: 'An Invented Book, Revisited',
        possible_edition: 'possible edition of An Invented Book: not linked; the operator decides' })] })
  })
  // the kept edition's own record: its ladder in neutral words, as the API gives a kept edition's
  await page.route('**/api/licensed/works/an_invented_third/pages', route => route.fulfill({ json: {
    knowledge_base: 'licensed', source_id: 'an_invented_third', title: 'An Invented Book', summary: null, routes: [], route_levels: [],
    outline: null, outside_outline: null, pages: [], coverage: null, editions: editions('an_invented_third'),
    ladder: ladder([rung('text served', 0, 'kept: the 2nd edition, 2001 is served; opens by its own key'),
      rung('keyword search', 0, 'kept: not searched'), rung('semantic search', null, 'held back: never embedded'),
      rung('read', 0, 'none of 40 PDF pages read yet'), rung('checked', 0, '0 of 40 PDF pages checked by the judge or a review')]) } }))
  await page.setViewportSize({ width: 1280, height: 900 })
  await page.goto('/#/sources')
  await settled(page)
  // one row for the work, its editions beneath its id, the kept one a link to its record; no row of the kept edition
  const row = page.locator('tr[data-work="an_invented_second"]')
  await expect(row.locator('[data-part="editions"]')).toHaveText('2 editions · serves the 2nd edition, 2001 · 3rd edition, 2009 kept')
  await expect(page.locator('tr[data-work="an_invented_third"]')).toHaveCount(0)
  // a possible edition: a call to look, in the warning role, never only in colour
  const possible = page.locator('tr[data-work="an_invented_lookalike"] [data-part="possible-edition"]')
  await expect(possible).toHaveText('possible edition of An Invented Book: not linked; the operator decides')
  await expect(possible.locator('svg')).toHaveCount(1)
  const warning = await page.evaluate(() => {
    const probe = document.createElement('span')
    probe.style.color = getComputedStyle(document.documentElement).getPropertyValue('--color-warning').trim()
    document.body.append(probe)
    const said = getComputedStyle(probe).color
    probe.remove()
    return said
  })
  expect(await possible.evaluate(element => getComputedStyle(element).color), 'the possible edition not in the warning role').toBe(warning)
  await page.screenshot({ path: `${SHOTS}/sources_editions.png` })
  // the kept edition's record: its edition bar, its own part marked, the served one a link; the trail names the edition; its
  // ladder in neutral words, no meter in the warning role
  await row.locator('a.kept-edition').click()
  await expect(page).toHaveURL(/#\/licensed\/sources\/an_invented_third$/)
  await settled(page)
  const bar = page.locator('[data-part="edition-bar"]')
  await expect(bar.locator('.edition')).toHaveText(['● 2nd edition, 2001 · served', '○ 3rd edition, 2009 · kept'])
  await expect(bar.locator('.edition.current')).toHaveAttribute('aria-current', 'page')
  await expect(page.locator('[data-part="trail"]')).toHaveText('Sources › An Invented Book › 3rd edition, 2009')
  const coverage = page.locator('[data-part="coverage-ladder"]')
  await expect(coverage.locator('[data-said="text served"]')).toHaveText('kept: the 2nd edition, 2001 is served; opens by its own key')
  await expect(coverage.locator('[data-said="keyword search"]')).toHaveText('kept: not searched')
  await expect(coverage.locator('.ladder-bar[data-look="warning"]')).toHaveCount(0)
  await page.screenshot({ path: `${SHOTS}/kept_edition.png` })
  await expect(bar.locator('a.edition')).toHaveAttribute('href', '#/licensed/sources/an_invented_second')
})

test('a page\'s coverage folds to one line kept over a reload, and "as served" shows the page chunk first, nothing never quoted (21 Nov)', async ({ page, request }) => {
  // the operator's example: free finance p. 469, a formula and its description
  const FINANCE_PAGE = `/api/free/works/${FINANCE}/pages/469`
  type Block = { id: string, block_class: string, served: string | null }
  const detail = await (await request.get(FINANCE_PAGE)).json() as { reading: { blocks: Block[] } | null, ladder: { served_by: string | null } | null }
  test.skip(!detail.reading || Boolean(detail.ladder?.served_by), 'finance p. 469 no longer serves its reading')
  const formula = detail.reading!.blocks.find(block => block.block_class === 'formula' && block.served)
  const description = detail.reading!.blocks.find(block => block.block_class === 'description')
  test.skip(!formula || !description, 'finance p. 469 no longer holds a formula and its description')
  await page.setViewportSize({ width: 1280, height: 900 })
  await page.goto(`/#/free/sources/${FINANCE}/page/469`)
  await settled(page)
  // folded to one line by default: five marks and the levels' words; opened, a reload keeps it open
  const fold = page.locator('[data-part="page-ladder-fold"]')
  await expect(fold).not.toHaveAttribute('open', '')
  await expect(fold.locator('.line-mark')).toHaveCount(5)
  await expect(fold.locator('.line-words')).toContainText('its reading')
  await fold.locator('> summary').click()
  await expect(fold).toHaveAttribute('open', '')
  // `toggle`, which stores the choice, fires as a task of its own: the reload waits for the store, as the details' check does
  await expect.poll(() => page.evaluate(() => localStorage.getItem('settings.v1') ?? '')).toContain('"page.coverage":true')
  await page.reload()
  await settled(page)
  await expect(page.locator('[data-part="page-ladder-fold"]')).toHaveAttribute('open', '')
  // as served, chunk first: the page as its chunks, each a group with its head in the API's words; the description never
  // quoted nowhere; the formula in the LaTeX the search quotes
  type Chunks = { head_said: string | null, said: string | null, groups: { letter: string, head: string[], blocks: { block: string }[] }[] }
  const chunks = await (await request.get(`${FINANCE_PAGE}/chunks`)).json() as Chunks
  await page.locator('[data-part="as-served"]').click()
  await expect(page.locator('[data-part="chunk-groups"]')).toBeVisible()
  await expect(page.locator('ol.blocks')).toHaveCount(0)
  await expect(page.locator('[data-part="chunks-said"]')).toContainText((chunks.head_said ?? chunks.said)!)
  await expect(page.locator(`[data-part="chunk-groups"] [data-block="${description!.id}"]`)).toHaveCount(0)
  await expect(page.locator(`[data-block="${formula!.id}"] [data-part="served-form"]`).first()).toContainText('\\[')
  if (chunks.groups.length) {
    await expect(page.locator('[data-part="chunk-head"]')).toHaveText(chunks.groups.map(group => `chunk ${group.letter} · ${group.head.join(' · ')}`))
    expect(await page.locator('.chunk-group').first().evaluate(element => getComputedStyle(element).borderTopStyle)).toBe('dashed')
  }
  await page.screenshot({ path: `${SHOTS}/page_as_served.png` })
  // and the check sees a never-quoted block where one stands: an answer that put the description into a chunk, a moment
  await page.route(`**${FINANCE_PAGE}/chunks`, route => route.fulfill({ json: { ...chunks, outside: [], groups: [{ letter: 'A', id: 'x',
    characters: 1, pages: 'p. 469', shares: 0, head: ['1 character'], blocks: [{ block: description!.id, block_class: 'description', part: false,
      runs: [{ text: 'never quoted', shared: false }] }] }] } }))
  await page.reload()
  await settled(page)
  await page.locator('[data-part="as-served"]').click()
  await expect(page.locator(`[data-part="chunk-groups"] [data-block="${description!.id}"]`)).toHaveCount(1)
  // the page's image untouched: no veil and no box beyond the hover outline
  await expect(page.locator('.original .block-box.served, .original .veil')).toHaveCount(0)
})
