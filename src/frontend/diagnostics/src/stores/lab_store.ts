import { defineStore } from 'pinia'
import { ref } from 'vue'
import { getGroup, getModels } from '@/api/api_client'
import type { GroupPage, ModelsView } from '@/types/api/lab_types'
import type { KnowledgeBase } from '@/types/api/source_types'

/** The Lab's groups and the registry of models and parameter sets (the operator's 52.a and 53.a), as the API serves them. */
export const useLabStore = defineStore('lab', () => {
  const group = ref<GroupPage | null>(null)
  const groupError = ref<Error | null>(null)
  const models = ref<ModelsView | null>(null)
  const modelsError = ref<Error | null>(null)

  async function loadGroup(knowledgeBase: KnowledgeBase, groupId: string): Promise<void> {
    groupError.value = null
    if (group.value && (group.value.knowledge_base !== knowledgeBase || group.value.group_id !== groupId)) group.value = null
    try {
      group.value = await getGroup(knowledgeBase, groupId)
    } catch (caught) {
      groupError.value = caught instanceof Error ? caught : new Error(String(caught))
    }
  }

  async function loadModels(): Promise<void> {
    modelsError.value = null
    try {
      models.value = await getModels()
    } catch (caught) {
      modelsError.value = caught instanceof Error ? caught : new Error(String(caught))
    }
  }

  return { group, groupError, models, modelsError, loadGroup, loadModels }
})
