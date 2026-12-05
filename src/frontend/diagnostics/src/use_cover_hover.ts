import { computed, ref } from 'vue'

/** A block under the pointer: its place in its pane, and the chunks the API says hold it. */
export interface PointedBlock {
  key: string
  chunks: number[]
}

/**
 * The pointer between a section's two panes (the operator's 86.a, 5 Dec): on a chunk, every block of the book's pane it
 * holds is outlined, and the chunk itself; on a block, the chunks that hold it, and the block itself; off both, nothing.
 * Which chunks hold which block is the API's (a block's `chunks`, an HTML block's `data-chunks`): this only remembers what
 * the pointer is on, as a PDF page remembers the block whose box it frames. Shared by the EPUB and the HTML sections.
 */
export function useCoverHover() {
  const pointedChunk = ref<number | null>(null)
  const pointedBlock = ref<PointedBlock | null>(null)

  // the chunks to outline: the one under the pointer, or those that hold the block under it
  const litChunks = computed<number[]>(() => (pointedChunk.value !== null ? [pointedChunk.value] : pointedBlock.value?.chunks ?? []))

  function pointChunk(chunk: number | null): void {
    pointedBlock.value = null
    pointedChunk.value = chunk
  }

  // a block no chunk holds links to nothing, so it is outlined neither
  function pointBlock(block: PointedBlock | null): void {
    pointedChunk.value = null
    pointedBlock.value = block?.chunks.length ? block : null
  }

  // a block outlined: the one under the pointer, or one the chunk under it holds
  function blockLit(chunks: number[] | null | undefined, key: string): boolean {
    if (!chunks?.length) return false
    return pointedBlock.value?.key === key || (pointedChunk.value !== null && chunks.includes(pointedChunk.value))
  }

  function clear(): void {
    pointedChunk.value = null
    pointedBlock.value = null
  }

  return { pointedChunk, pointedBlock, litChunks, pointChunk, pointBlock, blockLit, clear }
}
