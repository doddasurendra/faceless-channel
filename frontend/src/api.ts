const DEFAULT_API_BASE = 'http://127.0.0.1:8000'

export function getApiBase(): string {
  if (typeof window !== 'undefined') {
    return localStorage.getItem('faceless_api_base') || DEFAULT_API_BASE
  }
  return DEFAULT_API_BASE
}

export function setApiBase(url: string) {
  if (typeof window !== 'undefined') {
    localStorage.setItem('faceless_api_base', url.replace(/\/+$/, ''))
  }
}

export function mediaUrl(rel: string): string {
  if (!rel) return ''
  if (rel.startsWith('http') || rel.startsWith('/demo-')) return rel
  return `${getApiBase()}${rel}`
}

async function req<T>(path: string, init?: RequestInit): Promise<T> {
  const controller = new AbortController()
  const timer = setTimeout(() => controller.abort(), 6000)
  try {
    const res = await fetch(`${getApiBase()}${path}`, {
      headers: { 'Content-Type': 'application/json', ...(init?.headers || {}) },
      signal: controller.signal,
      ...init,
    })
    if (!res.ok) {
      const text = await res.text()
      throw new Error(text || `HTTP ${res.status}`)
    }
    return res.json()
  } finally {
    clearTimeout(timer)
  }
}

export const api = {
  getOverview: () => req<any>('/api/overview'),
  updateSettings: (body: any) => req<any>('/api/settings', { method: 'PUT', body: JSON.stringify(body) }),
  listTopics: () => req<any[]>('/api/topics'),
  runDailyResearch: () => req<any>('/api/research/daily', { method: 'POST' }),
  submitHumanTopic: (body: any) => req<any>('/api/research/human', { method: 'POST', body: JSON.stringify(body) }),
  verifyTopic: (id: number) => req<any>(`/api/topics/${id}/verify`, { method: 'POST' }),
  listProjects: () => req<any[]>('/api/projects'),
  generateScripts: (body: any) => req<any>('/api/projects/generate-scripts', { method: 'POST', body: JSON.stringify(body) }),
  updateScenes: (scriptId: number, scenes: any[]) =>
    req<any>(`/api/scripts/${scriptId}/scenes`, { method: 'PUT', body: JSON.stringify({ scenes }) }),
  approveScript: (scriptId: number) => req<any>(`/api/scripts/${scriptId}/approve`, { method: 'POST' }),
  getVoices: () => req<any>('/api/voices'),
  getSarvamStatus: () => req<any>('/api/voices/sarvam/status'),
  connectSarvam: (body: { api_key: string; speaker: string; activate_now: boolean; approve_paid_credits: boolean }) =>
    req<any>('/api/voices/sarvam/connect', { method: 'POST', body: JSON.stringify(body) }),
  testSarvamVoice: () => req<any>('/api/voices/sarvam/test', { method: 'POST' }),
  uploadVoiceSample: async (file: File) => {
    const fd = new FormData()
    fd.append('file', file)
    const res = await fetch(`${getApiBase()}/api/voices/upload-sample`, { method: 'POST', body: fd })
    if (!res.ok) throw new Error(await res.text())
    return res.json()
  },
  cloneElevenLabsVoice: (body: { api_key: string; voice_name: string; approve_paid_credits: boolean }) =>
    req<any>('/api/voices/elevenlabs/clone', { method: 'POST', body: JSON.stringify(body) }),
  testElevenLabsVoice: () => req<any>('/api/voices/elevenlabs/test', { method: 'POST' }),
  connectColabHF: (body: { endpoint_url: string; hf_token: string; activate_now: boolean }) =>
    req<any>('/api/voices/colab-hf/connect', { method: 'POST', body: JSON.stringify(body) }),
  testColabHF: () => req<any>('/api/voices/colab-hf/test', { method: 'POST' }),
  renderVideo: (projectId: number, format: 'short' | 'long', onlySceneIndices?: number[]) =>
    req<any>(`/api/projects/${projectId}/render`, {
      method: 'POST',
      body: JSON.stringify({ format, only_scene_indices: onlySceneIndices || null }),
    }),
  approveRender: (
    renderId: number,
    options?: { auto_upload_to_youtube?: boolean; privacy_status?: string; scheduled_at?: string | null }
  ) =>
    req<any>(`/api/renders/${renderId}/approve`, {
      method: 'POST',
      body: JSON.stringify({
        auto_upload_to_youtube: options?.auto_upload_to_youtube ?? true,
        privacy_status: options?.privacy_status ?? 'private',
        scheduled_at: options?.scheduled_at ?? null,
      }),
    }),
  generateSeoThumbnail: (projectId: number, body: any) =>
    req<any>(`/api/projects/${projectId}/seo-thumbnail`, { method: 'POST', body: JSON.stringify(body) }),
  getYouTubeStatus: () => req<any>('/api/youtube/status'),
  startYouTubeOAuth: () => req<any>('/api/youtube/oauth/start'),
  uploadToYouTube: (projectId: number, body: any) =>
    req<any>(`/api/projects/${projectId}/upload`, { method: 'POST', body: JSON.stringify(body) }),
  listComments: () => req<any[]>('/api/comments'),
  syncComments: (body: any) => req<any>('/api/comments/sync', { method: 'POST', body: JSON.stringify(body) }),
  approveComment: (commentId: number, editedReply: string) =>
    req<any>(`/api/comments/${commentId}/approve`, { method: 'POST', body: JSON.stringify({ edited_reply: editedReply }) }),
  listAnalytics: () => req<any[]>('/api/analytics'),
  generateAnalytics: () => req<any>('/api/analytics/generate', { method: 'POST' }),
}
