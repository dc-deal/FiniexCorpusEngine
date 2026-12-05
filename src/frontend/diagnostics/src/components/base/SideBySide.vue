<script setup lang="ts">
/**
 * The analysis's two panes (decision 183, the operator's 83.a addendum, 5 Dec: "every non-PDF layout as close to the PDF
 * layout as it can be"): on the left what the source is, a PDF page's image, an HTML section's original, an EPUB section
 * as the book sets it; on the right what was made of it, the page's reading, the chunks the search holds. Side by side,
 * each starting at the top, the same width; on a narrow screen one above the other. One component for every view of this
 * kind, never a copy per view.
 */
</script>

<template>
  <div class="side-by-side" data-part="side-by-side">
    <slot />
  </div>
</template>

<style scoped>
.side-by-side {
  display: grid;
  grid-template-columns: minmax(0, 1fr) minmax(0, 1fr);
  gap: var(--space-md);
  align-items: start;
}

@media (max-width: 900px) {
  .side-by-side {
    grid-template-columns: minmax(0, 1fr);
  }
}
</style>
