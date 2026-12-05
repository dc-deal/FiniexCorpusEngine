<script setup lang="ts">
import { epubImageUrl } from '@/api/api_client'
import EpubList from '@/components/EpubList.vue'
import EpubRuns from '@/components/EpubRuns.vue'
import type { EpubSection } from '@/types/api/epub_types'
import type { KnowledgeBase } from '@/types/api/source_types'
import type { PointedBlock } from '@/use_cover_hover'

type Group = NonNullable<EpubSection['blocks']>[number]

/**
 * An EPUB section as the book sets it (the operator's 83.a, 5 Dec: "EPUB more readable, for the eye"): the core's typed
 * blocks, gathered by the API, each in its own element. A paragraph with its spacing; a list as one list, numbered where
 * the book's is, a list inside an item set inside it (`EpubList`); rows as one table, header cells as headers, column and
 * row spans honoured; a quote set in; code at the one size on its own surface, its lines and indentation as set; a caption
 * quieter; terms and definitions as a term list; an image at its mark, inline in its line or a
 * figure of its own with its alt text. Every element is built from text: the book's text is untrusted input and never
 * reaches the page as markup. The raw text stays a switch away, in the view.
 *
 * Each block names the chunks the API says hold it (86.a): a line of a list, a table or a term list its own, a block drawn
 * as one (a paragraph, a code block, a figure) its group's. The pointer on it says so, and `lit` says which to outline. Each
 * names its blocks in the core's order too (88.a), so a link into the book finds its target, and the `target` block is
 * outlined as a chunk's blocks are.
 */
const props = defineProps<{
  groups: Group[]
  kb: KnowledgeBase
  work: string
  lit?: (chunks: number[] | null | undefined, key: string) => boolean
  target?: number | null  // the block a link led to (88.a)
}>()

const emit = defineEmits<{ point: [block: PointedBlock | null] }>()

// a block's chunks and its blocks on the element, its outline, and the pointer on it said; `key` its place, a group's or a
// line's in it, `blocks` its lines' places in the core's order
function cover(chunks: number[] | null | undefined, key: string, blocks: (number | null | undefined)[] = []) {
  const placed = blocks.filter((block): block is number => typeof block === 'number')
  return {
    'class': { 'cover-lit': props.lit?.(chunks, key) ?? false, 'block-target': props.target != null && placed.includes(props.target) },
    'data-chunks': chunks?.length ? chunks.join(' ') : undefined,
    'data-blocks': placed.length ? placed.join(' ') : undefined,
    'onMouseenter': () => emit('point', chunks?.length ? { key, chunks } : null),
    'onMouseleave': () => emit('point', null),
  }
}
</script>

<template>
  <div class="epub-blocks" data-part="epub-blocks">
    <template v-for="(group, at) in groups" :key="at">
      <p v-if="group.kind === 'paragraph'" class="block-paragraph" data-kind="paragraph" v-bind="cover(group.chunks, `g${at}`, group.lines.map(line => line.block))">
        <EpubRuns :runs="group.lines[0]?.runs ?? []" :kb="kb" :work="work" />
      </p>
      <blockquote v-else-if="group.kind === 'quote'" class="block-quote" data-kind="quote" v-bind="cover(group.chunks, `g${at}`, group.lines.map(line => line.block))">
        <EpubRuns :runs="group.lines[0]?.runs ?? []" :kb="kb" :work="work" />
      </blockquote>
      <pre v-else-if="group.kind === 'code'" class="block-code" data-kind="code" v-bind="cover(group.chunks, `g${at}`, group.lines.map(line => line.block))"><template v-for="(line, row) in group.lines" :key="row"><EpubRuns :runs="line.runs" :kb="kb" :work="work" /><template v-if="row < group.lines.length - 1">{{ '\n' }}</template></template></pre>
      <p v-else-if="group.kind === 'caption'" class="block-caption" data-kind="caption" v-bind="cover(group.chunks, `g${at}`, group.lines.map(line => line.block))">
        <EpubRuns :runs="group.lines[0]?.runs ?? []" :kb="kb" :work="work" />
      </p>
      <figure v-else-if="group.kind === 'image' && group.lines[0]?.image" class="block-image" data-kind="image" v-bind="cover(group.chunks, `g${at}`, group.lines.map(line => line.block))">
        <img :src="epubImageUrl(kb, work, group.lines[0].image.href)" :alt="group.lines[0].image.alt" loading="lazy">
        <figcaption v-if="group.lines[0].image.alt">{{ group.lines[0].image.alt }}</figcaption>
      </figure>
      <EpubList v-else-if="group.kind === 'list'" data-kind="list" :lines="group.lines" :numbered="Boolean(group.numbered)" :at="`g${at}`" :kb="kb" :work="work" :cover="cover" />
      <div v-else-if="group.kind === 'table'" class="block-table scroll-x" data-kind="table">
        <table>
          <tbody>
            <tr v-for="(line, row) in group.lines" :key="row" v-bind="cover(line.chunks, `g${at}.${row}`, [line.block])">
              <component
                :is="cell.header ? 'th' : 'td'"
                v-for="(cell, column) in line.cells ?? []"
                :key="column"
                :colspan="cell.colspan > 1 ? cell.colspan : undefined"
                :rowspan="cell.rowspan > 1 ? cell.rowspan : undefined"
              >
                <EpubRuns :runs="cell.runs" :kb="kb" :work="work" />
              </component>
            </tr>
          </tbody>
        </table>
      </div>
      <dl v-else-if="group.kind === 'terms'" class="block-terms" data-kind="terms">
        <template v-for="(line, row) in group.lines" :key="row">
          <dt v-if="line.kind === 'term'" v-bind="cover(line.chunks, `g${at}.${row}`, [line.block])"><EpubRuns :runs="line.runs" :kb="kb" :work="work" /></dt>
          <dd v-else v-bind="cover(line.chunks, `g${at}.${row}`, [line.block])"><EpubRuns :runs="line.runs" :kb="kb" :work="work" /></dd>
        </template>
      </dl>
    </template>
  </div>
</template>

<style scoped>
/* the book's text held to a line a person reads at once, its blocks apart by a line's space */
.epub-blocks {
  max-width: 80ch;
  line-height: 1.6;
}

.epub-blocks > * + * {
  margin-top: var(--space-sm);
}

.block-quote {
  padding-left: var(--space-md);
  border-left: 2px solid var(--color-border);
  color: var(--color-text-secondary);
}

.block-code {
  white-space: pre-wrap;
  font: inherit;
  padding: var(--space-xs) var(--space-sm);
  background-color: var(--color-bg-elevated);
}

.block-caption {
  color: var(--color-text-secondary);
}

.block-table table {
  border-collapse: collapse;
}

.block-table th,
.block-table td {
  border: 1px solid var(--color-border);
  padding: 2px var(--space-sm);
  vertical-align: top;
  text-align: left;
}

.block-table th {
  font-weight: bold;
}

.block-terms dt {
  font-weight: bold;
}

.block-terms dd {
  margin-left: var(--space-lg);
}

.block-image img {
  display: block;
  max-width: 100%;
  height: auto;
  background-color: #ffffff;
}

.block-image figcaption {
  color: var(--color-text-secondary);
}
</style>
