<script setup lang="ts">
import EpubRuns from '@/components/EpubRuns.vue'
import type { EpubSection } from '@/types/api/epub_types'
import type { KnowledgeBase } from '@/types/api/source_types'

type Line = NonNullable<EpubSection['blocks']>[number]['lines'][number]

/**
 * A list of an EPUB section as the book sets it, the list inside an item set inside that item (loader 4: the core says how
 * deep an item stands, the API serves the nesting), so the browser numbers and marks each list itself, as it does a nested
 * `<ol>` or `<ul>`; nothing is numbered here. An item's own text stands in a block of its own, which names the chunks that
 * hold it (86.a), so the pointer on an item is on that item and not on the list inside it.
 */
defineProps<{
  lines: Line[]
  numbered: boolean
  at: string  // the list's place in the section, the key its items' places build on
  kb: KnowledgeBase
  work: string
  cover: (chunks: number[] | null | undefined, key: string, blocks?: (number | null | undefined)[]) => Record<string, unknown>
}>()
</script>

<template>
  <component :is="numbered ? 'ol' : 'ul'" class="block-list">
    <li v-for="(line, row) in lines" :key="row">
      <div class="item" v-bind="cover(line.chunks, `${at}.${row}`, [line.block])"><EpubRuns :runs="line.runs" :kb="kb" :work="work" /></div>
      <EpubList v-if="line.items?.length" :lines="line.items" :numbered="Boolean(line.items_numbered)" :at="`${at}.${row}`" :kb="kb" :work="work" :cover="cover" />
    </li>
  </component>
</template>

<style scoped>
.block-list {
  padding-left: var(--space-lg);
}
</style>
