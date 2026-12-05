<script setup lang="ts">
import AppIcon from '@/components/base/AppIcon.vue'
import HoverCard from '@/components/base/HoverCard.vue'
import { counted } from '@/counted'
import type { HtmlSection } from '@/types/api/html_types'

type Chunk = HtmlSection['chunks'][number]

/**
 * What the search holds of a section (the operator's 6.a; 83.a's addendum for an EPUB section): its text as the index holds
 * it, chunk by chunk, each in a fine box with its id, its characters in the section's text and the characters it shares with
 * the chunk before, marked as such; a chunk the API did not find in the section's text says so. Where the index holds none,
 * the API's reason stands instead. Shared by the HTML and the EPUB sections, one look for one kind of thing (221.a). The
 * pointer on a chunk says so (86.a), and the view outlines the blocks it holds; the chunks `lit` stand outlined.
 */
defineProps<{
  chunks: Chunk[]
  characters: number  // the section's text as indexed
  notFound?: number | null
  whyNot?: string | null
  lit?: number[]  // the chunks to outline: the one under the pointer, or those that hold the block under it (86.a)
}>()

const emit = defineEmits<{ point: [chunk: number | null] }>()

// A chunk's text in its paragraphs: the index joins a section's blocks with one '\n', drawn here as a paragraph break (the operator,
// 10 Nov: it read as one run). The characters it shares with the chunk before stay marked within them. Display only: the
// text and its offsets are the API's, unchanged.
function paragraphsOf(text: string, overlap: number): { shared: string, rest: string }[] {
  let at = 0
  return text.split('\n').map(line => {
    const cut = Math.max(0, Math.min(overlap, at + line.length) - at)
    at += line.length + 1
    return { shared: line.slice(0, cut), rest: line.slice(cut) }
  })
}
</script>

<template>
  <div class="chunks" data-part="chunks">
    <p v-if="whyNot" class="chunks-head" data-part="chunks-why-not">{{ whyNot }}</p>
    <template v-else>
      <p class="chunks-head">
        {{ counted(chunks.length, 'chunk') }} · {{ characters.toLocaleString('en') }} characters, as indexed
      </p>
      <p v-if="notFound" class="not-found" role="alert">
        <AppIcon name="status-error" /> {{ notFound }} of these chunks were not found in the section's text
      </p>
      <ol class="chunk-list">
        <li
          v-for="chunk in chunks"
          :key="chunk.id"
          class="chunk"
          :class="{ 'cover-lit': lit?.includes(chunk.number) }"
          :data-chunk="chunk.number"
          @mouseenter="emit('point', chunk.number)"
          @mouseleave="emit('point', null)"
        >
          <p class="chunk-head">
            <span>chunk {{ chunk.number }} of {{ chunks.length }}</span>
            <span class="chunk-id">{{ chunk.id }}</span>
            <span v-if="chunk.start !== null && chunk.end !== null">characters {{ chunk.start.toLocaleString('en') }}–{{ chunk.end.toLocaleString('en') }}</span>
            <span v-else class="missing">not found in the section's text</span>
            <HoverCard v-if="chunk.overlap" title="Shared with the chunk before" :rows="[{ label: 'characters', value: chunk.overlap.toLocaleString('en') }, { label: 'with', value: `chunk ${chunk.number - 1}` }]"><span class="shared-count">{{ chunk.overlap }} shared</span></HoverCard>
            <span v-if="chunk.tokens">{{ chunk.tokens }} tokens</span>
          </p>
          <div class="chunk-text">
            <p v-for="(paragraph, at) in paragraphsOf(chunk.text, chunk.overlap)" :key="at" class="paragraph"><span v-if="paragraph.shared" class="overlap">{{ paragraph.shared }}</span>{{ paragraph.rest }}</p>
          </div>
        </li>
      </ol>
    </template>
  </div>
</template>

<style scoped>
.chunks-head,
.chunk-head {
  color: var(--color-text-secondary);
  display: flex;
  flex-wrap: wrap;
  gap: var(--space-xs) var(--space-md);
}

.chunks-head {
  margin-bottom: var(--space-xs);
}

.not-found,
.missing {
  color: var(--color-error);
}

.not-found {
  display: flex;
  align-items: center;
  gap: var(--space-xs);
  margin-bottom: var(--space-sm);
}

/* every chunk in a fine box of its own, as the reading's blocks are */
.chunk-list {
  list-style: none;
  display: flex;
  flex-direction: column;
  gap: var(--space-xs);
}

.chunk {
  padding: var(--space-xs) var(--space-sm);
  border: 1px solid var(--color-row-rule);
}

.chunk-text {
  white-space: pre-wrap;
  word-break: break-word;
}

/* each '\n' of the indexed text a paragraph break, so the blocks the index joined read apart again */
.chunk-text .paragraph + .paragraph {
  margin-top: var(--space-sm);
}

/* a chunk boundary is structure, not a fault: the annotation role, dashed */
.overlap {
  text-decoration: underline dashed var(--color-annotation);
  text-underline-offset: 3px;
}
</style>
