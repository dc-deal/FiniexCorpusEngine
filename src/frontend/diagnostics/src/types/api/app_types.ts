import type { components } from '@/types/api/diagnostics_api'

type Schemas = components['schemas']

/** The view's name, as the app config holds it (`GET /api/app`, decision 149.c). */
export type AppInfo = Schemas['AppInfo']

/** The private index while a run rebuilds it (`GET /api/index-rebuild`, the operator's 1.a): null when none does. */
export type IndexRebuild = Schemas['IndexRebuild']
