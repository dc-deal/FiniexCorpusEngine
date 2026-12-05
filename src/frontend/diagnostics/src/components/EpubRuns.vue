<script setup lang="ts">
import { epubImageUrl } from '@/api/api_client'
import EpubRunText from '@/components/EpubRunText.vue'
import HoverCard from '@/components/base/HoverCard.vue'
import type { EpubSection } from '@/types/api/epub_types'
import type { KnowledgeBase } from '@/types/api/source_types'

type Run = NonNullable<EpubSection['blocks']>[number]['lines'][number]['runs'][number]
type Link = NonNullable<Run['link']>

/**
 * A line's runs as the book sets them (83.a): each in its style (`EpubRunText`), built from text, never from the book's markup
 * (its text is untrusted input); an image where its mark stands, inline in the line. A run inside a link into the book
 * (88.a) is a link to the section and block it names, which the section's view brings into view and outlines; a note's mark
 * holds its note's text in a card under the pointer, as the operator asked of a mark on 5 Dec ("a reference to 11: where
 * to?"). A link to the web is no link here: the core gives it none.
 */
const props = defineProps<{
  runs: Run[]
  kb: KnowledgeBase
  work: string
}>()

function linkTo(link: Link) {
  return { name: 'epub-section', params: { kb: props.kb, work: props.work, section: link.label }, query: { block: String(link.block) } }
}
</script>

<template>
  <template v-for="(run, at) in runs" :key="at">
    <img v-if="run.image" class="inline-image" data-part="inline-image" :src="epubImageUrl(kb, work, run.image.href)" :alt="run.image.alt" loading="lazy">
    <HoverCard v-else-if="run.link && run.note" :title="`Note ${run.text ?? ''}`" :rows="[{ label: 'leads to', value: run.link.label }]">
      <template #lead><span class="note-text" data-part="note-text">{{ run.note }}</span></template>
      <RouterLink :to="linkTo(run.link)" class="book-link" data-part="note-mark"><EpubRunText :run="run" /></RouterLink>
    </HoverCard>
    <RouterLink v-else-if="run.link" :to="linkTo(run.link)" class="book-link" data-part="book-link"><EpubRunText :run="run" /></RouterLink>
    <EpubRunText v-else :run="run" />
  </template>
</template>

<style scoped>
/* an inline image, an inline formula most often, set on the line's text */
.inline-image {
  max-width: 100%;
  vertical-align: middle;
  background-color: #ffffff;
}

/* a link into the book in the link's role, as every link of the view */
.book-link {
  color: var(--color-accent);
  text-decoration: none;
}

.book-link:hover {
  text-decoration: underline;
}

/* the note's text in its card, a paragraph of prose at the card's width */
.note-text {
  display: block;
  white-space: normal;
  margin-bottom: var(--space-xs);
}
</style>
