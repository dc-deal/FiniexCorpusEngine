<script setup lang="ts">
import { computed, watch } from 'vue'
import { storeToRefs } from 'pinia'
import ApiFailure from '@/components/ApiFailure.vue'
import DataTable from '@/components/base/DataTable.vue'
import HumanTime from '@/components/base/HumanTime.vue'
import KnowledgeBaseMark from '@/components/KnowledgeBaseMark.vue'
import LoadingLine from '@/components/base/LoadingLine.vue'
import { counted } from '@/counted'
import { renderStripped } from '@/render_html'
import { useLabStore } from '@/stores/lab_store'
import type { KnowledgeBase } from '@/types/api/source_types'

/**
 * A Lab group (the operator's 52.a, 30 Nov): a run of readings line 1 made together, as the export names it. Its name, what
 * it was for, who made it and when, how many readings it holds (the export's count), its document, the tracked Markdown
 * file the core's parser rendered with HTML off and the view sanitises again (`render_html`, as an HTML work's section),
 * and its readings grouped by the cell that bought them, each with its page and its way onto that page as it was read
 * (`?judgement=<reading key>`). Every word and count is the API's.
 */
const props = defineProps<{ kb: KnowledgeBase, group: string }>()

const store = useLabStore()
const { group: shown, groupError: error } = storeToRefs(store)
watch(() => [props.kb, props.group] as const, ([kb, group]) => { void store.loadGroup(kb, group) }, { immediate: true })

const page = computed(() => (shown.value?.knowledge_base === props.kb && shown.value.group_id === props.group ? shown.value : null))
const documentHtml = computed(() => renderStripped(page.value?.document_html ?? null))
</script>

<template>
  <section class="group-view" data-part="group-view">
    <ApiFailure v-if="error" :error="error" @retry="store.loadGroup(kb, group)" />
    <LoadingLine v-else-if="!page" />
    <template v-else>
      <h1 class="view-title" data-part="group-name">{{ page.name }} <KnowledgeBaseMark :kb="page.knowledge_base" /></h1>
      <dl class="group-facts" data-part="group-facts">
        <dt>group</dt>
        <dd>{{ page.group_id }}</dd>
        <template v-if="page.description">
          <dt>about</dt>
          <dd data-part="group-description">{{ page.description }}</dd>
        </template>
        <dt>made</dt>
        <dd data-part="group-made">
          {{ page.created_by ?? 'not known' }}<template v-if="page.created_at">, <HumanTime :at="page.created_at" /></template>
        </dd>
        <dt>readings</dt>
        <dd data-part="group-readings">{{ page.readings === null || page.readings === undefined ? 'not counted' : counted(page.readings, 'reading') }}</dd>
        <template v-if="page.document">
          <dt>document</dt>
          <dd data-part="group-document-path">{{ page.document }}<span v-if="page.document_by" class="secondary"> · found by {{ page.document_by }}</span></dd>
        </template>
      </dl>

      <!-- the document, the core's Markdown as HTML with HTML off, sanitised again here before it is shown -->
      <!-- eslint-disable-next-line vue/no-v-html -- the core's Markdown parser with HTML off, sanitised again in render_html -->
      <div v-if="page.document_html" class="group-document" data-part="group-document" v-html="documentHtml" />
      <p v-else class="secondary" data-part="group-document-missing">{{ page.document_why_not }}</p>

      <h2 class="section-title">Readings by cell</h2>
      <DataTable table-class="group-members ruled" fixed :columns="[{}, { width: '7rem' }, { width: '14rem' }, { width: '16rem' }, { width: '6rem' }]">
        <template #head>
          <tr>
            <th>Work</th>
            <th>PDF page</th>
            <th>Parameter set</th>
            <th>Result</th>
            <th>Show</th>
          </tr>
        </template>
        <tbody v-for="cell in page.cells" :key="cell.cell" :data-cell="cell.cell">
          <tr class="cell-head">
            <th colspan="5" scope="rowgroup">{{ cell.cell }} <span class="secondary">· {{ counted(cell.count, 'reading') }}</span></th>
          </tr>
          <tr v-for="member in cell.members" :key="member.reading_key" :data-member="member.reading_key">
            <td>{{ member.title }}</td>
            <td>{{ member.pdf_page }}</td>
            <td>
              <RouterLink v-if="member.parameter_set" :to="{ name: 'models', query: { set: member.parameter_set } }">{{ member.parameter_set }}</RouterLink>
            </td>
            <td>
              {{ member.result_said }}<span v-if="member.same_text_as" class="secondary"> · as {{ member.same_text_as }}</span>
            </td>
            <td>
              <RouterLink
                :to="{ name: 'page', params: { kb: page.knowledge_base, work: member.source_id, page: member.pdf_page }, query: { judgement: member.reading_key } }"
                data-part="member-show"
              >show</RouterLink>
            </td>
          </tr>
        </tbody>
      </DataTable>
    </template>
  </section>
</template>

<style scoped>
.group-facts {
  display: grid;
  grid-template-columns: max-content minmax(0, 1fr);
  gap: 2px var(--space-md);
  margin-bottom: var(--space-md);
}

.group-facts dt,
.secondary {
  color: var(--color-text-secondary);
}

/* the document as prose, held to a line a person reads at once, its tables in their own box */
.group-document {
  max-width: 100ch;
  margin-bottom: var(--space-lg);
}

.group-document :deep(h1),
.group-document :deep(h2),
.group-document :deep(h3) {
  font-weight: bold;
  margin: var(--space-md) 0 var(--space-xs);
}

.group-document :deep(p),
.group-document :deep(ul),
.group-document :deep(ol),
.group-document :deep(table) {
  margin-bottom: var(--space-sm);
}

.group-document :deep(ul),
.group-document :deep(ol) {
  padding-left: calc(1em + var(--space-sm));
}

.group-document :deep(table) {
  display: block;
  overflow-x: auto;
  border-collapse: collapse;
}

.group-document :deep(th),
.group-document :deep(td) {
  border-bottom: 1px solid var(--color-border);
  padding: 2px var(--space-sm);
  text-align: left;
}

.section-title {
  font-weight: bold;
  margin: var(--space-md) 0 var(--space-sm);
}

.cell-head th {
  font-weight: bold;
  text-align: left;
  padding-top: var(--space-sm);
}
</style>
