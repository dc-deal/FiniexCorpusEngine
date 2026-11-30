<script setup lang="ts">
import { computed, onMounted, ref, watch } from 'vue'
import { useRoute } from 'vue-router'
import { storeToRefs } from 'pinia'
import ApiFailure from '@/components/ApiFailure.vue'
import AppButton from '@/components/base/AppButton.vue'
import DataTable from '@/components/base/DataTable.vue'
import LoadingLine from '@/components/base/LoadingLine.vue'
import { useLabStore } from '@/stores/lab_store'

/**
 * The registry of models and parameters (the operator's 53.a, 30 Nov): where a reader ran, which model with which weights,
 * and every parameter set it was run with. Three tabs, the prompts view's own: Parameter sets, each a row of its version,
 * state, model, host, cells, groups and decision that folds open to its runtime, parameters, stages, limits and run; the
 * Models, and the Hosts, each with the fields the registry gives it. A set links to the groups its cells' readings belong
 * to; `?set=<version>` opens and marks one, as a Lab row's version asks. Every word is the registry's, served by the API.
 */
const store = useLabStore()
const { models, modelsError: error } = storeToRefs(store)
const route = useRoute()
onMounted(() => { void store.loadModels() })

type Tab = 'sets' | 'models' | 'hosts'
const picked = ref<Tab>('sets')
const tabs = computed(() => [
  { key: 'sets' as const, label: 'Parameter sets', count: models.value?.parameter_sets.length ?? 0 },
  { key: 'models' as const, label: 'Models', count: models.value?.models.length ?? 0 },
  { key: 'hosts' as const, label: 'Hosts', count: models.value?.hosts.length ?? 0 },
])

// the set a link asks for, opened and marked; any other opened by a click on its row
const chosen = computed(() => (typeof route.query.set === 'string' ? route.query.set : null))
const open = ref(new Set<string>())
watch(chosen, set => {
  if (!set) return
  picked.value = 'sets'
  open.value = new Set([...open.value, set])
}, { immediate: true })
function toggle(version: string): void {
  const next = new Set(open.value)
  if (next.has(version)) next.delete(version)
  else next.add(version)
  open.value = next
}
</script>

<template>
  <section class="models-view" data-part="models-view">
    <h1 class="view-title">Models</h1>
    <ApiFailure v-if="error" :error="error" @retry="store.loadModels()" />
    <LoadingLine v-else-if="!models" />
    <template v-else>
      <div class="tabs" role="tablist" aria-label="The registry's parts">
        <AppButton
          v-for="one in tabs"
          :key="one.key"
          size="compact"
          role="tab"
          :aria-selected="picked === one.key ? 'true' : 'false'"
          :marked="picked === one.key"
          :data-tab="one.key"
          @click="picked = one.key"
        >
          {{ one.label }} <span class="tab-count">{{ one.count }}</span>
        </AppButton>
      </div>

      <DataTable
        v-if="picked === 'sets'"
        role="tabpanel"
        table-class="parameter-sets ruled"
        fixed
        :columns="[{ width: '15rem' }, { width: '7rem' }, { width: '14rem' }, { width: '9rem' }, { width: '12rem' }, {}, { width: '14rem' }]"
        min-width="72rem"
        data-panel="sets"
      >
        <template #head>
          <tr>
            <th>Version</th>
            <th>State</th>
            <th>Model</th>
            <th>Host</th>
            <th>Cells</th>
            <th>Groups</th>
            <th>Decision</th>
          </tr>
        </template>
        <tbody v-for="set in models.parameter_sets" :key="set.version" :data-set="set.version" :class="{ chosen: set.version === chosen }">
          <tr class="set-row">
            <td>
              <button
                type="button"
                class="fold-mark"
                :aria-expanded="open.has(set.version) ? 'true' : 'false'"
                :aria-label="open.has(set.version) ? 'fold its parameters' : 'open its parameters'"
                data-part="fold-set"
                @click="toggle(set.version)"
              >{{ open.has(set.version) ? '▾' : '▸' }}</button>
              <span class="set-version">{{ set.version }}</span>
            </td>
            <td :data-state="set.state">{{ set.state }}</td>
            <td>{{ set.model ?? '' }}</td>
            <td>{{ set.host ?? '' }}</td>
            <td>{{ set.used_by_cells.join(', ') }}</td>
            <td>
              <span v-for="(group, at) in set.groups" :key="group.group_id">
                <RouterLink :to="{ name: 'group', params: { kb: group.knowledge_base, group: group.group_id } }" data-part="set-group">{{ group.name }}</RouterLink><span v-if="at < set.groups.length - 1">, </span>
              </span>
            </td>
            <td class="secondary">{{ set.decision ?? '' }}</td>
          </tr>
          <tr v-if="open.has(set.version)" class="set-details" data-part="set-details">
            <td colspan="7">
              <dl class="set-facts">
                <template v-if="set.runtime">
                  <dt>runtime</dt>
                  <dd>{{ set.runtime }}</dd>
                </template>
                <template v-for="row in set.parameters" :key="`p-${row.label}`">
                  <dt>{{ row.label }}</dt>
                  <dd>{{ row.value }}</dd>
                </template>
                <template v-for="(stage, at) in set.stages" :key="`s-${at}`">
                  <dt>stage: {{ stage.stage }}</dt>
                  <dd>{{ [stage.model ?? 'code', stage.what].filter(Boolean).join(' · ') }}</dd>
                </template>
                <template v-for="(limit, at) in set.limits" :key="`l-${at}`">
                  <dt>limit</dt>
                  <dd>{{ limit }}</dd>
                </template>
                <template v-if="set.run">
                  <dt>run</dt>
                  <dd>{{ set.run }}</dd>
                </template>
              </dl>
            </td>
          </tr>
        </tbody>
      </DataTable>

      <DataTable v-else-if="picked === 'models'" role="tabpanel" table-class="models ruled" fixed :columns="[{ width: '16rem' }, { width: '12rem' }, { width: '9rem' }, {}]" data-panel="models">
        <template #head>
          <tr>
            <th>Model</th>
            <th>Vendor</th>
            <th>Licence</th>
            <th>Details</th>
          </tr>
        </template>
        <tbody>
          <tr v-for="model in models.models" :key="model.id" :data-model="model.id">
            <td>{{ model.id }}</td>
            <td>{{ model.vendor ?? '' }}</td>
            <td>{{ model.licence ?? 'not known' }}</td>
            <td>
              <dl class="set-facts">
                <template v-for="row in model.rows" :key="row.label">
                  <dt>{{ row.label }}</dt>
                  <dd>{{ row.value }}</dd>
                </template>
              </dl>
            </td>
          </tr>
        </tbody>
      </DataTable>

      <DataTable v-else role="tabpanel" table-class="hosts ruled" fixed :columns="[{ width: '16rem' }, { width: '12rem' }, {}]" data-panel="hosts">
        <template #head>
          <tr>
            <th>Host</th>
            <th>Kind</th>
            <th>Details</th>
          </tr>
        </template>
        <tbody>
          <tr v-for="host in models.hosts" :key="host.id" :data-host="host.id">
            <td>{{ host.id }}</td>
            <td>{{ host.kind ?? '' }}</td>
            <td>
              <dl class="set-facts">
                <template v-for="row in host.rows" :key="row.label">
                  <dt>{{ row.label }}</dt>
                  <dd>{{ row.value }}</dd>
                </template>
              </dl>
            </td>
          </tr>
        </tbody>
      </DataTable>
    </template>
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
.set-facts dt {
  color: var(--color-text-secondary);
}

/* a set's fields, label and value in two columns, as a hover card's rows */
.set-facts {
  display: grid;
  grid-template-columns: max-content minmax(0, 1fr);
  gap: 0 var(--space-md);
}

/* the fold's mark, a control in its own fixed place at the row's start */
.fold-mark {
  width: 1.5em;
  border: none;
  background: none;
  color: var(--color-accent);
}

/* the set a link asked for, marked as the prompts view marks its version */
tbody.chosen .set-row {
  box-shadow: inset 2px 0 0 var(--color-accent);
}
</style>
