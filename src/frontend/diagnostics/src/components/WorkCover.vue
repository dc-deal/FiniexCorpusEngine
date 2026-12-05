<script setup lang="ts">
import { computed, ref, watch } from 'vue'
import { workCoverUrl } from '@/api/api_client'
import AppIcon from '@/components/base/AppIcon.vue'
import HoverCard from '@/components/base/HoverCard.vue'
import type { KnowledgeBase } from '@/types/api/source_types'

/**
 * A work's cover at the start of its row in Sources (the operator's 89.a, 5 Dec): a thumbnail as tall as the row's two lines,
 * in a box of its own size from the first frame, so a cover arriving moves nothing; large in a card under the pointer, as the
 * row's own card is. Where the API can make none (a web page, a source file) or makes none (a file with no picture), the same
 * box stands as a placeholder (the operator, 5 Dec: shaped, not an empty frame): a tile in the surface role with a quiet frame,
 * the format's glyph, a web page's, a source file's or a book's, and the title's first two letters beneath, at the one size;
 * no card, as there is nothing larger to show. The cover is the core's, made once per version of the file.
 */
const props = defineProps<{
  kb: KnowledgeBase
  workId: string
  title: string
  cover: boolean | null | undefined
  format?: string | null
}>()

// the placeholder's glyph by the work's format: a book where the file is a PDF or an EPUB whose file gave no picture
const glyph = computed(() => (props.format === 'html' ? 'format-html' : props.format === 'code' ? 'format-code' : 'format-book'))
// the title's first two letters, display only: the title is the API's
const letters = computed(() => props.title.replace(/[^\p{L}\p{N}]/gu, '').slice(0, 2))

// a cover the API answered none for, though the work's file is here: the placeholder stands in its place
const failed = ref(false)
watch(() => [props.kb, props.workId], () => {
  failed.value = false
})
</script>

<template>
  <HoverCard v-if="cover && !failed" class="cover-host" :title="title" :rows="[]">
    <img class="cover-thumb" data-part="cover" :src="workCoverUrl(kb, workId)" alt="" loading="lazy" @error="failed = true">
    <template #lead>
      <img class="cover-large" data-part="cover-large" :src="workCoverUrl(kb, workId)" :alt="`The cover of ${title}`">
    </template>
  </HoverCard>
  <span v-else class="cover-thumb cover-placeholder" data-part="cover-placeholder" :data-glyph="glyph" aria-hidden="true">
    <AppIcon :name="glyph" />
    <span class="placeholder-letters">{{ letters }}</span>
  </span>
</template>

<style scoped>
/* as tall as the row's title and id, two lines, and a book's proportion wide: the box stands before its picture arrives */
.cover-thumb {
  display: block;
  flex: none;
  height: 2lh;
  width: calc(2lh * 0.7);
  object-fit: contain;
  object-position: left top;
}

.cover-host.hover-card-host {
  display: block;
  flex: none;
}

/* a tile in the surface role, a quiet frame, the glyph above the letters, both in the colour of what stands beside */
.cover-placeholder {
  display: flex;
  flex-direction: column;
  align-items: center;
  justify-content: center;
  gap: 2px;
  overflow: hidden;
  color: var(--color-text-secondary);
  background-color: var(--color-bg-elevated);
  border: 1px solid var(--color-border);
}

/* tight on its own line only: the tile's height is two of the row's lines (`2lh`), so its own line height stays the row's */
.placeholder-letters {
  white-space: nowrap;
  line-height: 1;
}

/* in the card at the size the core made it, never wider than the card */
.cover-large {
  display: block;
  max-width: 100%;
  height: auto;
  margin-bottom: var(--space-xs);
}
</style>
