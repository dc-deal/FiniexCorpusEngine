<script setup lang="ts">
import { computed, ref, watch } from 'vue'
import type { RouteLocationRaw } from 'vue-router'
import AppButton from '@/components/base/AppButton.vue'
import AppIcon from '@/components/base/AppIcon.vue'
import DataTable from '@/components/base/DataTable.vue'
import HoverCard from '@/components/base/HoverCard.vue'
import HumanTime from '@/components/base/HumanTime.vue'
import ReaderRuleList from '@/components/ReaderRuleList.vue'
import { noun } from '@/counted'
import { readingCost } from '@/cost_format'
import type { IconName } from '@/icon_registry'
import type { PageForm, ShownVerdicts } from '@/types/api/page_types'
import type { KnowledgeBase } from '@/types/api/source_types'

/**
 * A page's readings and verdicts in one form (issue #18, the operator's design): three tabs, Readings, Lab and Verdicts, each
 * with its count. Readings and Lab show one row per reading, time · model · cost · version · result · show, and a row folds
 * open to its verdicts in the same columns, a judge's and a person's alike, the result one word and its reason beside it as
 * the Verdicts tab parts them (47.a); Verdicts shows the verdicts as shown (decision 26):
 * those that apply now to the reading the analysis shows, the served one's from the page, a recalled one's from the recall,
 * a caption saying which, and the tab and its table framed as the analysis is while recalled; in focus as then, at the
 * recall's moment (29.d), and for a recalled trial none at all: the tab stays in its place, greyed, "–", its card saying
 * why, and the Lab opens (38.a). Newest first everywhere (31.a); a judge's word is the result that counts, its own word
 * struck beside it where code overruled it (32.a). The pattern is always the same: a
 * reading, then its verdicts; in the pipeline or in the Lab, the difference one flag. Each row says what it is in front, a
 * glyph and a word, the API's (the operator, 27 Nov: by indentation alone a reading and a judge were hard to tell apart);
 * the verdicts stay indented beneath their reading. Every word and count is the API's; the
 * keys and a reading's own bookkeeping stand in a row's card under the pointer, never in a column. The tabs are the
 * prompts view's own (one look, 221.a), and a tab click moves no control. The row the page shows while recalled is framed,
 * dashed, in whichever tab holds it (27.a).
 *
 * A tab with nothing in it stays in its place, greyed, its card saying why (the operator's 24.a, 6 Dec: a page opened on
 * "Readings 0" and its "Lab 1" went unseen). A page opens on Readings where it holds rows, else on the Lab where it does,
 * else on Readings, greyed, saying "none"; nothing in the Lab is chosen for it. A tab the person picked stays open from page
 * to page while it holds rows (`personPick`, kept by the page view, as this form is drawn anew for each page); one the form
 * chose itself is chosen anew. A recall opens the tab that holds it, before either. A reading with one judge showing it
 * takes that judge's show as its own, "show judge" (23.a), so the person need not open the row.
 *
 * A local reading says the glyph witness's word beside the judge's (the operator's 29.a, 6 Dec): its glyph and words, the
 * warning role where it marked blocks, each block a way to that block on the page, quiet where it saw the reading clean.
 * A reading the judge passed that the witness held back says "not served" in the same words, so a person sees why.
 */
const props = defineProps<{
  form: PageForm
  // the judgement shown on the page, and the address that shows another (181.a)
  recallId: string | null
  recallTo: (recall: string) => RouteLocationRaw
  // the knowledge base the page belongs to, which a group's page is addressed within (52.a)
  knowledgeBase?: KnowledgeBase
  // the Verdicts tab while a reading or a judgement is recalled: the recall's own, the verdicts on the recalled reading
  recalledVerdicts?: ShownVerdicts | null
}>()

// `witness`: a block the glyph witness marked (29.a), on the reading the recall names, or on the standing view where null
const emit = defineEmits<{ block: [id: string], witness: [recall: string | null, id: string] }>()

type Tab = 'readings' | 'lab' | 'verdicts'
// the tab the person picked last, kept by the page view from page to page (24.a); null where the form chose
const personPick = defineModel<Tab | null>('personPick', { default: null })
// the verdicts as shown (decision 26): the recall's while one is shown, else the served reading's
const verdicts = computed(() => props.recalledVerdicts ?? props.form.verdicts)
const picked = ref<Tab>('readings')
// how many rows a tab holds, as its count says
const countOf = (tab: Tab): number => (tab === 'readings' ? props.form.readings_count
  : tab === 'lab' ? props.form.lab_count : verdicts.value.count ?? 0)
// why a tab holds nothing, for its greyed place's card (24.a; 38.a for a recalled trial's verdicts); null for a tab with rows
function offWhy(tab: Tab): string | null {
  if (tab === 'verdicts') return verdicts.value.why_not ?? (verdicts.value.count === 0 ? 'no verdict on the page as served' : null)
  if (countOf(tab)) return null
  return tab === 'readings' ? 'no reading of its own' : 'no Lab reading of this page'
}
// the tab a page opens on (24.a): the person's pick where it holds rows here, else Readings with rows, else the Lab with rows,
// else Readings, greyed, "none"; a pick that holds nothing here is let go
watch(() => props.form, () => {
  if (personPick.value && countOf(personPick.value) > 0) {
    picked.value = personPick.value
    return
  }
  personPick.value = null
  picked.value = props.form.readings_count ? 'readings' : props.form.lab_count ? 'lab' : 'readings'
}, { immediate: true })
// a recalled trial has no verdicts (38.a): the tab cannot be the one shown, so the Lab is, where its row is framed
watch(() => verdicts.value.why_not, why => {
  if (why && picked.value === 'verdicts') picked.value = 'lab'
}, { immediate: true })
function pick(tab: Tab): void {
  picked.value = tab
  personPick.value = tab
}
const tabs = computed(() => [
  { key: 'readings' as const, label: 'Readings', count: props.form.readings_count },
  { key: 'lab' as const, label: 'Lab', count: props.form.lab_count },
  { key: 'verdicts' as const, label: 'Verdicts', count: verdicts.value.count ?? '–' },
])
const holdsRecall = (rows: PageForm['readings']) => rows.some(reading => reading.recall === props.recallId
  || reading.verdicts.some(verdict => verdict.recall === props.recallId))
// a recalled judgement opens the tab and the reading that hold it, so the row it came from is seen
watch(() => props.recallId, recall => {
  if (recall && holdsRecall(props.form.lab)) picked.value = 'lab'
  else if (recall && holdsRecall(props.form.readings)) picked.value = 'readings'
}, { immediate: true })

// the readings folded open, in each tab apart (a pipeline reading stands in Readings and in the Lab, 37.a): the one shown,
// and the one holding a recalled judgement, opened again as a recall changes
const open = ref(new Set<string>())
const foldKey = (tab: Tab, key: string) => `${tab}:${key}`
watch(() => [props.form, props.recallId] as const, ([form]) => {
  const held = (tab: Tab, rows: PageForm['readings']) => rows
    .filter(reading => reading.shown || reading.verdicts.some(verdict => verdict.recall === props.recallId))
    .map(reading => foldKey(tab, reading.key))
  open.value = new Set([...open.value, ...held('readings', form.readings), ...held('lab', form.lab)])
}, { immediate: true })
function toggle(key: string): void {
  const next = new Set(open.value)
  const at = foldKey(picked.value, key)
  if (next.has(at)) next.delete(at)
  else next.add(at)
  open.value = next
}
const isOpen = (key: string) => open.value.has(foldKey(picked.value, key))

const rows = computed(() => (picked.value === 'lab' ? props.form.lab : props.form.readings))
// the columns, the result's reason the rest (47.a); a Lab that holds parameter sets gives the version as much as a set's
// name takes in one line ("paddleocr-vl-pipeline/1"), what tells two readings of one model apart (53.a)
const columns = computed(() => [{ width: '8rem' }, { width: '8rem' }, { width: '11rem' }, { width: '7rem' },
  { width: rows.value.some(reading => reading.parameter_set) ? '14rem' : '11rem' }, { width: '7.5rem' }, {}, { width: '7rem' }])
const KIND_ICON: Record<'reading' | 'judge' | 'person' | 'review', IconName> = { reading: 'kind-reading', judge: 'kind-judge',
  person: 'kind-person', review: 'kind-review' }
const ICON: Record<'ok' | 'issue' | 'none' | 'note', IconName> = { ok: 'status-ok', issue: 'status-error', none: 'status-unknown',
  note: 'status-unknown' }
const WITNESS_ICON: Record<'clean' | 'marked' | 'turned' | 'unseen', IconName> = { clean: 'witness-clean', marked: 'witness-marked',
  turned: 'witness-turned', unseen: 'witness-unseen' }
// where a block the witness marked is shown (29.a): on the page as it is, where it shows this reading already (the reading
// or one of its judges recalled, or the served one standing); else the reading recalled, or the standing view for the served
function witnessTarget(reading: PageForm['readings'][number]): string | null {
  const shows = [reading.recall, reading.show_judge_recall, ...reading.verdicts.map(verdict => verdict.recall)]
  if (props.recallId && shows.includes(props.recallId)) return props.recallId
  return reading.recall ?? null
}
</script>

<template>
  <section class="page-form" data-part="page-form">
    <div class="tabs" role="tablist" aria-label="The page's readings and verdicts">
      <template v-for="one in tabs" :key="one.key">
        <!-- a tab with nothing in it keeps its place, greyed, its card saying why (24.a; a recalled trial's verdicts, 38.a); the
             one a page opens on where every tab is empty stays marked, its panel saying "none" -->
        <HoverCard v-if="offWhy(one.key)" :title="one.label" :rows="[{ label: 'why not', value: offWhy(one.key) }]">
          <AppButton
            size="compact"
            role="tab"
            :aria-selected="picked === one.key ? 'true' : 'false'"
            :marked="picked === one.key"
            disabled
            :data-tab="one.key"
            data-off="yes"
          >
            {{ one.label }} <span class="tab-count">{{ one.count }}</span>
          </AppButton>
        </HoverCard>
        <AppButton
          v-else
          size="compact"
          role="tab"
          :aria-selected="picked === one.key ? 'true' : 'false'"
          :marked="picked === one.key"
          :data-tab="one.key"
          :class="{ overlay: one.key === 'verdicts' && verdicts.recalled }"
          :data-overlay="one.key === 'verdicts' && verdicts.recalled ? 'yes' : null"
          @click="pick(one.key)"
        >
          {{ one.label }} <span class="tab-count">{{ one.count }}</span>
        </AppButton>
      </template>
    </div>

    <!-- Readings and Lab: one row per reading, folding open to its verdicts in the same columns -->
    <DataTable
      v-if="picked !== 'verdicts'"
      role="tabpanel"
      table-class="form-readings ruled"
      :columns="columns"
      min-width="70rem"
      fixed
      :data-panel="picked"
    >
      <template #head>
        <tr>
          <th>Kind</th>
          <th>Time</th>
          <th>Model</th>
          <th>Cost</th>
          <th>Version</th>
          <th>Result</th>
          <th>Reason</th>
          <th>Show</th>
        </tr>
      </template>
      <tbody v-if="!rows.length">
        <tr><td colspan="8" class="none">none</td></tr>
      </tbody>
      <tbody v-for="reading in rows" :key="reading.key" :data-reading="reading.key" :class="{ shown: reading.shown }">
        <tr class="reading-row" :class="{ 'recalled-source': reading.recall && reading.recall === recallId }">
          <td class="kind-cell">
            <button
              type="button"
              class="fold-mark"
              :aria-expanded="isOpen(reading.key) ? 'true' : 'false'"
              :disabled="!reading.verdicts.length"
              :aria-label="isOpen(reading.key) ? 'fold its verdicts' : 'open its verdicts'"
              data-part="fold-reading"
              @click="toggle(reading.key)"
            >{{ reading.verdicts.length ? (isOpen(reading.key) ? '▾' : '▸') : '·' }}</button>
            <span class="kind" :data-kind="reading.kind_said"><AppIcon :name="KIND_ICON[reading.kind_said]" /> {{ reading.kind_said }}</span>
          </td>
          <td class="time-cell"><HoverCard title="Reading" :rows="reading.hover"><HumanTime :at="reading.time" /></HoverCard></td>
          <td>{{ reading.model }}</td>
          <td class="secondary">{{ readingCost(reading.cost_usd ?? null) }}</td>
          <td>
            <!-- what tells two readings of one model apart (53.a): the registry's parameter set, its card the set's runtime,
                 stages and limits, its link the set in the Models view; else the reader's instructions' version -->
            <HoverCard v-if="reading.parameter_set" title="Parameter set" :rows="reading.parameter_set_hover ?? []">
              <RouterLink class="version" :to="{ name: 'models', query: { set: reading.parameter_set } }" data-part="parameter-set">{{ reading.parameter_set }}</RouterLink>
            </HoverCard>
            <RouterLink v-else-if="reading.version" class="version" :to="{ name: 'prompts', query: { version: reading.version } }">{{ reading.version }}</RouterLink>
          </td>
          <td class="result" :class="reading.result_state" :data-result="reading.result_state">
            <AppIcon :name="ICON[reading.result_state]" /> {{ reading.result_said }}
          </td>
          <td class="reason" data-part="reason">
            {{ reading.reason_said ?? '' }}
            <!-- the glyph witness's word beside the judge's (29.a), its card the core's state and the blocks it marked -->
            <HoverCard v-if="reading.witness" title="Glyph witness" :rows="reading.witness.hover">
              <span class="witness" :class="reading.witness.state" :data-witness="reading.witness.state" data-part="witness">
                <AppIcon :name="WITNESS_ICON[reading.witness.state]" /> {{ reading.witness.said }}<template
                  v-for="(block, at) in reading.witness.blocks"
                  :key="block"
                >{{ at ? ',' : '' }} <AppButton
                  variant="link"
                  :data-witness-block="block"
                  @click="emit('witness', witnessTarget(reading), block)"
                >{{ block }}</AppButton></template>
              </span>
            </HoverCard>
            <span v-if="reading.promoted_said" class="promoted" data-part="promoted">· {{ reading.promoted_said }}</span>
            <!-- a Lab reading serving the page because the judge passed it (21.b): among the readings, its words keep it the Lab's -->
            <span v-if="reading.served_from_lab_said" class="promoted" data-part="served-from-lab">· {{ reading.served_from_lab_said }}</span>
          </td>
          <td>
            <span v-if="reading.served_said" class="shown-mark" data-part="shown">● {{ reading.served_said }}</span>
            <span v-else-if="reading.recall && reading.recall === recallId" class="on-page" data-part="recalled-here"><AppIcon name="recalled" /> on the page</span>
            <!-- one judge showing it (23.a): its show is the reading's own, "show judge", the same address as the judge row's; on the
                 page while that judge is recalled -->
            <span v-else-if="reading.show_judge_recall && reading.show_judge_recall === recallId" class="on-page" data-part="recalled-here"><AppIcon name="recalled" /> on the page</span>
            <RouterLink v-else-if="reading.show_judge_recall" :to="recallTo(reading.show_judge_recall)" data-part="show-judge">{{ reading.show_judge_said }}</RouterLink>
            <!-- one active way into a reading (42.a): where two or more judges beneath it show it, its own show is greyed, its card
                 saying how many and to open the row to choose (23.a) -->
            <HoverCard v-else-if="reading.show_why_not" title="Show" :rows="[{ label: 'why not', value: reading.show_why_not }]">
              <span class="show-off" data-part="show-reading-off"><AppButton variant="link" disabled>show</AppButton></span>
            </HoverCard>
            <RouterLink v-else-if="reading.recall" :to="recallTo(reading.recall)" data-part="show-reading">show</RouterLink>
          </td>
        </tr>
        <!-- where a Lab reading comes from (52.a): the cell that bought it and the groups it belongs to, each its page -->
        <tr v-if="reading.groups?.length" class="reading-origin" data-part="reading-origin">
          <td colspan="8">
            <!-- every cell that produced it alike, its own first (F1), so a variant stored under another's label is found -->
            <span class="origin-label">{{ noun(reading.cells?.length ?? 1, 'cell') }}</span> <span data-part="cell">{{
              (reading.cells ?? [reading.cell ?? 'not named']).join(', ') }}</span>{{ ' ' }}<span
              class="origin-label">· in</span>{{ ' ' }}
            <template v-for="(group, at) in reading.groups" :key="group.group_id">
              <RouterLink :to="{ name: 'group', params: { kb: knowledgeBase, group: group.group_id } }" data-part="group-link">{{ group.name }}</RouterLink><span v-if="at < reading.groups.length - 1">, </span>
            </template>
          </td>
        </tr>
        <template v-if="isOpen(reading.key)">
          <template v-for="(verdict, at) in reading.verdicts" :key="at">
            <tr
              class="verdict-row"
              :class="[verdict.kind, { standing: verdict.standing, 'recalled-source': verdict.recall && verdict.recall === recallId }]"
              :data-verdict="`${reading.key}/${at}`"
            >
              <td class="indented">
                <span class="kind" :data-kind="verdict.kind_said"><AppIcon :name="KIND_ICON[verdict.kind_said]" /> {{ verdict.kind_said }}</span>
              </td>
              <td>
                <HoverCard :title="verdict.kind === 'judge' ? 'Judgement' : 'Verdict'" :rows="verdict.hover">
                  <HumanTime v-if="verdict.time" :at="verdict.time" /><span v-else>no time</span>
                </HoverCard>
              </td>
              <td>{{ verdict.model }}</td>
              <td class="secondary">{{ verdict.kind === 'judge' ? readingCost(verdict.cost_usd ?? null) : '' }}</td>
              <td>
                <RouterLink v-if="verdict.version" class="version" :to="{ name: 'prompts', query: { version: verdict.version } }">{{ verdict.version }}</RouterLink>
                <span v-if="verdict.version_said" class="secondary">{{ verdict.version ? ' · ' : '' }}{{ verdict.version_said }}</span>
              </td>
              <td class="result" :class="verdict.state" :data-result="verdict.state">
                <AppIcon :name="ICON[verdict.state]" /> {{ verdict.verdict_said }}
                <s v-if="verdict.overruled" class="overruled" data-part="overruled">{{ verdict.overruled }}</s>
              </td>
              <td class="reason" data-part="reason">{{ verdict.reason_said ?? '' }}</td>
              <td>
                <span v-if="verdict.recall && verdict.recall === recallId" class="on-page" data-part="recalled-here"><AppIcon name="recalled" /> on the page</span>
                <!-- a show that would change nothing stays in place, greyed, its card saying why (decision 25) -->
                <HoverCard v-else-if="verdict.show_why_not" title="Show" :rows="[{ label: 'why not', value: verdict.show_why_not }]">
                  <span class="show-off" data-part="show-off"><AppButton variant="link" disabled>show</AppButton></span>
                </HoverCard>
                <RouterLink v-else-if="verdict.recall" :to="recallTo(verdict.recall)" data-part="recall">show</RouterLink>
                <AppButton v-else-if="verdict.block" variant="link" :data-jump="verdict.block" @click="emit('block', verdict.block)">{{ verdict.block }}</AppButton>
              </td>
            </tr>
            <!-- the rules a judge proposed for the reader (202.a), right beneath its verdict, read-only -->
            <tr v-if="verdict.rules?.length" class="verdict-rules" :data-rules="`${reading.key}/${at}`">
              <td colspan="8"><ReaderRuleList :rules="verdict.rules" /></td>
            </tr>
          </template>
        </template>
      </tbody>
    </DataTable>

    <!-- Verdicts: the verdicts as shown, on the reading the analysis shows, its caption saying which (decision 26) -->
    <div v-else class="verdicts-panel" :class="{ overlay: verdicts.recalled }" data-part="verdicts-panel">
    <p class="verdicts-said" :class="{ recalled: verdicts.recalled }" data-part="verdicts-said">
      <AppIcon v-if="verdicts.recalled" name="recalled" /> {{ verdicts.said }}
      <HumanTime v-if="verdicts.said_at" :at="verdicts.said_at" />
    </p>
    <DataTable
      role="tabpanel"
      table-class="form-verdicts ruled"
      :columns="[{ width: '7.5rem' }, { width: '8rem' }, { width: '10rem' }, { width: '7rem' }, { width: '11rem' }, { width: '11rem' }, {},
                 { width: '16rem' }]"
      min-width="78rem"
      fixed
      data-panel="verdicts"
    >
      <template #head>
        <tr>
          <th>Kind</th>
          <th>Standing</th>
          <th>Time</th>
          <th>Verdict</th>
          <th>Reason</th>
          <th>About</th>
          <th>Judge</th>
          <th>By</th>
        </tr>
      </template>
      <tbody>
        <tr v-if="!verdicts.rows.length"><td colspan="8" class="none">none</td></tr>
        <tr
          v-for="(row, at) in verdicts.rows"
          :key="at"
          class="verdict-line"
          :class="{ history: !row.standing, 'recalled-source': row.recall && row.recall === recallId }"
          :data-verdict-row="at"
          :data-standing="row.standing ? 'true' : 'false'"
        >
          <td><span class="kind" :data-kind="row.kind_said"><AppIcon :name="KIND_ICON[row.kind_said]" /> {{ row.kind_said }}</span></td>
          <td><span class="standing-mark" :data-standing-said="row.standing_said">{{ row.recalled ? '↺' : row.standing ? '●' : '○' }} {{ row.standing_said }}</span></td>
          <td><HoverCard :title="row.kind === 'judge' ? 'Judgement' : 'Verdict'" :rows="row.hover"><HumanTime v-if="row.time" :at="row.time" /><span v-else>no time</span></HoverCard></td>
          <td class="result" :class="row.state" :data-result="row.state">
            <AppIcon :name="ICON[row.state]" /> {{ row.verdict }}
            <s v-if="row.overruled" class="overruled" data-part="overruled">{{ row.overruled }}</s>
          </td>
          <td>{{ row.reason ?? '' }}</td>
          <td>{{ row.about }}</td>
          <td :class="{ secondary: row.kind === 'judge' }" data-part="judge-said">{{ row.judge_said }}</td>
          <td class="secondary">{{ row.who_said }}</td>
        </tr>
      </tbody>
    </DataTable>
    </div>
  </section>
</template>

<style scoped>
.tabs {
  display: flex;
  flex-wrap: wrap;
  gap: var(--space-xs);
  margin-bottom: var(--space-sm);
}

.tab-count,
.secondary,
.none {
  color: var(--color-text-secondary);
}

/* what a row is, in front of it: a glyph and a word, in the ink of the row */
.kind {
  display: inline-flex;
  align-items: center;
  gap: var(--space-xs);
  white-space: nowrap;
}

.promoted {
  color: var(--color-text-secondary);
}

/* the glyph witness's word (29.a): its glyph first, in the ink of its state: quiet where clean, plain where it could not
   see, the warning role where it marked blocks, whose links keep the accent's role */
.witness {
  margin-inline-end: var(--space-xs);
}
.witness.clean {
  color: var(--color-text-secondary);
}
.witness.marked {
  color: var(--color-warning);
}

/* the row a recall came from (181.a): the overlay's role, always dashed, its "on the page" in that role with its glyph */
tr.recalled-source {
  outline: 1px dashed var(--color-annotation);
  outline-offset: -1px;
}

.on-page {
  display: inline-flex;
  align-items: center;
  gap: var(--space-xs);
  color: var(--color-annotation);
  white-space: nowrap;
}

/* the fold's mark, a control in its own fixed place at the row's start, so the kinds stand in one column */
.fold-mark {
  width: 1.5em;
  border: none;
  background: none;
  color: var(--color-accent);
  cursor: pointer;
  font: inherit;
}

.fold-mark:disabled {
  color: var(--color-text-secondary);
  cursor: default;
}

.kind-cell,
.time-cell {
  white-space: nowrap;
}

/* a verdict stands one step in, beneath the reading it judged, in the same columns */
.indented {
  padding-left: calc(1.5em + var(--space-xs));
}

.result {
  display: flex;
  align-items: center;
  gap: var(--space-xs);
}

.result.ok {
  color: var(--color-positive);
}

.result.issue {
  color: var(--color-error);
}

.result.none,
.result.note {
  color: var(--color-text-secondary);
}

.version {
  color: var(--color-accent);
  text-decoration: none;
}

.version:hover {
  text-decoration: underline;
}

/* the reading the page shows: its row marked by a glyph and a word */
.shown-mark,
.standing-mark {
  white-space: nowrap;
}

/* the verdicts as shown say which reading they are on; while it is recalled, in the overlay's role with its glyph, and
   the tab and its table framed, dashed, as the analysis is (decision 26) */
.verdicts-said {
  display: flex;
  align-items: center;
  gap: var(--space-xs);
  color: var(--color-text-secondary);
  margin-bottom: var(--space-xs);
}

.verdicts-said.recalled {
  color: var(--color-annotation);
}

.verdicts-panel.overlay,
.tabs .overlay {
  outline: 2px dashed var(--color-annotation);
  outline-offset: 2px;
}

/* where a Lab reading comes from (52.a): a line beneath its row, quieter, its groups links, no rule between the two */
tr.reading-origin > td {
  border-top: none;
  padding-top: 0;
  padding-left: calc(1.5em + var(--space-xs));
}

.origin-label {
  color: var(--color-text-secondary);
}

/* a judge's own word where code struck the findings it rested on (32.a): beside the result that counts, struck, quieter */
.overruled {
  color: var(--color-text-secondary);
  margin-left: var(--space-xs);
}

/* a verdict no longer standing: quieter, still readable */
.verdict-line.history {
  color: var(--color-text-secondary);
}

.verdict-line.history .result {
  opacity: 0.8;
}
</style>
