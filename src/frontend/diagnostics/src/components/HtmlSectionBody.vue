<script setup lang="ts">
import { computed, ref, watch } from 'vue'
import ChunkList from '@/components/ChunkList.vue'
import SideBySide from '@/components/base/SideBySide.vue'
import { renderStripped } from '@/render_html'
import type { HtmlSection } from '@/types/api/html_types'
import { useCoverHover } from '@/use_cover_hover'

/**
 * One section of an HTML work beside its chunks (the operator's 6.a). On the left, the section's original as line 1's function
 * strips it from the raw file, sanitised again here (`render_html`), formulas typeset, images as their alt text. On the
 * right, its text as the index holds it, chunk by chunk, each in a fine box with its id, its characters in the section's
 * text and the characters it shares with the chunk before it, marked as such; a chunk the API did not find in the
 * section's text says so. A heading the loader drops as noise shows its original and says it has no chunks. What the
 * dashed text means stands in the view's hint; "N shared" says in its card how much and with which chunk (203.a).
 *
 * The pointer on a chunk outlines the blocks of the original it holds, on a block the chunks that hold it (86.a). Each block
 * of the original names its chunks as the API marked it (`data-chunks`); the original is the API's HTML, so its blocks are
 * found where the pointer is and outlined by their class, not drawn by this component.
 */
const props = defineProps<{
  section: HtmlSection
}>()

const original = computed(() => renderStripped(props.section.original))
const pane = ref<HTMLElement | null>(null)
const { pointedChunk, pointedBlock, litChunks, pointChunk, pointBlock, blockLit, clear } = useCoverHover()

function blocksOf(element: HTMLElement): HTMLElement[] {
  return [...element.querySelectorAll<HTMLElement>('[data-chunks]')]
}

function chunksOf(block: HTMLElement): number[] {
  return (block.dataset.chunks ?? '').split(' ').filter(Boolean).map(Number)
}

// the block under the pointer, its place among the original's blocks its key
function over(event: MouseEvent): void {
  const block = pane.value ? (event.target as Element).closest<HTMLElement>('[data-chunks]') : null
  if (!pane.value || !block || !pane.value.contains(block)) {
    if (pointedBlock.value) pointBlock(null)
    return
  }
  const key = String(blocksOf(pane.value).indexOf(block))
  if (pointedBlock.value?.key !== key) pointBlock({ key, chunks: chunksOf(block) })
}

// outlined by their class once the original stands, again whenever the pointer moves or the original is drawn anew
watch([pointedChunk, pointedBlock, original], () => {
  if (!pane.value) return
  blocksOf(pane.value).forEach((block, at) => block.classList.toggle('cover-lit', blockLit(chunksOf(block), String(at))))
}, { flush: 'post' })

watch(() => props.section.label, clear)
</script>

<template>
  <SideBySide>
    <div class="original">
      <p v-if="!section.original" class="pending">{{ section.original_why_not ?? 'No original of this section.' }}</p>
      <!-- eslint-disable-next-line vue/no-v-html -- line 1's allow-listed HTML, sanitised again in render_html -->
      <div v-else ref="pane" class="stripped" data-part="original" @mouseover="over" @mouseleave="pointBlock(null)" v-html="original" />
    </div>
    <!-- a heading dropped as noise is in no index: it says so where the chunks would stand -->
    <ChunkList
      :chunks="section.chunks"
      :characters="section.text.length"
      :not-found="section.not_found"
      :why-not="section.dropped ? 'Dropped as noise: not indexed, so no chunks. Its text never stands in a search answer.' : null"
      :lit="litChunks"
      @point="pointChunk"
    />
  </SideBySide>
</template>

<style scoped>
.pending {
  color: var(--color-text-secondary);
}

/* the stripped original: plain prose, its headings and tables quiet, an image as its alt text */
.stripped {
  line-height: 1.6;
}

.stripped :deep(h1),
.stripped :deep(h2),
.stripped :deep(h3),
.stripped :deep(h4),
.stripped :deep(h5),
.stripped :deep(h6) {
  margin: 0 0 var(--space-xs);
}

.stripped :deep(p),
.stripped :deep(ul),
.stripped :deep(ol),
.stripped :deep(dl),
.stripped :deep(pre),
.stripped :deep(blockquote),
.stripped :deep(table) {
  margin-bottom: var(--space-sm);
}

.stripped :deep(ul),
.stripped :deep(ol) {
  padding-left: var(--space-lg);
}

.stripped :deep(table) {
  border-collapse: collapse;
}

.stripped :deep(th),
.stripped :deep(td) {
  border: 1px solid var(--color-border);
  padding: 2px var(--space-sm);
  vertical-align: top;
}

.stripped :deep(pre) {
  white-space: pre-wrap;
}

.stripped :deep(a) {
  color: var(--color-accent);
}

.stripped :deep(span[data-image])::before {
  content: '[image: ' attr(data-image) ']';
  color: var(--color-text-secondary);
}

/* a formula of the original, typeset: a block one stands on a line of its own and scrolls sideways when wide */
.stripped :deep(span[data-display='block']) {
  display: block;
  overflow-x: auto;
  margin: var(--space-xs) 0;
}
</style>
