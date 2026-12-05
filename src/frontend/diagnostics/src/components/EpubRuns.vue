<script setup lang="ts">
import { epubImageUrl } from '@/api/api_client'
import MathTex from '@/components/reading/MathTex.vue'
import type { EpubSection } from '@/types/api/epub_types'
import type { KnowledgeBase } from '@/types/api/source_types'

type Run = NonNullable<EpubSection['blocks']>[number]['lines'][number]['runs'][number]

/**
 * A line's runs as the book sets them (83.a): bold, italic, superscript, subscript and code as their own elements, built from
 * text, never from the book's markup (its text is untrusted input); an image where its mark stands, inline in the line; a
 * formula the publisher keeps as MathML (84.a), its LaTeX typeset by KaTeX with `trust` off, in the line or displayed, as a
 * PDF page's reading sets its formulas.
 */
defineProps<{
  runs: Run[]
  kb: KnowledgeBase
  work: string
}>()
</script>

<template>
  <template v-for="(run, at) in runs" :key="at">
    <img v-if="run.image" class="inline-image" data-part="inline-image" :src="epubImageUrl(kb, work, run.image.href)" :alt="run.image.alt" loading="lazy">
    <strong v-else-if="run.style === 'bold'">{{ run.text }}</strong>
    <em v-else-if="run.style === 'italic'">{{ run.text }}</em>
    <sup v-else-if="run.style === 'sup'">{{ run.text }}</sup>
    <sub v-else-if="run.style === 'sub'">{{ run.text }}</sub>
    <code v-else-if="run.style === 'code'">{{ run.text }}</code>
    <MathTex v-else-if="run.style === 'math'" data-part="formula" :latex="run.text ?? ''" :display="run.display ?? false" />
    <template v-else>{{ run.text }}</template>
  </template>
</template>

<style scoped>
/* an inline image, an inline formula most often, set on the line's text */
.inline-image {
  max-width: 100%;
  vertical-align: middle;
  background-color: #ffffff;
}

/* code at the one size, told by its surface (one size for every text; only sub and sup keep their own) */
code {
  font: inherit;
  background-color: var(--color-bg-elevated);
  padding: 0 2px;
}
</style>
