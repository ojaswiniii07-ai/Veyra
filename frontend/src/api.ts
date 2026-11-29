// One origin for the UI and API. No browser identity headers, provider keys, or DB connection strings.
const API = '/api/v1'

export type Decision =
  | 'fracture_suspected'
  | 'no_fracture_detected'
  | 'uncertain_review'
  | 'rejected_ood'
  | 'rejected_invalid'
export const decisionLabel: Record<Decision, string> = {
  fracture_suspected: 'Possible fracture flagged',
  no_fracture_detected: 'No fracture flagged by the model',
  uncertain_review: 'Uncertain — review needed',
  rejected_ood: 'Outside the supported range',
  rejected_invalid: 'Input rejected',
}
type ReportProvenance = {
  model_version: string
  validation_status: 'development_only' | 'sealed_test_evaluated'
  test_model: boolean
}
export type ModelProvenance =
  ReportProvenance | { model_version: null; validation_status: null; test_model: false }
export type Readiness = ModelProvenance & {
  ready: boolean
  model_ready: boolean
  model_note: string
  database_ready: boolean
  storage_ready: boolean
  live_opt_in_available: boolean
  live_explanation?: {
    server_enabled: boolean
    notebook_enabled: boolean
    key_present: boolean
    free_route_configured: boolean
    blockers: string[]
  }
}
export type Summary = ReportProvenance & { id: string; created_at: string; decision: Decision }
export type Report = ReportProvenance & {
  id: string
  created_at: string
  research_only: true
  prediction: ReportProvenance & {
    decision: Decision
    probability: number | null
    uncertain: boolean | null
    ood_flag: boolean | null
    supported_range: boolean | null
    quality_ok: boolean | null
    findings: { box: number[]; confidence: number | null; source: string }[]
  }
  explanation: {
    text: string
    source: 'template' | 'llm'
    model?: string | null
    disclaimer: string
  }
}
export type CaseCard = {
  id: string
  title: string
  anatomical_region: string
  reviewed_case_description: string | null
}
export type Paper = {
  id: string
  title: string
  authors: string[]
  journal: string | null
  publication_year: number | null
  doi: string | null
  source_url: string | null
}

async function request<T>(path: string, options: RequestInit = {}): Promise<T> {
  let res: Response
  try {
    res = await fetch(`${API}${path}`, {
      credentials: 'same-origin',
      mode: 'same-origin',
      cache: 'no-store',
      ...options,
    })
  } catch (err) {
    if (options.signal?.aborted) throw err
    throw new Error(
      options.method === 'POST'
        ? 'The connection was interrupted. Check recent reports before submitting again.'
        : 'The workspace API could not be reached. Check your connection and retry.',
    )
  }
  if (!res.ok) {
    const detail = (await res.json().catch(() => null))?.detail
    if (res.status === 401 || res.status === 403)
      throw new Error('This session is not authorized. Check workspace access.')
    throw new Error(
      typeof detail === 'string' ? detail : `Workspace request failed (${res.status}).`,
    )
  }
  if (!res.headers.get('content-type')?.includes('application/json'))
    throw new Error('The workspace API is not connected.')
  return res.json() as Promise<T>
}
export const api = {
  status: async (signal?: AbortSignal) => {
    const s = await request<Readiness>('/analyze/status', { signal })
    if (
      s.ready &&
      (!s.model_version ||
        !['development_only', 'sealed_test_evaluated'].includes(s.validation_status ?? ''))
    )
      return {
        ...s,
        ready: false,
        model_note: 'Model provenance is unavailable. Analysis is disabled.',
      }
    return s
  },
  history: (signal?: AbortSignal) => request<Summary[]>('/analyze/history', { signal }),
  report: (id: string, signal?: AbortSignal) =>
    request<Report>(`/analyze/${encodeURIComponent(id)}`, { signal }),
  analyze: (file: File, live: boolean) =>
    request<Report>('/analyze', {
      method: 'POST',
      body: file,
      headers: {
        'Content-Type': file.type,
        'X-Veyra-Research': 'deidentified',
        ...(live ? { 'X-Veyra-Explain': 'allow' } : {}),
      },
    }),
  session: (signal?: AbortSignal) =>
    request<{ role: string; mode: 'local' | 'trusted-proxy' }>('/session', { signal }),
  cases: (signal?: AbortSignal) => request<CaseCard[]>('/academy/catalog', { signal }),
  papers: (page: number, signal?: AbortSignal) =>
    request<{ items: Paper[]; total_pages: number }>(
      `/academy/references?page_size=10&page=${page}`,
      { signal },
    ),
}
export const messageOf = (err: unknown) =>
  err instanceof Error ? err.message : 'Workspace unavailable.'
export const dateLabel = (iso: string) =>
  new Date(/Z|[+-]\d\d:\d\d$/.test(iso) ? iso : iso + 'Z').toLocaleString()
