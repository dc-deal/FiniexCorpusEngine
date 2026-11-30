import type { components } from '@/types/api/diagnostics_api'

type Schemas = components['schemas']

/** A Lab group's page (`GET /api/{kb}/groups/{id}`, the operator's 52.a): the export's words, its document, its readings by cell. */
export type GroupPage = Schemas['GroupPage']
/** The registry of hosts, models and parameter sets (`GET /api/models`, 53.a). */
export type ModelsView = Schemas['ModelsView']
