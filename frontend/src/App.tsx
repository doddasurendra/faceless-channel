import React, { useEffect, useState } from 'react'
import {
  Activity, Search, ShieldCheck, FileText, Mic, Film, Image as ImageIcon,
  CheckCircle2, UploadCloud, MessageSquare, BarChart3, Settings, RefreshCw, Play,
  Sparkles, HardDrive, Cpu, Clock, Lock, ArrowRight, Wifi, WifiOff
} from 'lucide-react'
import { api, mediaUrl, getApiBase, setApiBase } from './api'
import {
  AGENT_PIPELINE,
  SNAPSHOT_OVERVIEW,
  SNAPSHOT_TOPICS,
  SNAPSHOT_PROJECTS,
  SNAPSHOT_VOICES,
  SNAPSHOT_COMMENTS,
  SNAPSHOT_ANALYTICS,
} from './snapshotData'

type TabId =
  | 'overview'
  | 'research'
  | 'verified'
  | 'scripts'
  | 'voice'
  | 'video'
  | 'thumbnail'
  | 'preview'
  | 'youtube'
  | 'comments'
  | 'analytics'
  | 'settings'

const TABS: { id: TabId; label: string; icon: React.ComponentType<any> }[] = [
  { id: 'overview', label: 'Pin-to-Pin Mission Control', icon: Activity },
  { id: 'research', label: 'Daily Research & URL', icon: Search },
  { id: 'verified', label: 'Verified News', icon: ShieldCheck },
  { id: 'scripts', label: 'Script & Scene Table', icon: FileText },
  { id: 'voice', label: 'Voice & Language', icon: Mic },
  { id: 'video', label: 'Video & Chapter Editor', icon: Film },
  { id: 'thumbnail', label: 'Thumbnail Generator', icon: ImageIcon },
  { id: 'preview', label: 'Preview & Approval', icon: CheckCircle2 },
  { id: 'youtube', label: 'YouTube & Uploads', icon: UploadCloud },
  { id: 'comments', label: 'Comments Agent', icon: MessageSquare },
  { id: 'analytics', label: 'Analytics', icon: BarChart3 },
  { id: 'settings', label: 'Cost & Settings', icon: Settings },
]

function statusStyle(st: string) {
  switch (st) {
    case 'completed':
      return 'bg-emerald-500/20 text-emerald-300 border-emerald-500/40'
    case 'waiting_approval':
      return 'bg-amber-500/20 text-amber-300 border-amber-400/50'
    case 'gated':
      return 'bg-rose-500/20 text-rose-300 border-rose-500/40'
    case 'scheduled':
      return 'bg-purple-500/20 text-purple-300 border-purple-500/40'
    default:
      return 'bg-sky-500/20 text-sky-300 border-sky-500/40'
  }
}

export default function App() {
  const [tab, setTab] = useState<TabId>('overview')
  const [liveConnected, setLiveConnected] = useState<boolean>(false)
  const [backendUrlInput, setBackendUrlInput] = useState<string>(getApiBase())
  const [agentFilter, setAgentFilter] = useState<string>('ALL')

  const [overview, setOverview] = useState<any>(SNAPSHOT_OVERVIEW)
  const [topics, setTopics] = useState<any[]>(SNAPSHOT_TOPICS)
  const [projects, setProjects] = useState<any[]>(SNAPSHOT_PROJECTS)
  const [voices, setVoices] = useState<any>(SNAPSHOT_VOICES)
  const [comments, setComments] = useState<any[]>(SNAPSHOT_COMMENTS)
  const [analytics, setAnalytics] = useState<any[]>(SNAPSHOT_ANALYTICS)
  const [busy, setBusy] = useState<string>('')
  const [notice, setNotice] = useState<string>('')

  // Form states
  const [humanTitle, setHumanTitle] = useState('')
  const [humanUrl, setHumanUrl] = useState('')
  const [humanNotes, setHumanNotes] = useState('')
  const [humanCategory] = useState('AI & Quantum')
  const [selectedProjectId, setSelectedProjectId] = useState<number | null>(1)
  const [selectedFormat, setSelectedFormat] = useState<'short' | 'long'>('short')
  const [thumbHeadline, setThumbHeadline] = useState('')
  const [thumbSubtext, setThumbSubtext] = useState('')
  const [sampleComment, setSampleComment] = useState('')
  const [sampleAuthor, setSampleAuthor] = useState('TeluguViewer')
  const [uploadPrivacy, setUploadPrivacy] = useState('private')
  const [uploadSchedule, setUploadSchedule] = useState('')
  const [humanUploadConfirm, setHumanUploadConfirm] = useState(false)

  // Sarvam AI state
  const [sarvamKey, setSarvamKey] = useState('')
  const [sarvamSpeaker, setSarvamSpeaker] = useState('shubh')
  const [sarvamApproveCredits, setSarvamApproveCredits] = useState(true)
  const [sarvamTestAudio, setSarvamTestAudio] = useState('')

  // One-Time Personal Voice Clone state (Hugging Face + Google Colab $0.00)
  const [colabUrl, setColabUrl] = useState('')
  const [hfToken, setHfToken] = useState('')
  const [uploadedSampleUrl, setUploadedSampleUrl] = useState('')
  const [clonedTestAudio, setClonedTestAudio] = useState('')

  // Settings form
  const [cfgName, setCfgName] = useState('SurendraTechVerse')
  const [cfgLang, setCfgLang] = useState('te')
  const [cfgGender, setCfgGender] = useState('male')
  const [cfgSchedule, setCfgSchedule] = useState('07:30')

  const refreshAll = async () => {
    try {
      const [ov, tp, pr, vo, cm, an] = await Promise.all([
        api.getOverview(),
        api.listTopics(),
        api.listProjects(),
        api.getVoices(),
        api.listComments(),
        api.listAnalytics(),
      ])
      setLiveConnected(true)
      setOverview(ov)
      setTopics(tp)
      setProjects(pr)
      setVoices(vo)
      setComments(cm)
      setAnalytics(an)
      if (ov?.settings) {
        setCfgName(ov.settings.channel_name)
        setCfgLang(ov.settings.default_language)
        setCfgGender(ov.settings.voice_gender)
        setCfgSchedule(ov.settings.daily_schedule_ist)
      }
      if (!selectedProjectId && pr.length > 0) {
        setSelectedProjectId(pr[0].id)
      }
      setNotice('')
    } catch {
      setLiveConnected(false)
      setOverview(SNAPSHOT_OVERVIEW)
      setTopics(SNAPSHOT_TOPICS)
      setProjects(SNAPSHOT_PROJECTS)
      setVoices(SNAPSHOT_VOICES)
      setComments(SNAPSHOT_COMMENTS)
      setAnalytics(SNAPSHOT_ANALYTICS)
    }
  }

  useEffect(() => {
    refreshAll()
  }, [])

  const runAction = async (label: string, fn: () => Promise<void>) => {
    if (!liveConnected) {
      setNotice(`Cloud Snapshot Mode: Start your local engine (start_platform.ps1) or connect your Backend URL to execute "${label}" live.`)
      return
    }
    setBusy(label)
    setNotice('')
    try {
      await fn()
      await refreshAll()
    } catch (e: any) {
      setNotice(`Error: ${e.message}`)
    } finally {
      setBusy('')
    }
  }

  const activeProject = projects.find((p) => p.id === selectedProjectId) || projects[0] || null
  const activeScript = activeProject?.scripts?.find((s: any) => s.format === selectedFormat) || null
  const activeRender = activeProject?.renders?.find((r: any) => r.format === selectedFormat) || null
  const activeSeo = activeProject?.seo_items?.find((x: any) => x.format === selectedFormat) || null

  const logs = overview?.recent_logs || []
  const filteredLogs = agentFilter === 'ALL' ? logs : logs.filter((l: any) => l.agent_name === agentFilter)

  return (
    <div className="min-h-screen flex bg-[#07090D] text-slate-100">
      {/* Sidebar */}
      <aside className="w-64 shrink-0 border-r border-sky-500/20 bg-[#08182C]/65 p-4 flex flex-col">
        <div className="mb-5 px-2">
          <div className="text-[11px] font-bold tracking-widest text-sky-400 uppercase">Faceless Channel OS</div>
          <div className="text-lg font-extrabold text-[#F0C75E] truncate">
            {overview?.settings?.channel_name || 'SurendraTechVerse'}
          </div>
          <div className="mt-2 flex flex-wrap gap-1.5">
            <span className="inline-flex items-center gap-1 rounded-full bg-emerald-500/15 px-2.5 py-0.5 text-[11px] text-emerald-300 border border-emerald-500/30">
              Free-First: ${(overview?.total_spend_usd ?? 0).toFixed(2)}
            </span>
            <span
              className={`inline-flex items-center gap-1 rounded-full px-2.5 py-0.5 text-[11px] border ${
                liveConnected
                  ? 'bg-sky-500/15 text-sky-300 border-sky-500/40'
                  : 'bg-amber-500/15 text-amber-300 border-amber-500/40'
              }`}
            >
              {liveConnected ? <Wifi className="w-3 h-3" /> : <WifiOff className="w-3 h-3" />}
              {liveConnected ? 'Live Engine' : 'Cloud Telemetry'}
            </span>
          </div>
        </div>

        <nav className="space-y-1 flex-1 overflow-y-auto">
          {TABS.map((t) => {
            const Icon = t.icon
            const active = tab === t.id
            return (
              <button
                key={t.id}
                onClick={() => setTab(t.id)}
                className={`w-full flex items-center gap-2.5 px-3 py-2 rounded-lg text-sm font-medium transition ${
                  active
                    ? 'bg-sky-500/20 text-[#FACC15] border border-sky-400/40'
                    : 'text-slate-300 hover:bg-slate-800/60 hover:text-white'
                }`}
              >
                <Icon className="w-4 h-4 shrink-0" />
                <span className="truncate">{t.label}</span>
              </button>
            )
          })}
        </nav>

        <div className="mt-4 pt-3 border-t border-slate-800 space-y-2">
          <div className="text-[11px] text-slate-400">Local / Remote Backend URL</div>
          <div className="flex gap-1">
            <input
              value={backendUrlInput}
              onChange={(e) => setBackendUrlInput(e.target.value)}
              className="w-full rounded bg-slate-950 border border-slate-700 px-2 py-1 text-[11px] text-slate-200"
            />
            <button
              onClick={() => {
                setApiBase(backendUrlInput)
                refreshAll()
              }}
              className="rounded bg-sky-500/20 border border-sky-400/40 px-2 py-1 text-[11px] text-sky-300 hover:bg-sky-500/30"
            >
              Sync
            </button>
          </div>
          <button
            onClick={refreshAll}
            className="w-full flex items-center justify-center gap-2 rounded-lg border border-sky-500/30 bg-slate-900/70 px-3 py-2 text-xs text-sky-300 hover:bg-sky-500/10"
          >
            <RefreshCw className="w-3.5 h-3.5" /> Refresh All Agents
          </button>
        </div>
      </aside>

      {/* Main Content */}
      <main className="flex-1 p-6 overflow-y-auto max-w-7xl">
        <header className="flex flex-wrap items-center justify-between gap-4 mb-6 pb-4 border-b border-slate-800">
          <div>
            <h1 className="text-2xl font-extrabold text-white">
              {TABS.find((t) => t.id === tab)?.label}
            </h1>
            <p className="text-xs text-slate-400 mt-0.5">
              100% Faceless Pipeline · Storage: <span className="text-sky-400">{overview?.settings?.storage_root}</span> ·
              Narrator: <span className="text-[#F0C75E]">{overview?.settings?.voice_id}</span> ·
              Schedule: <span className="text-emerald-400">{overview?.settings?.daily_schedule_ist} IST</span>
            </p>
          </div>
          {busy && (
            <div className="rounded-lg bg-amber-500/20 border border-amber-400/40 px-4 py-2 text-sm text-amber-200 animate-pulse">
              Running: {busy}...
            </div>
          )}
        </header>

        {notice && (
          <div className="mb-4 rounded-lg border border-sky-500/40 bg-sky-950/50 px-4 py-3 text-sm text-sky-200">
            {notice}
          </div>
        )}

        {/* 1. PIN-TO-PIN MISSION CONTROL OVERVIEW */}
        {tab === 'overview' && (
          <div className="space-y-6">
            {/* Top KPI Row */}
            <div className="grid grid-cols-2 md:grid-cols-5 gap-3">
              {[
                ['Topics Discovered', overview?.counts?.topics ?? 0, 'text-sky-400'],
                ['Fact-Verified', overview?.counts?.verified_topics ?? 0, 'text-emerald-400'],
                ['Active Projects', overview?.counts?.projects ?? 0, 'text-[#F0C75E]'],
                ['QC Renders', overview?.counts?.renders ?? 0, 'text-purple-400'],
                ['Total Spend', `$${(overview?.total_spend_usd ?? 0).toFixed(2)}`, 'text-emerald-300'],
              ].map(([k, v, cls]) => (
                <div key={String(k)} className="rounded-xl border border-slate-800 bg-[#08182C]/55 p-4">
                  <div className="text-[11px] text-slate-400 uppercase tracking-wide">{k}</div>
                  <div className={`text-2xl font-black mt-1 ${cls}`}>{v}</div>
                </div>
              ))}
            </div>

            {/* Pin-to-Pin 9-Agent Pipeline Board */}
            <section className="rounded-2xl border border-sky-500/25 bg-[#08182C]/40 p-5">
              <div className="flex flex-wrap items-center justify-between gap-2 mb-4">
                <div>
                  <h2 className="text-base font-extrabold text-[#F0C75E] flex items-center gap-2">
                    <Cpu className="w-4 h-4 text-sky-400" /> Pin-to-Pin Autonomous Agent Pipeline (All 9 Agents)
                  </h2>
                  <p className="text-xs text-slate-400">
                    Exact live visibility into what every agent owns, what it is currently doing, input → output, and approval gates.
                  </p>
                </div>
                <span className="text-xs px-3 py-1 rounded-full bg-emerald-500/15 text-emerald-300 border border-emerald-500/30 font-semibold">
                  100% Faceless · Zero Avatars · Approval-Gated
                </span>
              </div>

              <div className="grid md:grid-cols-3 gap-3">
                {AGENT_PIPELINE.map((ag) => (
                  <div
                    key={ag.id}
                    className="rounded-xl border border-slate-800 bg-slate-950/80 p-4 flex flex-col justify-between gap-3 hover:border-sky-500/40 transition"
                  >
                    <div>
                      <div className="flex items-center justify-between gap-2">
                        <span className="text-xs font-mono font-bold text-sky-400">AGENT 0{ag.step}</span>
                        <span className={`text-[10px] font-bold uppercase px-2 py-0.5 rounded-full border ${statusStyle(ag.status)}`}>
                          {ag.status.replace('_', ' ')}
                        </span>
                      </div>
                      <h3 className="text-sm font-bold text-white mt-1.5">{ag.name}</h3>
                      <p className="text-xs text-slate-300 mt-1.5 leading-relaxed">{ag.doing}</p>

                      <div className="mt-3 space-y-1 text-[11px] bg-slate-900/80 rounded-lg p-2.5 border border-slate-800/80">
                        <div className="text-slate-400 truncate">
                          <strong className="text-sky-300">IN:</strong> {ag.input}
                        </div>
                        <div className="text-slate-200 truncate">
                          <strong className="text-[#F0C75E]">OUT:</strong> {ag.output}
                        </div>
                      </div>
                    </div>

                    <div className="flex items-center justify-between pt-2 border-t border-slate-800/80 text-[11px]">
                      <span className="text-emerald-400 font-semibold">
                        ${ag.cost.toFixed(2)} {ag.durationMs > 0 ? `· ${ag.durationMs}ms` : ''}
                      </span>
                      <button
                        onClick={() => setTab(ag.tab as TabId)}
                        className="inline-flex items-center gap-1 text-sky-300 hover:text-[#FACC15] font-semibold"
                      >
                        Inspect <ArrowRight className="w-3 h-3" />
                      </button>
                    </div>
                  </div>
                ))}
              </div>
            </section>

            {/* Bottom 2-Column: Pin-to-Pin Audit Timeline + System Safety */}
            <div className="grid md:grid-cols-2 gap-4">
              <div className="rounded-xl border border-slate-800 bg-slate-950/75 p-4">
                <div className="flex items-center justify-between mb-3">
                  <h2 className="text-sm font-bold text-sky-400 flex items-center gap-2">
                    <Clock className="w-4 h-4" /> Pin-to-Pin Execution Audit Log
                  </h2>
                  <select
                    value={agentFilter}
                    onChange={(e) => setAgentFilter(e.target.value)}
                    className="rounded bg-slate-900 border border-slate-700 px-2 py-1 text-xs"
                  >
                    <option value="ALL">All Agents</option>
                    {Array.from(new Set(logs.map((l: any) => l.agent_name))).map((name: any) => (
                      <option key={name} value={name}>{name}</option>
                    ))}
                  </select>
                </div>
                <div className="space-y-2 max-h-72 overflow-y-auto text-xs pr-1">
                  {filteredLogs.map((l: any) => (
                    <div key={l.id} className="rounded-lg bg-slate-900/75 border border-slate-800 p-2.5">
                      <div className="flex justify-between">
                        <span className="font-bold text-[#F0C75E]">{l.agent_name} · {l.action}</span>
                        <span className={l.status === 'success' ? 'text-emerald-400' : 'text-rose-400'}>
                          {l.status} ({l.duration_ms}ms · ${(l.cost_usd ?? 0).toFixed(2)})
                        </span>
                      </div>
                      <div className="text-slate-300 mt-1">{l.output_summary}</div>
                    </div>
                  ))}
                </div>
              </div>

              <div className="space-y-4">
                <div className="rounded-xl border border-slate-800 bg-slate-950/75 p-4">
                  <h2 className="text-sm font-bold text-[#F0C75E] mb-3 flex items-center gap-2">
                    <HardDrive className="w-4 h-4" /> Disk Safety & Storage Monitor
                  </h2>
                  <div className="space-y-2">
                    {(overview?.drives || []).map((d: any) => (
                      <div key={d.drive} className="flex items-center justify-between text-xs bg-slate-900/80 px-3 py-2 rounded-lg">
                        <span className="font-bold">
                          {d.drive} {d.active_storage && <span className="ml-1 text-emerald-400">(ACTIVE STORAGE)</span>}
                        </span>
                        <span className={d.free_gb < 5 ? 'text-rose-400 font-bold' : 'text-sky-300'}>
                          {d.free_gb} GB free / {d.total_gb} GB
                        </span>
                      </div>
                    ))}
                  </div>
                </div>

                <div className="rounded-xl border border-slate-800 bg-slate-950/75 p-4 space-y-2 text-xs">
                  <h2 className="text-sm font-bold text-emerald-400 flex items-center gap-2">
                    <Lock className="w-4 h-4" /> Safety & Approval Guardrails
                  </h2>
                  <div className="flex justify-between py-1 border-b border-slate-800">
                    <span className="text-slate-400">100% Faceless Enforcement</span>
                    <span className="text-emerald-300 font-bold">ACTIVE (0 Faces / 0 Avatars)</span>
                  </div>
                  <div className="flex justify-between py-1 border-b border-slate-800">
                    <span className="text-slate-400">Human Approval → Direct Upload</span>
                    <span className="text-amber-300 font-bold">ENFORCED (Approving Uploads to YouTube)</span>
                  </div>
                  <div className="flex justify-between py-1 border-b border-slate-800">
                    <span className="text-slate-400">Daily IST Scheduler</span>
                    <span className="text-sky-300 font-bold">{overview?.scheduler?.next_run_ist || '07:30 IST'}</span>
                  </div>
                  <div className="flex justify-between py-1">
                    <span className="text-slate-400">Paid API Credit Guard</span>
                    <span className="text-emerald-300 font-bold">$0.00 Free-First Locked</span>
                  </div>
                </div>
              </div>
            </div>
          </div>
        )}

        {/* 2. DAILY RESEARCH & URL INTELLIGENCE */}
        {tab === 'research' && (
          <div className="space-y-6">
            <div className="grid md:grid-cols-2 gap-6">
              <div className="rounded-xl border border-sky-500/30 bg-[#08182C]/60 p-5 space-y-3">
                <h2 className="text-base font-bold text-[#F0C75E]">Human Mode (Always Priority #1)</h2>
                <input
                  value={humanTitle}
                  onChange={(e) => setHumanTitle(e.target.value)}
                  placeholder="Topic title (optional if URL provided)"
                  className="w-full rounded-lg bg-slate-950 border border-slate-700 px-3 py-2 text-sm"
                />
                <input
                  value={humanUrl}
                  onChange={(e) => setHumanUrl(e.target.value)}
                  placeholder="Official URL (NIST, IBM, DeepMind, govt portal, etc.)"
                  className="w-full rounded-lg bg-slate-950 border border-slate-700 px-3 py-2 text-sm"
                />
                <textarea
                  value={humanNotes}
                  onChange={(e) => setHumanNotes(e.target.value)}
                  rows={3}
                  placeholder="Paste your notes or key points..."
                  className="w-full rounded-lg bg-slate-950 border border-slate-700 px-3 py-2 text-sm"
                />
                <button
                  onClick={() =>
                    runAction('Ingesting Human Topic', async () => {
                      await api.submitHumanTopic({ title: humanTitle, url: humanUrl, notes: humanNotes, category: humanCategory })
                      setHumanTitle('')
                      setHumanUrl('')
                      setHumanNotes('')
                      setNotice('Human Mode topic submitted with Rank 100 priority.')
                    })
                  }
                  className="rounded-lg bg-[#F0C75E] text-slate-950 font-bold px-4 py-2 text-sm hover:bg-amber-300"
                >
                  Submit Human Topic
                </button>
              </div>

              <div className="rounded-xl border border-slate-800 bg-slate-950/70 p-5 flex flex-col justify-between">
                <div>
                  <h2 className="text-base font-bold text-sky-400">Agent Mode: Daily Official Feed Scan</h2>
                  <p className="text-sm text-slate-400 mt-2">
                    Scans NIST, Google DeepMind, MIT News, IBM Research, and arXiv for 5 ranked topics with primary source URLs ($0.00).
                  </p>
                </div>
                <button
                  onClick={() =>
                    runAction('Scanning Official Feeds', async () => {
                      const res = await api.runDailyResearch()
                      setNotice(`Agent Mode found ${res.count} ranked official topics.`)
                    })
                  }
                  className="mt-4 inline-flex items-center justify-center gap-2 rounded-lg bg-sky-500 text-slate-950 font-bold px-4 py-2.5 text-sm hover:bg-sky-400"
                >
                  <Sparkles className="w-4 h-4" /> Run Daily Research Scan Now
                </button>
              </div>
            </div>

            <div className="space-y-3">
              {topics.map((t) => (
                <div key={t.id} className="rounded-xl border border-slate-800 bg-slate-950/70 p-4 flex flex-wrap justify-between gap-4">
                  <div className="max-w-3xl">
                    <div className="flex items-center gap-2 text-xs">
                      <span className="px-2 py-0.5 rounded bg-sky-500/20 text-sky-300 font-bold">{t.mode.toUpperCase()}</span>
                      <span className="text-[#F0C75E] font-bold">Rank {t.rank_score}</span>
                      <span className="text-slate-400">{t.source_name}</span>
                      <span className="px-2 py-0.5 rounded bg-slate-800 text-slate-200">{t.status}</span>
                    </div>
                    <h3 className="text-base font-bold text-white mt-1">{t.title}</h3>
                    <p className="text-xs text-slate-400 mt-1">{t.reason}</p>
                    {t.source_url && (
                      <a href={t.source_url} target="_blank" rel="noreferrer" className="text-xs text-sky-400 underline mt-1 inline-block">
                        {t.source_url}
                      </a>
                    )}
                  </div>
                  <div className="flex items-center gap-2">
                    <button
                      onClick={() => runAction(`Verifying Topic #${t.id}`, async () => { await api.verifyTopic(t.id) })}
                      className="rounded-lg border border-emerald-500/40 bg-emerald-500/15 px-3 py-1.5 text-xs font-bold text-emerald-300 hover:bg-emerald-500/25"
                    >
                      Fact-Verify
                    </button>
                    <button
                      onClick={() =>
                        runAction(`Generating Scripts for #${t.id}`, async () => {
                          const r = await api.generateScripts({ topic_id: t.id })
                          setSelectedProjectId(r.project_id)
                          setTab('scripts')
                        })
                      }
                      className="rounded-lg bg-[#F0C75E] text-slate-950 px-3 py-1.5 text-xs font-bold hover:bg-amber-300"
                    >
                      Generate Scripts
                    </button>
                  </div>
                </div>
              ))}
            </div>
          </div>
        )}

        {/* 3. VERIFIED NEWS */}
        {tab === 'verified' && (
          <div className="space-y-4">
            {topics.filter((t) => t.verification).map((t) => (
              <div key={t.id} className="rounded-xl border border-slate-800 bg-slate-950/80 p-4 space-y-2">
                <div className="flex justify-between items-center">
                  <h3 className="font-bold text-white">{t.title}</h3>
                  <span className={`px-2.5 py-0.5 rounded text-xs font-bold ${
                    t.verification.status === 'VERIFIED' ? 'bg-emerald-500/20 text-emerald-300' :
                    t.verification.status === 'NEEDS_REVIEW' ? 'bg-amber-500/20 text-amber-300' : 'bg-rose-500/20 text-rose-300'
                  }`}>
                    {t.verification.status}
                  </span>
                </div>
                <p className="text-xs text-slate-400">{t.verification.reviewer_notes}</p>
                <ul className="list-disc pl-5 text-xs text-slate-200 space-y-1">
                  {(t.verification.verified_claims || []).map((c: string, i: number) => <li key={i}>{c}</li>)}
                </ul>
              </div>
            ))}
          </div>
        )}

        {/* 4. SCRIPT & SCENE TABLE APPROVAL */}
        {tab === 'scripts' && (
          <div className="space-y-4">
            <div className="flex flex-wrap items-center gap-3">
              <select
                value={selectedProjectId || ''}
                onChange={(e) => setSelectedProjectId(Number(e.target.value))}
                className="rounded-lg bg-slate-900 border border-slate-700 px-3 py-2 text-sm"
              >
                {projects.map((p) => <option key={p.id} value={p.id}>#{p.id} — {p.title}</option>)}
              </select>
              <button
                onClick={() => setSelectedFormat('short')}
                className={`px-3 py-2 rounded-lg text-xs font-bold ${selectedFormat === 'short' ? 'bg-sky-500 text-slate-950' : 'bg-slate-800'}`}
              >
                SHORT (9:16 • 60-110s)
              </button>
              <button
                onClick={() => setSelectedFormat('long')}
                className={`px-3 py-2 rounded-lg text-xs font-bold ${selectedFormat === 'long' ? 'bg-sky-500 text-slate-950' : 'bg-slate-800'}`}
              >
                LONG (16:9 • 8-10 min)
              </button>
              {activeScript && (
                <button
                  onClick={() =>
                    runAction('Approving Script', async () => {
                      await api.approveScript(activeScript.id)
                      setNotice('Script approved! You can now render in Video & Chapter Editor.')
                    })
                  }
                  className="ml-auto rounded-lg bg-emerald-500 text-slate-950 font-bold px-4 py-2 text-xs hover:bg-emerald-400"
                >
                  {activeScript.approved ? '✓ Script Approved' : 'Approve Script & Scene Table'}
                </button>
              )}
            </div>

            {activeScript && (
              <>
                <div className="grid grid-cols-3 gap-3 text-xs">
                  <div className="rounded-lg bg-slate-900/80 border border-slate-800 p-3">
                    Est. Duration: <strong className="text-[#F0C75E]">{activeScript.estimated_duration_sec}s</strong> ({activeScript.scene_count} scenes)
                  </div>
                  <div className="rounded-lg bg-slate-900/80 border border-slate-800 p-3">
                    Est. Cost: <strong className="text-emerald-400">${activeScript.estimated_cost_usd.toFixed(2)}</strong>
                  </div>
                  <div className="rounded-lg bg-slate-900/80 border border-slate-800 p-3">
                    Est. Render Time: <strong className="text-sky-400">~{Math.round(activeScript.estimated_render_sec)}s</strong>
                  </div>
                </div>

                <div className="overflow-x-auto rounded-xl border border-slate-800">
                  <table className="w-full text-left text-xs">
                    <thead className="bg-[#08182C] text-[#F0C75E]">
                      <tr>
                        <th className="p-3"># / Time</th>
                        <th className="p-3">Chapter</th>
                        <th className="p-3">Spoken Narration</th>
                        <th className="p-3">Exact Faceless Visual</th>
                        <th className="p-3">Motion & On-Screen Text</th>
                      </tr>
                    </thead>
                    <tbody className="divide-y divide-slate-800 bg-slate-950/70">
                      {(activeScript.scenes || []).map((sc: any) => (
                        <tr key={sc.scene_index}>
                          <td className="p-3 whitespace-nowrap font-mono text-sky-300">
                            #{sc.scene_index}<br />{sc.time_range}
                          </td>
                          <td className="p-3 font-semibold text-slate-200">{sc.chapter}</td>
                          <td className="p-3 text-slate-100 max-w-md">{sc.narration}</td>
                          <td className="p-3 text-slate-300 max-w-xs">
                            <span className="px-1.5 py-0.5 rounded bg-sky-500/20 text-sky-300 mr-1">{sc.visual_type}</span>
                            {sc.visual_prompt}
                          </td>
                          <td className="p-3 text-slate-300">
                            <div className="text-[#F0C75E] font-bold">{sc.on_screen_text}</div>
                            <div className="text-slate-400">{sc.camera_motion}</div>
                          </td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>
              </>
            )}
          </div>
        )}

        {/* 5. VOICE & LANGUAGE STUDIO */}
        {tab === 'voice' && (
          <div className="space-y-6">
            {/* One-Time Personal Voice Cloning Card */}
            <div className="rounded-2xl border border-[#F0C75E]/40 bg-[#08182C]/70 p-5 space-y-4">
              <div className="flex flex-wrap items-center justify-between gap-2">
                <div>
                  <h2 className="text-base font-extrabold text-[#F0C75E]">
                    My Cloned Voice (Upload Once → Automatically Narrates Every Video)
                  </h2>
                  <p className="text-xs text-slate-300 mt-0.5">
                    Upload your 30–60s clean Telugu/English/Hindi recording once. It is saved permanently on D:\ and cloned into your personal narrator voice for every future SHORT and LONG video.
                  </p>
                </div>
                <span className="px-2.5 py-1 rounded-full text-xs font-bold bg-emerald-500/20 text-emerald-300 border border-emerald-500/30">
                  {overview?.settings?.cloned_voice_path ? '✓ Voice Sample Saved' : 'Step 1: Upload Sample'}
                </span>
              </div>

              <div className="grid md:grid-cols-2 gap-4">
                <div className="rounded-xl bg-slate-950/75 border border-slate-800 p-4 space-y-3">
                  <div className="text-xs font-bold text-sky-400">STEP 1 — Upload Your 30–60s Voice Sample (One-Time)</div>
                  <input
                    type="file"
                    accept="audio/*"
                    onChange={(e) => {
                      const f = e.target.files?.[0]
                      if (!f) return
                      runAction('Saving Your Voice Sample', async () => {
                        const res = await api.uploadVoiceSample(f)
                        setUploadedSampleUrl(mediaUrl(res.audio_url))
                        setNotice(`Voice sample saved permanently at ${res.saved_path}`)
                      })
                    }}
                    className="block w-full text-xs text-slate-300 file:mr-3 file:rounded-lg file:border-0 file:bg-[#F0C75E] file:px-3 file:py-1.5 file:text-xs file:font-bold file:text-slate-950 hover:file:bg-amber-300"
                  />
                  {overview?.settings?.cloned_voice_path && (
                    <div className="text-[11px] text-emerald-300 truncate">
                      Saved: <code>{overview.settings.cloned_voice_path}</code>
                    </div>
                  )}
                  {uploadedSampleUrl && <audio controls src={uploadedSampleUrl} className="w-full" />}
                </div>

                <div className="rounded-xl bg-slate-950/75 border border-slate-800 p-4 space-y-2.5">
                  <div className="flex items-center justify-between gap-2">
                    <div className="text-xs font-bold text-[#F0C75E]">STEP 2 — Connect Hugging Face / Google Colab Voice Cloner ($0.00)</div>
                    <a
                      href="https://colab.research.google.com/github/doddasurendra/faceless-channel/blob/main/colab_voice_clone_server.ipynb"
                      target="_blank"
                      rel="noreferrer"
                      className="text-[11px] font-bold text-sky-400 underline hover:text-sky-300"
                    >
                      Open Colab Notebook →
                    </a>
                  </div>
                  <p className="text-[11px] text-slate-400">
                    Run our free T4 GPU Colab notebook (Hugging Face <code>ai4bharat/IndicF5</code>) or paste your own Hugging Face Space / Colab Gradio URL below.
                  </p>
                  <input
                    value={colabUrl}
                    onChange={(e) => setColabUrl(e.target.value)}
                    placeholder="Paste Colab / Hugging Face URL (e.g. https://xxxx.trycloudflare.com)"
                    className="w-full rounded-lg bg-slate-900 border border-slate-700 px-3 py-1.5 text-xs"
                  />
                  <input
                    type="password"
                    value={hfToken}
                    onChange={(e) => setHfToken(e.target.value)}
                    placeholder="Optional Hugging Face Token (if private Space — backend .env only)"
                    className="w-full rounded-lg bg-slate-900 border border-slate-700 px-3 py-1.5 text-xs"
                  />
                  <div className="flex flex-wrap gap-2">
                    <button
                      onClick={() =>
                        runAction('Connecting Hugging Face / Colab Voice Clone', async () => {
                          const res = await api.connectColabHF({
                            endpoint_url: colabUrl,
                            hf_token: hfToken,
                            activate_now: true,
                          })
                          setHfToken('')
                          setNotice(`Connected $0.00 Hugging Face / Colab cloned voice (${res.endpoint_url})! Every video will now use your voice.`)
                        })
                      }
                      className="rounded-lg bg-[#F0C75E] text-slate-950 font-bold px-3 py-1.5 text-xs hover:bg-amber-300"
                    >
                      Connect & Lock My Free Cloned Voice ($0.00)
                    </button>
                    <button
                      onClick={() =>
                        runAction('Testing Your Colab/HF Cloned Voice', async () => {
                          const res = await api.testColabHF()
                          setClonedTestAudio(mediaUrl(res.audio_url))
                          setNotice(`Your cloned Telugu voice preview is ready (${res.duration_sec}s, $0.00)!`)
                        })
                      }
                      className="rounded-lg border border-sky-400/50 text-sky-300 font-bold px-3 py-1.5 text-xs hover:bg-sky-500/10"
                    >
                      Test My Cloned Voice
                    </button>
                  </div>
                  {clonedTestAudio && <audio controls src={clonedTestAudio} className="w-full" />}
                </div>
              </div>
            </div>

            <div className="grid md:grid-cols-2 gap-6">
            <div className="rounded-xl border border-slate-800 bg-slate-950/70 p-5 space-y-4">
              <h2 className="font-bold text-[#F0C75E]">Consistent Warm Narrator (Free-First)</h2>
              <div>
                <label className="block text-xs text-slate-400 mb-1">Language</label>
                <select value={cfgLang} onChange={(e) => setCfgLang(e.target.value)} className="w-full rounded-lg bg-slate-900 border border-slate-700 px-3 py-2 text-sm">
                  <option value="te">Telugu (Default)</option>
                  <option value="en">English (India)</option>
                  <option value="hi">Hindi</option>
                </select>
              </div>
              <div>
                <label className="block text-xs text-slate-400 mb-1">Narrator Voice Gender</label>
                <select value={cfgGender} onChange={(e) => setCfgGender(e.target.value)} className="w-full rounded-lg bg-slate-900 border border-slate-700 px-3 py-2 text-sm">
                  <option value="male">Male Natural Narrator</option>
                  <option value="female">Female Natural Narrator</option>
                </select>
              </div>
              <button
                onClick={() =>
                  runAction('Saving Voice Settings', async () => {
                    const res = await api.updateSettings({ default_language: cfgLang, voice_gender: cfgGender })
                    setNotice(`Voice locked to ${res.voice_id} ($0.00 Edge TTS).`)
                  })
                }
                className="rounded-lg bg-[#F0C75E] text-slate-950 font-bold px-4 py-2 text-sm"
              >
                Save Consistent Narrator
              </button>
            </div>

            <div className="rounded-xl border border-sky-500/30 bg-[#08182C]/60 p-5 space-y-3">
              <div className="flex items-center justify-between">
                <h2 className="font-bold text-sky-400">Connect Sarvam AI (Bulbul v3 Indian Voices)</h2>
                <span className={`px-2 py-0.5 rounded text-[11px] font-bold ${
                  voices?.sarvam_configured ? 'bg-emerald-500/20 text-emerald-300' : 'bg-amber-500/20 text-amber-300'
                }`}>
                  {voices?.sarvam_configured ? 'API Key Saved' : 'Key Needed'}
                </span>
              </div>
              <p className="text-xs text-slate-300">
                Enter your Sarvam AI subscription key (saved securely in backend <code>.env</code> only — never exposed in frontend or GitHub).
              </p>
              <input
                type="password"
                value={sarvamKey}
                onChange={(e) => setSarvamKey(e.target.value)}
                placeholder="Paste Sarvam AI api-subscription-key..."
                className="w-full rounded-lg bg-slate-950 border border-slate-700 px-3 py-2 text-xs"
              />
              <select
                value={sarvamSpeaker}
                onChange={(e) => setSarvamSpeaker(e.target.value)}
                className="w-full rounded-lg bg-slate-950 border border-slate-700 px-3 py-2 text-xs"
              >
                <option value="shubh">Shubh (Sarvam Bulbul v3 — Warm Male)</option>
                <option value="ritu">Ritu (Sarvam Bulbul v3 — Clear Female)</option>
                <option value="meera">Meera (Sarvam Bulbul v3 — Natural Female)</option>
                <option value="arvind">Arvind (Sarvam Bulbul v3 — Deep Male)</option>
              </select>
              <label className="flex items-center gap-2 text-xs text-slate-200">
                <input
                  type="checkbox"
                  checked={sarvamApproveCredits}
                  onChange={(e) => setSarvamApproveCredits(e.target.checked)}
                />
                I approve using Sarvam AI credits for voice synthesis.
              </label>
              <div className="flex flex-wrap gap-2">
                <button
                  onClick={() =>
                    runAction('Connecting Sarvam AI', async () => {
                      const res = await api.connectSarvam({
                        api_key: sarvamKey,
                        speaker: sarvamSpeaker,
                        activate_now: true,
                        approve_paid_credits: sarvamApproveCredits,
                      })
                      setSarvamKey('')
                      setNotice(`Sarvam AI (${res.model}, speaker: ${res.speaker}) connected & active!`)
                    })
                  }
                  className="rounded-lg bg-sky-500 text-slate-950 font-bold px-3 py-2 text-xs hover:bg-sky-400"
                >
                  Connect & Activate Sarvam AI
                </button>
                <button
                  onClick={() =>
                    runAction('Testing Sarvam AI Voice', async () => {
                      const res = await api.testSarvamVoice()
                      setSarvamTestAudio(mediaUrl(res.audio_url))
                      setNotice(`Sarvam AI test clip synthesized (${res.duration_sec}s, speaker: ${res.speaker}).`)
                    })
                  }
                  className="rounded-lg border border-[#F0C75E]/50 text-[#F0C75E] font-bold px-3 py-2 text-xs hover:bg-[#F0C75E]/10"
                >
                  Test Voice Clip
                </button>
                <button
                  onClick={() =>
                    runAction('Switching to Free Edge TTS', async () => {
                      await api.updateSettings({ voice_provider: 'edge_tts', paid_api_approved: false, default_language: cfgLang, voice_gender: cfgGender })
                      setNotice('Switched back to Free Edge TTS ($0.00).')
                    })
                  }
                  className="rounded-lg border border-slate-700 text-slate-300 px-3 py-2 text-xs hover:bg-slate-800"
                >
                  Use Free Edge TTS ($0.00)
                </button>
              </div>
              {sarvamTestAudio && (
                <audio controls src={sarvamTestAudio} className="w-full mt-2" />
              )}
              <div className="pt-2 border-t border-slate-800 space-y-1.5">
                {(voices?.providers || []).map((p: any) => (
                  <div key={p.id} className="rounded-lg bg-slate-900/80 px-3 py-2 flex justify-between text-[11px]">
                    <span className="font-bold text-white">{p.name}</span>
                    <span className={p.requires_approval ? 'text-amber-300' : 'text-emerald-400'}>{p.cost_label}</span>
                  </div>
                ))}
              </div>
            </div>
          </div>
          </div>
        )}

        {/* 6. FACELESS VIDEO & CHAPTER EDITOR */}
        {tab === 'video' && activeProject && (
          <div className="space-y-4">
            <div className="rounded-xl border border-sky-500/30 bg-[#08182C]/60 p-5 flex flex-wrap items-center justify-between gap-4">
              <div>
                <h2 className="font-bold text-white">Project #{activeProject.id}: {activeProject.title}</h2>
                <p className="text-xs text-slate-400">
                  Per-scene caching active — editing any single scene regenerates ONLY that clip and re-stitches the timeline.
                </p>
              </div>
              <div className="flex gap-2">
                <button
                  onClick={() =>
                    runAction('Rendering SHORT (9:16)', async () => {
                      await api.renderVideo(activeProject.id, 'short')
                      setSelectedFormat('short')
                      setTab('preview')
                    })
                  }
                  className="inline-flex items-center gap-1.5 rounded-lg bg-[#F0C75E] text-slate-950 font-bold px-4 py-2 text-xs"
                >
                  <Play className="w-3.5 h-3.5" /> Render SHORT (9:16)
                </button>
                <button
                  onClick={() =>
                    runAction('Rendering LONG (16:9)', async () => {
                      await api.renderVideo(activeProject.id, 'long')
                      setSelectedFormat('long')
                      setTab('preview')
                    })
                  }
                  className="inline-flex items-center gap-1.5 rounded-lg bg-sky-500 text-slate-950 font-bold px-4 py-2 text-xs"
                >
                  <Play className="w-3.5 h-3.5" /> Render LONG (16:9)
                </button>
              </div>
            </div>
          </div>
        )}

        {/* 7. THUMBNAIL GENERATOR */}
        {tab === 'thumbnail' && activeProject && (
          <div className="grid md:grid-cols-2 gap-6">
            <div className="rounded-xl border border-slate-800 bg-slate-950/70 p-5 space-y-3">
              <h2 className="font-bold text-[#F0C75E]">1280×720 Faceless Thumbnail & SEO Agent</h2>
              <input
                value={thumbHeadline}
                onChange={(e) => setThumbHeadline(e.target.value)}
                placeholder="Custom bold headline (optional)"
                className="w-full rounded-lg bg-slate-900 border border-slate-700 px-3 py-2 text-sm"
              />
              <input
                value={thumbSubtext}
                onChange={(e) => setThumbSubtext(e.target.value)}
                placeholder="Custom subtext (optional)"
                className="w-full rounded-lg bg-slate-900 border border-slate-700 px-3 py-2 text-sm"
              />
              <button
                onClick={() =>
                  runAction('Generating SEO & Faceless Thumbnail', async () => {
                    await api.generateSeoThumbnail(activeProject.id, {
                      format: selectedFormat,
                      custom_headline: thumbHeadline || null,
                      custom_subtext: thumbSubtext || null,
                    })
                  })
                }
                className="rounded-lg bg-[#F0C75E] text-slate-950 font-bold px-4 py-2 text-sm"
              >
                Generate 1280×720 Faceless Thumbnail + SEO
              </button>
              {activeSeo && (
                <div className="mt-4 space-y-2 text-xs">
                  <div className="font-bold text-sky-300">SEO Title ({activeSeo.seo_title.length}/100 chars):</div>
                  <div className="p-2 rounded bg-slate-900">{activeSeo.seo_title}</div>
                  <div className="font-bold text-sky-300">Description:</div>
                  <pre className="p-2 rounded bg-slate-900 whitespace-pre-wrap">{activeSeo.description}</pre>
                </div>
              )}
            </div>
            <div className="rounded-xl border border-slate-800 bg-slate-950/70 p-5">
              <h3 className="text-xs font-bold text-slate-400 mb-3">Preview (100% Faceless)</h3>
              {activeSeo?.thumbnail_url ? (
                <img src={mediaUrl(activeSeo.thumbnail_url)} alt="Faceless Thumbnail" className="w-full rounded-lg border border-sky-500/30" />
              ) : (
                <div className="h-56 flex items-center justify-center text-xs text-slate-500 border border-dashed border-slate-700 rounded-lg">
                  Generate a thumbnail to preview here
                </div>
              )}
            </div>
          </div>
        )}

        {/* 8. PREVIEW & APPROVAL */}
        {tab === 'preview' && (
          <div className="space-y-4">
            {activeRender ? (
              <div className="grid md:grid-cols-2 gap-6">
                <div className="rounded-xl border border-slate-800 bg-slate-950/70 p-4 space-y-3">
                  <video src={mediaUrl(activeRender.media_url)} controls className="w-full max-h-[520px] rounded-lg bg-black" />
                  <div className="text-xs text-slate-300">
                    Path: <code className="text-sky-300">{activeRender.file_path}</code>
                  </div>
                </div>
                <div className="rounded-xl border border-slate-800 bg-slate-950/70 p-4 space-y-4">
                  <h2 className="font-bold text-[#F0C75E]">ffprobe QC & Subtitle Overlap Report</h2>
                  <div className="grid grid-cols-2 gap-2 text-xs">
                    <div className="p-2 rounded bg-slate-900">Duration: <strong>{activeRender.duration_sec}s</strong></div>
                    <div className="p-2 rounded bg-slate-900">Resolution: <strong>{activeRender.width}×{activeRender.height}</strong></div>
                    <div className="p-2 rounded bg-slate-900">Audio: <strong>{activeRender.audio_sample_rate} Hz ({activeRender.audio_channels}ch)</strong></div>
                    <div className="p-2 rounded bg-slate-900">QC Status: <strong className={activeRender.qc_passed ? 'text-emerald-400' : 'text-amber-300'}>{activeRender.qc_passed ? 'PASSED' : 'REVIEW'}</strong></div>
                  </div>
                  <div className="grid grid-cols-2 gap-2">
                    {(activeRender.preview_frames || []).map((f: string, idx: number) => (
                      <img key={idx} src={mediaUrl(f)} alt={`QC Frame ${idx + 1}`} className="rounded border border-slate-700" />
                    ))}
                  </div>
                  <div className="rounded-lg border border-emerald-500/30 bg-emerald-950/20 p-3 space-y-2.5">
                    <div className="text-xs font-bold text-emerald-300">
                      Human Approval → Direct YouTube Channel Upload
                    </div>
                    <p className="text-[11px] text-slate-300">
                      Once you approve this completed video, the system will immediately upload it directly to your connected YouTube channel with SEO metadata and the 1280×720 faceless thumbnail.
                    </p>
                    <div className="grid grid-cols-2 gap-2">
                      <select
                        value={uploadPrivacy}
                        onChange={(e) => setUploadPrivacy(e.target.value)}
                        className="rounded-lg bg-slate-900 border border-slate-700 px-2.5 py-1.5 text-xs"
                      >
                        <option value="public">Public (Go Live Immediately)</option>
                        <option value="unlisted">Unlisted</option>
                        <option value="private">Private</option>
                      </select>
                      <input
                        value={uploadSchedule}
                        onChange={(e) => setUploadSchedule(e.target.value)}
                        placeholder="Optional schedule (ISO IST)"
                        className="rounded-lg bg-slate-900 border border-slate-700 px-2.5 py-1.5 text-xs"
                      />
                    </div>
                    <button
                      onClick={() =>
                        runAction('Approving & Uploading Directly to YouTube', async () => {
                          const res = await api.approveRender(activeRender.id, {
                            auto_upload_to_youtube: true,
                            privacy_status: uploadPrivacy,
                            scheduled_at: uploadSchedule || null,
                          })
                          const up = res?.direct_upload
                          if (up?.youtube_url) {
                            setNotice(`Approved & uploaded directly to YouTube: ${up.youtube_url}`)
                          } else if (up?.error_message) {
                            setNotice(`Render approved! Direct upload note: ${up.error_message}`)
                          } else {
                            setNotice('Render approved and queued for direct YouTube upload.')
                          }
                        })
                      }
                      className="w-full rounded-lg bg-emerald-500 text-slate-950 font-extrabold py-2.5 text-xs hover:bg-emerald-400"
                    >
                      {activeRender.human_approved
                        ? '✓ Human Approved — Re-Trigger Direct YouTube Upload'
                        : '✓ Approve Video & Upload Directly to YouTube'}
                    </button>
                  </div>
                </div>
              </div>
            ) : (
              <div className="rounded-xl border border-slate-800 bg-slate-950/70 p-6 text-sm text-slate-300">
                No MP4 rendered yet for Project #1 — awaiting your approval of the Scene Table to render the SHORT (9:16) first!
              </div>
            )}
          </div>
        )}

        {/* 9. YOUTUBE ACCOUNT & UPLOADS */}
        {tab === 'youtube' && (
          <div className="grid md:grid-cols-2 gap-6">
            <div className="rounded-xl border border-slate-800 bg-slate-950/70 p-5 space-y-3">
              <h2 className="font-bold text-[#F0C75E]">YouTube Data API v3 + OAuth 2.0</h2>
              <div className="text-xs text-slate-300">
                Status: <strong>{overview?.youtube?.connected ? `Connected (${overview.youtube.channel_title})` : 'Not Connected'}</strong>
              </div>
              <div className="text-xs text-slate-400">
                Expected OAuth secrets file: <code>{overview?.youtube?.client_secrets_path}</code>
              </div>
              <button
                onClick={() =>
                  runAction('Starting Google OAuth', async () => {
                    const res = await api.startYouTubeOAuth()
                    window.open(res.auth_url, '_blank')
                  })
                }
                className="rounded-lg bg-sky-500 text-slate-950 font-bold px-4 py-2 text-xs"
              >
                Connect YouTube Channel (OAuth 2.0)
              </button>
            </div>

            <div className="rounded-xl border border-amber-500/30 bg-slate-950/70 p-5 space-y-3">
              <h2 className="font-bold text-amber-300">Mandatory Human Approval Upload Gate</h2>
              <select value={uploadPrivacy} onChange={(e) => setUploadPrivacy(e.target.value)} className="w-full rounded-lg bg-slate-900 border border-slate-700 px-3 py-2 text-sm">
                <option value="private">Private (Recommended First)</option>
                <option value="unlisted">Unlisted</option>
                <option value="public">Public</option>
              </select>
              <input
                value={uploadSchedule}
                onChange={(e) => setUploadSchedule(e.target.value)}
                placeholder="Optional RFC 3339 Schedule (e.g. 2026-12-31T18:00:00+05:30)"
                className="w-full rounded-lg bg-slate-900 border border-slate-700 px-3 py-2 text-xs"
              />
              <label className="flex items-center gap-2 text-xs text-slate-200">
                <input type="checkbox" checked={humanUploadConfirm} onChange={(e) => setHumanUploadConfirm(e.target.checked)} />
                I explicitly approve uploading this verified video to YouTube.
              </label>
              <button
                disabled={!activeProject}
                onClick={() =>
                  runAction('Uploading to YouTube', async () => {
                    const res = await api.uploadToYouTube(activeProject.id, {
                      format: selectedFormat,
                      privacy_status: uploadPrivacy,
                      scheduled_at: uploadSchedule || null,
                      human_approved: humanUploadConfirm,
                    })
                    setNotice(`Upload status: ${res.status} ${res.error_message || res.youtube_video_id || ''}`)
                  })
                }
                className="rounded-lg bg-emerald-500 text-slate-950 font-bold px-4 py-2 text-xs"
              >
                Upload Approved Video
              </button>
            </div>
          </div>
        )}

        {/* 10. COMMENTS AGENT */}
        {tab === 'comments' && (
          <div className="space-y-4">
            <div className="rounded-xl border border-slate-800 bg-slate-950/70 p-4 flex flex-wrap gap-3">
              <input
                value={sampleAuthor}
                onChange={(e) => setSampleAuthor(e.target.value)}
                placeholder="Viewer Name"
                className="rounded-lg bg-slate-900 border border-slate-700 px-3 py-2 text-xs w-40"
              />
              <input
                value={sampleComment}
                onChange={(e) => setSampleComment(e.target.value)}
                placeholder="Test comment in Telugu, Hindi, or English..."
                className="flex-1 rounded-lg bg-slate-900 border border-slate-700 px-3 py-2 text-xs"
              />
              <button
                onClick={() =>
                  runAction('Drafting Comment Reply', async () => {
                    await api.syncComments({ sample_comment: sampleComment, author: sampleAuthor })
                    setSampleComment('')
                  })
                }
                className="rounded-lg bg-[#F0C75E] text-slate-950 font-bold px-4 py-2 text-xs"
              >
                Analyze & Draft Reply
              </button>
            </div>
            <div className="space-y-3">
              {comments.map((c) => (
                <div key={c.id} className="rounded-xl border border-slate-800 bg-slate-950/70 p-4 space-y-2 text-xs">
                  <div className="flex justify-between">
                    <span className="font-bold text-white">{c.author_name} ({c.detected_language.toUpperCase()} · {c.category})</span>
                    <span className="text-sky-400 uppercase">{c.status}</span>
                  </div>
                  <div className="text-slate-300">{c.original_text}</div>
                  <div className="p-2 rounded bg-slate-900 text-emerald-300">Draft Reply: {c.drafted_reply}</div>
                  {c.status === 'pending' && (
                    <button
                      onClick={() => runAction('Approving Reply', async () => { await api.approveComment(c.id, c.drafted_reply) })}
                      className="rounded bg-emerald-500 text-slate-950 font-bold px-3 py-1"
                    >
                      Approve & Post Reply
                    </button>
                  )}
                </div>
              ))}
            </div>
          </div>
        )}

        {/* 11. ANALYTICS */}
        {tab === 'analytics' && (
          <div className="space-y-4">
            <button
              onClick={() => runAction('Generating Weekly Analytics', async () => { await api.generateAnalytics() })}
              className="rounded-lg bg-sky-500 text-slate-950 font-bold px-4 py-2 text-xs"
            >
              Generate Weekly Analytics Report
            </button>
            {analytics.map((a) => (
              <div key={a.id} className="rounded-xl border border-slate-800 bg-slate-950/70 p-4 text-sm">
                <div className="text-xs text-[#F0C75E] font-bold">{a.period_start} → {a.period_end}</div>
                <p className="text-slate-200 mt-1">{a.summary_text}</p>
              </div>
            ))}
          </div>
        )}

        {/* 12. COST & SETTINGS */}
        {tab === 'settings' && (
          <div className="rounded-xl border border-slate-800 bg-slate-950/70 p-5 max-w-xl space-y-4">
            <h2 className="font-bold text-[#F0C75E]">Channel, Budget Guard & Daily IST Schedule</h2>
            <div>
              <label className="block text-xs text-slate-400 mb-1">Channel Name</label>
              <input value={cfgName} onChange={(e) => setCfgName(e.target.value)} className="w-full rounded-lg bg-slate-900 border border-slate-700 px-3 py-2 text-sm" />
            </div>
            <div>
              <label className="block text-xs text-slate-400 mb-1">Daily IST Automation Time (HH:MM, Asia/Kolkata)</label>
              <input value={cfgSchedule} onChange={(e) => setCfgSchedule(e.target.value)} className="w-full rounded-lg bg-slate-900 border border-slate-700 px-3 py-2 text-sm" />
            </div>
            <div className="text-xs text-emerald-300 bg-emerald-500/10 border border-emerald-500/30 rounded-lg p-3">
              Free-First Budget Guard Active: All default agents run at $0.00 locally. Paid APIs require explicit approval.
            </div>
            <button
              onClick={() =>
                runAction('Saving Settings', async () => {
                  await api.updateSettings({ channel_name: cfgName, daily_schedule_ist: cfgSchedule })
                  setNotice('Settings saved and IST scheduler updated.')
                })
              }
              className="rounded-lg bg-[#F0C75E] text-slate-950 font-bold px-4 py-2 text-sm"
            >
              Save Settings
            </button>
          </div>
        )}
      </main>
    </div>
  )
}
