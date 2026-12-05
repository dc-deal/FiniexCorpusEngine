<script setup lang="ts">
import { ref, watch } from 'vue'
import { workCoverUrl } from '@/api/api_client'
import HoverCard from '@/components/base/HoverCard.vue'
import type { KnowledgeBase } from '@/types/api/source_types'

/**
 * A work's cover at the start of its row in Sources (the operator's 89.a, 5 Dec): a thumbnail as tall as the row's two lines,
 * in a box of its own size from the first frame, so a cover arriving moves nothing; large in a card under the pointer, as the
 * row's own card is. Where the API can make none (a web page, a source file) or makes none (a file with no picture), the same
 * box stands empty and framed, a placeholder. The cover is the core's, made once per version of the file.
 */
const props = defineProps<{
  kb: KnowledgeBase
  workId: string
  title: string
  cover: boolean | null | undefined
}>()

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
  <span v-else class="cover-thumb cover-placeholder" data-part="cover-placeholder" aria-hidden="true" />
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

.cover-placeholder {
  border: 1px solid var(--color-border);
}

/* in the card at the size the core made it, never wider than the card */
.cover-large {
  display: block;
  max-width: 100%;
  height: auto;
  margin-bottom: var(--space-xs);
}
</style>
