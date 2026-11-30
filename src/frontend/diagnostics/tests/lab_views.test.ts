import { describe, it, expect, afterEach, beforeEach, vi } from 'vitest'
import { enableAutoUnmount, flushPromises, mount } from '@vue/test-utils'
import { createPinia } from 'pinia'
import { getGroup, getModels } from '@/api/api_client'
import { router } from '@/router'
import PageForm from '@/components/PageForm.vue'
import GroupView from '@/views/GroupView.vue'
import ModelsView from '@/views/ModelsView.vue'
import type { GroupPage, ModelsView as Models } from '@/types/api/lab_types'
import { aFormReading, aPageForm } from './page_fixture'

vi.mock('@/api/api_client', async importOriginal => ({
  ...await importOriginal<typeof import('@/api/api_client')>(),
  getGroup: vi.fn(),
  getModels: vi.fn(),
}))

enableAutoUnmount(afterEach)

// invented: a group of two cells over a free paper's pages, its document with a script the sanitiser must drop
function aGroup(): GroupPage {
  return { knowledge_base: 'free', group_id: 'an-invented-group', name: 'An invented group', description: 'an invented run',
    created_by: 'line 1', created_at: '2026-11-29T13:13:35+00:00', readings: 3, document: 'docs/experiments/an-invented.md',
    document_by: 'its place', document_html: '<h1>An invented run</h1><script>alert(1)</script><table><tr><td>valid</td></tr></table>',
    document_why_not: null,
    cells: [
      { cell: 'LAB-A', count: 1, members: [{ source_id: 'a_free_work', title: 'A free work', pdf_page: 2, reading_key: 'k2',
        parameter_set: 'set-a/1', result_said: 'malformed', same_text_as: null }] },
      { cell: 'LAB-B', count: 2, members: [
        { source_id: 'a_free_work', title: 'A free work', pdf_page: 4, reading_key: 'k1', parameter_set: 'set-b/1', result_said: 'ok', same_text_as: null },
        { source_id: 'a_free_work', title: 'A free work', pdf_page: 4, reading_key: 'k3', parameter_set: 'set-b/2', result_said: 'same text', same_text_as: 'set-b/1' }] },
    ] }
}

function theModels(): Models {
  return { about: 'the registry', hosts: [{ id: 'an-invented-host', kind: 'machine', rows: [{ label: 'gpu', value: 'an invented card' }] }],
    models: [{ id: 'an-invented-model', vendor: 'an invented vendor', licence: 'Apache-2.0', rows: [{ label: 'size', value: '0.9B' }] }],
    parameter_sets: [
      { version: 'set-a/1', state: 'retired', model: 'an-invented-model', host: 'an-invented-host', runtime: 'an invented server',
        parameters: [{ label: 'max tokens', value: '4096' }], stages: [{ stage: 'read', model: 'an-invented-model', what: 'the page' }],
        limits: ['none worth naming'], used_by_cells: ['LAB-A'], run: 'an_invented_run', decision: '61.a',
        groups: [{ knowledge_base: 'free', group_id: 'an-invented-group', name: 'An invented group' }] },
      { version: 'set-b/1', state: 'prototype', model: 'an-invented-model', host: 'an-invented-host', runtime: null, parameters: [],
        stages: [], limits: [], used_by_cells: ['LAB-B'], run: null, decision: null, groups: [] },
    ] }
}

describe('the Lab\'s groups, models and parameter sets (52.a, 53.a)', () => {
  beforeEach(async () => {
    vi.mocked(getGroup).mockReset().mockResolvedValue(aGroup())
    vi.mocked(getModels).mockReset().mockResolvedValue(theModels())
    await router.push('/overview')
  })

  it('shows a group\'s words, its document sanitised, and its readings by cell, each a way onto its page', async () => {
    const view = mount(GroupView, { props: { kb: 'free', group: 'an-invented-group' }, global: { plugins: [createPinia(), router] } })
    await flushPromises()
    expect(getGroup).toHaveBeenCalledWith('free', 'an-invented-group')
    expect(view.find('[data-part="group-name"]').text()).toContain('An invented group')
    expect(view.find('[data-part="group-readings"]').text()).toBe('3 readings')
    expect(view.find('[data-part="group-made"]').text()).toMatch(/^line 1, /)
    // the core's Markdown as HTML, sanitised again: its heading and table kept, a script never
    const document = view.find('[data-part="group-document"]')
    expect([document.find('h1').text(), document.find('table').exists(), document.find('script').exists()]).toEqual(['An invented run', true, false])
    // by cell, each member its page, its parameter set and its result, a shared text naming whose it is
    expect(view.findAll('tbody[data-cell]').map(body => body.attributes('data-cell'))).toEqual(['LAB-A', 'LAB-B'])
    const shared = view.find('tr[data-member="k3"]')
    expect(shared.text()).toContain('same text · as set-b/1')
    expect(shared.find('[data-part="member-show"]').attributes('href')).toBe('#/free/sources/a_free_work/page/4?judgement=k3')
  })

  it('says why a group has no document, in the API\'s words', async () => {
    vi.mocked(getGroup).mockResolvedValue({ ...aGroup(), document_html: null, document_why_not: 'the group names no document' })
    const view = mount(GroupView, { props: { kb: 'free', group: 'an-invented-group' }, global: { plugins: [createPinia(), router] } })
    await flushPromises()
    expect(view.find('[data-part="group-document-missing"]').text()).toBe('the group names no document')
  })

  it('lists the parameter sets, the models and the hosts in tabs, opening and marking the set a link asks for', async () => {
    await router.push({ name: 'models', query: { set: 'set-a/1' } })
    const view = mount(ModelsView, { global: { plugins: [createPinia(), router] } })
    await flushPromises()
    expect(view.findAll('[role="tab"]').map(tab => tab.text())).toEqual(['Parameter sets 2', 'Models 1', 'Hosts 1'])
    const asked = view.find('tbody[data-set="set-a/1"]')
    expect(asked.classes()).toContain('chosen')
    expect(asked.find('[data-part="set-details"]').text()).toContain('an invented server')
    expect(asked.find('[data-part="set-group"]').attributes('href')).toBe('#/free/groups/an-invented-group')
    // another set folded until asked for
    expect(view.find('tbody[data-set="set-b/1"] [data-part="set-details"]').exists()).toBe(false)
    await view.find('tbody[data-set="set-b/1"] [data-part="fold-set"]').trigger('click')
    expect(view.find('tbody[data-set="set-b/1"] [data-part="set-details"]').exists()).toBe(true)
    await view.find('[data-tab="hosts"]').trigger('click')
    expect(view.find('tr[data-host="an-invented-host"]').text()).toContain('an invented card')
  })

  it('names a Lab reading\'s parameter set as its version, linked to the set, and its cell and groups on a line beneath', async () => {
    const reading = aFormReading({ key: 'k9', shown: false, recall: 'k9', cell: 'LAB-B', cells: ['LAB-B', 'LAB-D'], parameter_set: 'set-b/1',
      parameter_set_hover: [{ label: 'runtime', value: 'an invented server' }],
      groups: [{ group_id: 'an-invented-group', name: 'An invented group' }] })
    const form = mount(PageForm, { props: { form: aPageForm({ lab: [reading] }), recallId: null, knowledgeBase: 'free',
      recallTo: (recall: string) => ({ query: { judgement: recall } }) }, global: { plugins: [router] } })
    await form.find('[data-tab="lab"]').trigger('click')
    const set = form.find('tbody[data-reading="k9"] [data-part="parameter-set"]')
    expect([set.text(), set.attributes('href')]).toEqual(['set-b/1', '#/models?set=set-b/1'])
    const origin = form.find('tbody[data-reading="k9"] [data-part="reading-origin"]')
    expect(origin.text().replace(/\s+/g, ' ')).toBe('cells LAB-B, LAB-D · in An invented group')
    expect(origin.find('[data-part="group-link"]').attributes('href')).toBe('#/free/groups/an-invented-group')
    // a reading in no group has no such line
    await form.find('[data-tab="readings"]').trigger('click')
    expect(form.find('[data-part="reading-origin"]').exists()).toBe(false)
  })
})
