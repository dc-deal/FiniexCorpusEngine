<script setup lang="ts">
import { computed, ref, watch } from 'vue'
import { storeToRefs } from 'pinia'
import { epubImageUrl } from '@/api/api_client'
import AnalysisSection from '@/components/base/AnalysisSection.vue'
import ApiFailure from '@/components/ApiFailure.vue'
import AppButton from '@/components/base/AppButton.vue'
import ChunkList from '@/components/ChunkList.vue'
import EpubBlocks from '@/components/EpubBlocks.vue'
import KnowledgeBaseMark from '@/components/KnowledgeBaseMark.vue'
import LoadingLine from '@/components/base/LoadingLine.vue'
import PagerLinks from '@/components/base/PagerLinks.vue'
import RecordZone from '@/components/base/RecordZone.vue'
import SectionRecord from '@/components/SectionRecord.vue'
import SideBySide from '@/components/base/SideBySide.vue'
import { useEpubStore } from '@/stores/epub_store'
import { useCoverHover } from '@/use_cover_hover'
import { useViewName } from '@/view_name'
import type { KnowledgeBase } from '@/types/api/source_types'

/**
 * One section of a licensed EPUB work (decision 123.a, the operator's P1.a) as the librarian serves it, `s12` as a search hit
 * names it, in the PDF page's layout (the operator's 83.a addendum, 5 Dec: "every non-PDF layout as close to the PDF layout
 * as it can be"; decision 183). Its record in the standard width: the trail, its neighbours, its heading path and place,
 * and the rows a section has, born digital and read by no model, said once. Below, under the analysis's own heading, the
 * analysis alone in the wide container, two panes as on a PDF page: on the left the section as the book sets it (its typed
 * blocks, 83.a), where a page shows its image, with its raw text a switch away (the readable view never replaces the raw
 * one); on the right what the search holds of it, its chunks, where a page shows its reading. The images come from the
 * EPUB's own zip through the API, never extracted. The text is the book's, so it never leaves this machine: no screenshot,
 * test or file holds it. The pointer on a chunk outlines the blocks it holds, on a block the chunks that hold it (86.a), as a
 * PDF page frames a block's box on its image.
 */
const props = defineProps<{
  kb: KnowledgeBase
  work: string
  section: string
  block?: number | null  // the block a link into the book led to (88.a)
}>()

const store = useEpubStore()
const { sectionError } = storeToRefs(store)
const { litChunks, pointChunk, pointBlock, blockLit, clear } = useCoverHover()

watch(() => [props.kb, props.work, props.section] as const, ([kb, work, section]) => {
  clear()
  void store.loadSection(kb, work, section)
}, { immediate: true })

const shown = computed(() => store.sectionOf(props.kb, props.work, props.section))
useViewName(() => (shown.value ? `${shown.value.work_title} ${shown.value.label}` : null))

// readable, the book's blocks, where the API gives them; raw, the text in its runs with its line breaks, always a switch away
const asked = ref<'readable' | 'raw'>('readable')
const mode = computed(() => (shown.value?.blocks ? asked.value : 'raw'))

// the block a link led to (88.a), brought into view once the section stands, and outlined by EpubBlocks; the page scrolls,
// nothing moves
const bookPane = ref<HTMLElement | null>(null)
watch([shown, () => props.block, mode], () => {
  if (props.block == null || !shown.value) return
  bookPane.value?.querySelector<HTMLElement>(`[data-blocks~="${props.block}"]`)?.scrollIntoView({ block: 'center' })
}, { flush: 'post' })

function neighbour(label: string | null | undefined) {
  return label ? { to: { name: 'epub-section', params: { kb: props.kb, work: props.work, section: label } }, label } : null
}
</script>

<template>
  <section class="epub-section">
    <!-- the record in the standard width, the analysis below it alone wide (decision 183), as a PDF page's -->
    <RecordZone>
      <p class="trail">
        <RouterLink to="/sources">Sources</RouterLink>
        <span aria-hidden="true">›</span>
        <RouterLink :to="{ name: 'epub-work', params: { kb, work } }">{{ shown?.work_title ?? work }}</RouterLink>
        <KnowledgeBaseMark :kb="kb" />
      </p>
      <ApiFailure v-if="sectionError" :error="sectionError" @retry="store.loadSection(kb, work, section)" />
      <LoadingLine v-else-if="!shown" />
      <template v-else>
        <PagerLinks :previous="neighbour(shown.previous)" :next="neighbour(shown.next)" label="Previous and next section" />
        <h1 class="view-title" data-part="heading-path">{{ shown.heading_path || shown.work_title }}</h1>
        <p class="place" data-part="place">{{ shown.label }}<template v-if="shown.place"> · {{ shown.place }}</template></p>
        <!-- a section is born digital and read by no model, said once, and its own ladder (V2.a) -->
        <SectionRecord :ladder="shown.ladder" />
      </template>
    </RecordZone>

    <!-- the analysis (183): the section as the book sets it beside what the search holds of it, the one part that takes the
         wide container; on a narrow screen one above the other -->
    <AnalysisSection v-if="shown && !sectionError">
      <template #hint>
        <span class="analysis-hint">the section as the book sets it, beside the chunks the search holds of it; the pointer on one outlines the other</span>
      </template>
      <SideBySide>
        <div ref="bookPane" class="book-pane" data-part="book-pane">
          <div v-if="shown.blocks" class="mode">
            <AppButton size="compact" :active="mode === 'readable'" data-mode="readable" @click="asked = 'readable'">readable</AppButton>
            <AppButton size="compact" :active="mode === 'raw'" data-mode="raw" @click="asked = 'raw'">raw</AppButton>
          </div>
          <EpubBlocks
            v-if="mode === 'readable' && shown.blocks"
            :groups="shown.blocks"
            :kb="kb"
            :work="work"
            :lit="blockLit"
            :target="block"
            @point="pointBlock"
          />
          <!-- the text in its runs, its line breaks kept; an image where its mark stood, inline in its line or a block of its own -->
          <div v-else class="section-text" data-part="section-text">
            <template v-for="(part, at) in shown.parts" :key="at">
              <span v-if="part.kind === 'text'" class="text-run">{{ part.text }}</span>
              <img
                v-else-if="part.image && part.image.inline"
                class="inline-image"
                data-part="inline-image"
                :src="epubImageUrl(kb, work, part.image.href)"
                :alt="part.image.alt"
                loading="lazy"
              >
              <figure v-else-if="part.image" class="block-image" data-part="block-image">
                <img :src="epubImageUrl(kb, work, part.image.href)" :alt="part.image.alt" loading="lazy">
              </figure>
            </template>
          </div>
        </div>
        <ChunkList
          :chunks="shown.chunks ?? []"
          :characters="shown.indexed_characters ?? 0"
          :not-found="shown.not_found"
          :why-not="shown.chunks ? null : shown.chunks_why_not ?? 'the private index holds no chunk of this section'"
          :lit="litChunks"
          @point="pointChunk"
        />
      </SideBySide>
    </AnalysisSection>
  </section>
</template>

<style scoped>
.trail {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  gap: var(--space-sm);
}

.trail a {
  color: var(--color-accent);
  text-decoration: none;
}

.trail a:hover {
  text-decoration: underline;
}

.place {
  margin-bottom: var(--space-md);
  color: var(--color-text-secondary);
  overflow-wrap: anywhere;
}

.analysis-hint {
  font-weight: normal;
  color: var(--color-text-secondary);
}

.mode {
  display: flex;
  gap: var(--space-xs);
  margin-bottom: var(--space-sm);
}

/* the book's text as the librarian holds it: its line breaks are its paragraphs */
.section-text {
  max-width: 80ch;
  white-space: pre-wrap;
  overflow-wrap: break-word;
}

/* an inline image sits on the line, as tall as a line may grow for a formula, never wider than the column; on a light
   ground, since a formula image is most often black on a transparent one and would vanish on the dark theme */
.inline-image {
  max-width: 100%;
  vertical-align: middle;
  background-color: #ffffff;
}

/* an image on its own: a block, on a light ground as the book prints it, never wider than the column */
.block-image {
  margin: var(--space-sm) 0;
}

.block-image img {
  display: block;
  max-width: 100%;
  height: auto;
  background-color: #ffffff;
}
</style>
