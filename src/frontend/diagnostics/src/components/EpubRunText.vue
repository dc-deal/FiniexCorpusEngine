<script setup lang="ts">
import HoverCard from '@/components/base/HoverCard.vue'
import MathTex from '@/components/reading/MathTex.vue'
import type { EpubSection } from '@/types/api/epub_types'

type Run = NonNullable<EpubSection['blocks']>[number]['lines'][number]['runs'][number]

/**
 * One run's text in its style (83.a): bold, italic, superscript, subscript and code as their own elements, built from text,
 * never from the book's markup; a formula the publisher keeps as MathML (84.a), its LaTeX typeset by KaTeX with `trust` off,
 * in the line or displayed. `EpubRuns` sets it, inside a link where the run leads somewhere in the book (88.a).
 *
 * A formula read from its image (84.a step 2), where the book keeps no MathML, is told apart from the publisher's quietly: a
 * dotted edge in the annotation role, which marks what differs from the source as it stands, and a card under the pointer that
 * says where it came from and how it was confirmed.
 */
defineProps<{
  run: Run
}>()

const READ_ROWS = [
  { label: 'source', value: 'read from its image by two local readers' },
  { label: 'confirmed', value: 'by their agreement or by the formula judge' },
]
</script>

<template>
  <strong v-if="run.style === 'bold'">{{ run.text }}</strong>
  <em v-else-if="run.style === 'italic'">{{ run.text }}</em>
  <sup v-else-if="run.style === 'sup'">{{ run.text }}</sup>
  <sub v-else-if="run.style === 'sub'">{{ run.text }}</sub>
  <code v-else-if="run.style === 'code'">{{ run.text }}</code>
  <HoverCard
    v-else-if="run.style === 'math' && run.read"
    class="formula-read"
    :class="{ display: run.display }"
    data-part="formula-read"
    title="A formula read from its image"
    :rows="READ_ROWS"
  >
    <MathTex data-part="formula" :latex="run.text ?? ''" :display="run.display ?? false" />
  </HoverCard>
  <MathTex v-else-if="run.style === 'math'" data-part="formula" :latex="run.text ?? ''" :display="run.display ?? false" />
  <template v-else>{{ run.text }}</template>
</template>

<style scoped>
/* code at the one size, told by its surface (one size for every text; only sub and sup keep their own) */
code {
  font: inherit;
  background-color: var(--color-bg-elevated);
  padding: 0 2px;
}

/* a formula read from its image: a dotted edge in the annotation role beneath it in the line, beside it where it is displayed */
.formula-read.hover-card-host {
  border-bottom: 1px dotted var(--color-annotation);
}

.formula-read.display.hover-card-host {
  display: block;
  border-bottom: none;
  border-left: 2px dotted var(--color-annotation);
  padding-left: var(--space-xs);
}
</style>
