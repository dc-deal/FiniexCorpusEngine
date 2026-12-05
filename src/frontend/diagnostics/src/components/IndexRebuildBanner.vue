<script setup lang="ts">
import { computed, onBeforeUnmount, onMounted, ref } from 'vue'
import { getIndexRebuild } from '@/api/api_client'
import AppIcon from '@/components/base/AppIcon.vue'
import HoverCard from '@/components/base/HoverCard.vue'
import HumanTime from '@/components/base/HumanTime.vue'
import type { CardRow } from '@/components/base/card_row'
import type { IndexRebuild } from '@/types/api/app_types'

/**
 * A banner over the header while the private index is being rebuilt (the operator's 1.a, 5 Dec: "a clear message, in colour,
 * that does not shift the design"): its glyph, its words and the warning role, since when as a person reads a time, and how
 * many works the run writes. It stands over the header's free middle, taken out of its row, so nothing moves when it comes or
 * goes; its card says what changes meanwhile and which works. The API is asked every half minute, and the banner leaves by
 * itself when the run ends. Every figure is the API's.
 */
const ASK_EVERY_MS = 30_000

const state = ref<IndexRebuild | null>(null)

async function ask(): Promise<void> {
  try {
    state.value = await getIndexRebuild()
  } catch {
    // an answer that did not come leaves the banner as it stood, until the next ask
  }
}

let timer: ReturnType<typeof setInterval> | undefined
onMounted(() => {
  void ask()
  timer = setInterval(() => void ask(), ASK_EVERY_MS)
})
onBeforeUnmount(() => clearInterval(timer))

const rows = computed<CardRow[]>(() => (state.value
  ? [{ label: 'since', value: state.value.since, at: state.value.since },
      { label: 'works', value: state.value.works.join(', ') },
      { label: 'meanwhile', value: 'chunks and search results may change until it is done' }]
  : []))
</script>

<template>
  <HoverCard v-if="state" class="rebuild-banner" title="The private index is being rebuilt" :rows="rows">
    <span class="rebuild-strip" role="status" data-part="index-rebuild">
      <AppIcon name="index-rebuilding" class="rebuild-glyph" />
      <span>private index being rebuilt · since <HumanTime :at="state.since" /> · {{ state.works_said }}</span>
    </span>
  </HoverCard>
</template>

<style scoped>
/* over the header's free middle, out of its row: nothing beside it or below it moves when it comes or goes */
.rebuild-banner.hover-card-host {
  position: absolute;
  top: 50%;
  left: 50%;
  transform: translate(-50%, -50%);
  max-width: 40%;
  z-index: 2;
}

/* the warning role on its own surface, a glyph and words beside the colour; one line, cut with an ellipsis where the header
   is narrow, whole in its card */
.rebuild-strip {
  display: flex;
  align-items: center;
  gap: var(--space-xs);
  padding: 2px var(--space-sm);
  color: var(--color-warning);
  background-color: var(--color-bg-elevated);
  border: 1px solid var(--color-warning);
  white-space: nowrap;
  overflow: hidden;
  text-overflow: ellipsis;
}

.rebuild-strip > span {
  overflow: hidden;
  text-overflow: ellipsis;
}

/* the glyph turns while the run writes, still for a reader who asked for less motion */
.rebuild-glyph {
  flex: none;
  animation: rebuild-turn 2.4s linear infinite;
}

@keyframes rebuild-turn {
  to {
    transform: rotate(360deg);
  }
}

@media (prefers-reduced-motion: reduce) {
  .rebuild-glyph {
    animation: none;
  }
}
</style>
