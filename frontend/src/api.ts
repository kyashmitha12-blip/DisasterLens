export type Activity = { id: number; dataset_name: string; status: string; created_at: string }
export type Incident = { id: number; name: string; summary: string; status: string; created_at: string }
export type Dashboard = {
  datasets: { value: number }; detections: { value: number }
  verification_locations: { value: number }; high_priority: { value: number }
  pending_alerts: { value: number }; active_incident: Incident | null
  recent_activity: Activity[]
}
export type AnalysisJob = { id: number; status: string; progress: number; started_at: string; error_message?: string | null }
export type UploadRecord = {
  id: number
  file_id: string
  filename: string
  media_type: string
  size_bytes: number
  status: string
  uploaded_at: string
  analysis_job: AnalysisJob | null
}
export type UploadList = {
  items: UploadRecord[]
  total: number
  max_size_bytes: number
  allowed_extensions: string[]
}
export type Detection = { id: number; class_name: string; confidence: number; bbox: number[]; frame_time_seconds: number | null }
export type UploadAnalysis = {
  file_id: string; job_id: number; job_status: string; progress: number; error_message: string | null
  model_name: string | null; model_scope: string | null; media_width: number | null; media_height: number | null
  media_duration_seconds: number | null; video_codec: string | null; annotated_url: string | null; detections: Detection[]
}

const API_BASE = import.meta.env.VITE_API_BASE_URL ?? '/api'
export function apiAssetUrl(path: string) {
  return `${API_BASE}${path.replace(/^\/api/, '')}`
}

async function readResponse<T>(response: Response): Promise<T> {
  if (!response.ok) {
    let message = `Request failed (${response.status})`
    try {
      const payload = await response.json() as { detail?: string }
      if (payload.detail) message = payload.detail
    } catch { /* Keep the status-based message for non-JSON responses. */ }
    throw new Error(message)
  }
  return response.json() as Promise<T>
}

export async function getDashboard(signal?: AbortSignal): Promise<Dashboard> {
  const response = await fetch(`${API_BASE}/dashboard`, { signal, headers: { Accept: 'application/json' } })
  return readResponse<Dashboard>(response)
}

export async function getUploads(signal?: AbortSignal): Promise<UploadList> {
  const response = await fetch(`${API_BASE}/uploads`, { signal, headers: { Accept: 'application/json' } })
  return readResponse<UploadList>(response)
}

export async function getUploadDetails(fileId: string): Promise<UploadRecord> {
  const response = await fetch(`${API_BASE}/uploads/${encodeURIComponent(fileId)}`, {
    headers: { Accept: 'application/json' },
  })
  return readResponse<UploadRecord>(response)
}

export async function getUploadAnalysis(fileId: string, signal?: AbortSignal): Promise<UploadAnalysis> {
  const response = await fetch(`${API_BASE}/uploads/${encodeURIComponent(fileId)}/analysis`, {
    signal, headers: { Accept: 'application/json' },
  })
  return readResponse<UploadAnalysis>(response)
}

export async function submitUpload(file: File): Promise<UploadRecord> {
  const body = new FormData()
  body.append('file', file)
  const response = await fetch(`${API_BASE}/uploads`, { method: 'POST', body })
  return readResponse<UploadRecord>(response)
}
