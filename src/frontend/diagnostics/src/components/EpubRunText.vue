<script setup lang="ts">
import MathTex from '@/components/reading/MathTex.vue'
import type { EpubSection } from '@/types/api/epub_types'

type Run = NonNullable<EpubSection['blocks']>[number]['lines'][number]['runs'][number]

/**
 * One run's text in its style (83.a): bold, italic, superscript, subscript and code as their own elements, built from text,
 * never from the book's markup; a formula the publisher keeps as MathML (84.a), its LaTeX typeset by KaTeX with `trust` off,
 * in the line or displayed. `EpubRuns` sets it, inside a link where the run leads somewhere in the book (88.a).
 */
defineProps<{
  run: Run
}>()
</script>

<template>
  <strong v-if="run.style === 'bold'">{{ run.text }}</strong>
  <em v-else-if="run.style === 'italic'">{{ run.text }}</em>
  <sup v-else-if="run.style === 'sup'">{{ run.text }}</sup>
  <sub v-else-if="run.style === 'sub'">{{ run.text }}</sub>
  <code v-else-if="run.style === 'code'">{{ run.text }}</code>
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
</style>
