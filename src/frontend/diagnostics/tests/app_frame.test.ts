import { describe, it, expect, afterEach, beforeEach, vi } from 'vitest'
import { enableAutoUnmount, flushPromises, mount } from '@vue/test-utils'
import { createPinia, setActivePinia } from 'pinia'
import { defineComponent, h, ref } from 'vue'
import { ApiError } from '@/api/api_error'
import { getAppInfo, getIndexRebuild } from '@/api/api_client'
import App from '@/App.vue'
import { router } from '@/router'
import { useFrameStore } from '@/stores/frame_store'
import { useViewName } from '@/view_name'

vi.mock('@/api/api_client', async importOriginal => ({
  ...await importOriginal<typeof import('@/api/api_client')>(),
  getAppInfo: vi.fn(),
  getIndexRebuild: vi.fn(),
}))

enableAutoUnmount(afterEach)

// the views themselves are not what is tested here, and each would ask the API for its own data
function mountFrame() {
  const pinia = createPinia()
  setActivePinia(pinia)
  return mount(App, { attachTo: document.body, global: { plugins: [pinia, router], stubs: { RouterView: true } } })
}

describe('the frame (decision 149.c, the operator 2026-11-10)', () => {
  beforeEach(async () => {
    vi.mocked(getAppInfo).mockReset()
    vi.mocked(getAppInfo).mockResolvedValue({ title: 'Capstone', subtitle: 'diagnostics' })
    vi.mocked(getIndexRebuild).mockReset()
    vi.mocked(getIndexRebuild).mockResolvedValue(null)
    await router.push('/sources')
  })

  it('stands a banner over the header while the private index is rebuilt, and drops it when the run ends (1.a)', async () => {
    // only the half-minute ask is faked: the promises the test waits on keep their own timers
    vi.useFakeTimers({ toFake: ['setInterval', 'clearInterval'] })
    vi.mocked(getIndexRebuild).mockResolvedValue({ since: '2026-12-05T16:20:00+00:00', works: ['an-invented-work', 'another-invented-work'],
      works_said: '2 works' })
    const frame = mountFrame()
    await flushPromises()
    const banner = frame.find('.frame-row [data-part="index-rebuild"]')
    // its glyph, its words and the time as a person reads it, in the warning role's strip; a status a reader is told of
    expect([banner.attributes('role'), banner.find('svg').exists(), banner.find('time.human-time').exists()]).toEqual(['status', true, true])
    expect(banner.text()).toMatch(/^private index being rebuilt · since .+ · 2 works$/)
    // its card: since when, which works, and what may change meanwhile
    await frame.find('.rebuild-banner').trigger('focusin')
    const card = frame.find('.rebuild-banner [data-part="hover-card"]')
    expect(card.find('[data-row="works"] .card-value').text()).toBe('an-invented-work, another-invented-work')
    expect(card.find('[data-row="meanwhile"] .card-value').text()).toBe('chunks and search results may change until it is done')
    // the run ends: the next ask finds none, and the banner leaves by itself
    vi.mocked(getIndexRebuild).mockResolvedValue(null)
    await vi.advanceTimersByTimeAsync(30_000)
    await flushPromises()
    expect(frame.find('[data-part="index-rebuild"]').exists()).toBe(false)
    expect(vi.mocked(getIndexRebuild)).toHaveBeenCalledTimes(2)
    vi.useRealTimers()
  })

  it('takes its name from the API, and names the view on show in the header and the tab', async () => {
    const frame = mountFrame()
    await flushPromises()
    expect(frame.find('.frame-title').text()).toBe('Capstone diagnostics')
    expect(frame.find('.frame-subtitle').text()).toBe('diagnostics')
    expect(frame.find('.frame-overview').text()).toBe('Overview')
    expect(frame.find('.frame-view').text()).toBe('Sources')
    expect(document.title).toBe('Capstone · Sources')
    // on the overview its name stands once, as the link in the header
    await router.push('/overview')
    await flushPromises()
    expect(frame.find('.frame-view').exists()).toBe(false)
    expect(document.title).toBe('Capstone · Overview')
  })

  it('says once, in the head of every view, which clock the times are on: the reader\u2019s own zone (stage D11.a)', async () => {
    const frame = mountFrame()
    await flushPromises()
    expect(frame.find('[data-part="clock"]').text()).toBe(`times in ${Intl.DateTimeFormat().resolvedOptions().timeZone}`)
  })

  it('says a name that did not load, and still names the view', async () => {
    vi.mocked(getAppInfo).mockRejectedValue(new ApiError(500, 'the config is not readable'))
    const frame = mountFrame()
    await flushPromises()
    expect(frame.find('.frame-title').exists()).toBe(false)
    expect(frame.text()).toContain('name not loaded')
    expect(frame.find('[title="500: the config is not readable"]').exists()).toBe(true)
    expect(frame.find('.frame-view').text()).toBe('Sources')
  })

  it('opens a menu of every other view in four groups, and closes it on a choice', async () => {
    const frame = mountFrame()
    await flushPromises()
    const button = frame.find('button[aria-label="Menu"]')
    expect(button.attributes('aria-expanded')).toBe('false')
    expect(frame.find('#frame-menu').exists()).toBe(false)
    await button.trigger('click')
    expect(button.attributes('aria-expanded')).toBe('true')
    const groups = frame.findAll('#frame-menu [data-group]')
    expect(groups.map(group => [group.find('h2').text(), group.findAll('a').map(link => link.text())])).toEqual([
      // the librarian's tools on one page, in place of the chat and the search (L1.a)
      ['Ask', ['Librarian']],
      ['Holding', ['Sources', 'Shelf']],
      ['Checks', ['Issues', 'Errors', 'Prompts', 'Models']],
      ['Operations', ['Runs', 'Calls']],
    ])
    expect(frame.find('#frame-menu a[href="#/issues"]').exists()).toBe(true)
    await router.push('/issues')
    await flushPromises()
    expect(frame.find('#frame-menu').exists()).toBe(false)
  })

  it('closes the menu on Escape and on a click outside it', async () => {
    const frame = mountFrame()
    await flushPromises()
    const button = frame.find('button[aria-label="Menu"]')
    await button.trigger('click')
    document.dispatchEvent(new KeyboardEvent('keydown', { key: 'Escape' }))
    await flushPromises()
    expect(frame.find('#frame-menu').exists()).toBe(false)
    expect(document.activeElement).toBe(button.element)
    await button.trigger('click')
    // a click inside the panel leaves it open; one on the view closes it
    frame.find('#frame-menu').element.dispatchEvent(new Event('pointerdown', { bubbles: true }))
    await flushPromises()
    expect(frame.find('#frame-menu').exists()).toBe(true)
    document.body.dispatchEvent(new Event('pointerdown', { bubbles: true }))
    await flushPromises()
    expect(frame.find('#frame-menu').exists()).toBe(false)
  })

  it('shows the name a view gave itself at this address, and never at the next', async () => {
    const name = ref<string | null>(null)
    const NamingView = defineComponent({ setup() { useViewName(() => name.value) }, render: () => h('p') })
    const frame = mountFrame()
    mount(NamingView, { global: { plugins: [router] } })
    await flushPromises()
    // until its data says what it is, the route's label stands
    expect(frame.find('.frame-view').text()).toBe('Sources')
    name.value = 'Finance 2e p. 5'
    await flushPromises()
    expect(frame.find('.frame-view').text()).toBe('Finance 2e p. 5')
    expect(document.title).toBe('Capstone · Finance 2e p. 5')
    // the view on its way out gives no new name, so the next view keeps its own label
    await router.push('/calls')
    await flushPromises()
    expect(useFrameStore().named).toEqual({ path: '/sources', name: 'Finance 2e p. 5' })
    expect(frame.find('.frame-view').text()).toBe('Calls')
  })
})
