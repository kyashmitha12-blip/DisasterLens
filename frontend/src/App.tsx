import { useCallback, useEffect, useState } from 'react'
import {
  Activity, AlertTriangle, ArrowDownRight, ArrowUpRight, Bell, ChevronDown,
  CircleHelp, Clock3, CloudUpload, Compass, Database, FileSearch, LayoutDashboard,
  Map, Menu, RefreshCw, ShieldCheck, Target, Waves, X,
} from 'lucide-react'
import { getDashboard, type Dashboard } from './api'
import UploadsPage from './UploadsPage'

const navigation = [
  { label: 'Overview', key: 'overview' as const, icon: LayoutDashboard },
  { label: 'Data Analysis', key: 'uploads' as const, icon: CloudUpload },
  { label: 'Detection & Damage', key: null, icon: Target },
  { label: 'Intelligence Map', key: null, icon: Map },
  { label: 'Uncertainty & Inspection', key: null, icon: Compass },
  { label: 'Response Planning', key: null, icon: FileSearch },
  { label: 'Emergency Alerts', key: null, icon: Bell, badge: true },
]

function formatTime(value: string) {
  return new Intl.DateTimeFormat(undefined, { dateStyle: 'medium', timeStyle: 'short' }).format(new Date(value))
}

function App() {
  const [data, setData] = useState<Dashboard | null>(null)
  const [error, setError] = useState('')
  const [loading, setLoading] = useState(true)
  const [menuOpen, setMenuOpen] = useState(false)
  const [page, setPage] = useState<'overview' | 'uploads'>('overview')

  const refresh = useCallback(async (signal?: AbortSignal) => {
    setLoading(true)
    setError('')
    try { setData(await getDashboard(signal)) }
    catch (cause) {
      if (cause instanceof DOMException && cause.name === 'AbortError') return
      setError(cause instanceof Error ? cause.message : 'Could not load dashboard data.')
    } finally { if (!signal?.aborted) setLoading(false) }
  }, [])

  useEffect(() => {
    const controller = new AbortController()
    void refresh(controller.signal)
    return () => controller.abort()
  }, [refresh])

  const metric = (key: keyof Pick<Dashboard, 'datasets' | 'detections' | 'verification_locations' | 'high_priority' | 'pending_alerts'>) => data?.[key].value ?? 0

  return <div className="app-shell">
    <aside className={`sidebar ${menuOpen ? 'sidebar-open' : ''}`}>
      <div className="brand"><div className="brand-mark"><Waves size={21} strokeWidth={2.4} /></div><div><strong>DisasterLens</strong><span>INTELLIGENCE PLATFORM</span></div><button className="icon-button sidebar-close" aria-label="Close navigation" onClick={() => setMenuOpen(false)}><X size={18}/></button></div>
      <div className="workspace-label">WORKSPACE</div>
      <nav aria-label="Main navigation">{navigation.map(({ label, icon: Icon, key, badge }) => {
        const active = key === page
        const available = key !== null
        return <button key={label} className={`nav-item ${active ? 'active' : available ? '' : 'planned'}`} onClick={() => { if (key) { setPage(key); setMenuOpen(false) } }} disabled={!available} aria-current={active ? 'page' : undefined} title={available ? undefined : 'Planned for a later implementation phase'}><Icon size={17} strokeWidth={1.8}/><span>{label}</span>{badge && metric('pending_alerts') > 0 && <em className="nav-badge">{metric('pending_alerts')}</em>}</button>
      })}</nav>
      <div className="sidebar-bottom"><div className="help-box"><div className="help-icon"><CircleHelp size={17}/></div><div><strong>Need guidance?</strong><p>Review how findings and uncertainty are reported.</p><span className="text-button" title="Guidance content will be added with the analysis workflow">Field guide planned <ArrowUpRight size={13}/></span></div></div><div className="profile"><div className="avatar">DL</div><div className="profile-info"><strong>Operations team</strong><span>Analyst workspace</span></div><ChevronDown size={15} className="muted-icon"/></div></div>
    </aside>
    {menuOpen && <button className="scrim" aria-label="Close navigation overlay" onClick={() => setMenuOpen(false)} />}

    <main className="main-area">
      <header className="topbar"><div className="topbar-left"><button className="icon-button menu-trigger" aria-label="Open navigation" onClick={() => setMenuOpen(true)}><Menu size={19}/></button><span className="crumb">Operations</span><span className="crumb-slash">/</span><span className="crumb-current">{page === 'overview' ? 'Overview' : 'Data analysis'}</span></div><div className="topbar-right"><div className="system-status"><span className={`status-dot ${error ? 'offline' : loading ? 'checking' : 'online'}`}></span>{error ? 'API unavailable' : loading ? 'Connecting' : 'API connected'}</div><span className="notification-indicator" aria-label={`${metric('pending_alerts')} pending admin alerts`} title={`${metric('pending_alerts')} pending admin alerts`}><Bell size={18}/>{metric('pending_alerts') > 0 && <i/>}</span><div className="top-avatar">OT</div></div></header>

      <div className="content-wrap">
        {page === 'overview' ? <>
        <div className="page-heading"><div><div className="eyebrow"><span className="eyebrow-line"></span> FLOOD RESPONSE WORKSPACE</div><h1>Command overview</h1><p className="page-subtitle">A clear view of the evidence collected and the work that needs review.</p></div><button className="secondary-button" onClick={() => void refresh()} disabled={loading}><RefreshCw size={15} className={loading ? 'spin' : ''}/> Refresh data</button></div>

        {error && <div className="error-banner" role="alert"><AlertTriangle size={17}/><div><strong>Dashboard data could not be loaded</strong><span>{error}. Check that the API is running, then try again.</span></div><button className="secondary-button" onClick={() => void refresh()}>Retry</button></div>}

        <section className="metric-grid" aria-label="Operational metrics">
          <MetricCard label="Uploaded datasets" value={metric('datasets')} icon={Database} tone="blue" foot="Images and video records" loading={loading || !data}/>
          <MetricCard label="Detected objects" value={metric('detections')} icon={Target} tone="slate" foot="Stored model findings" loading={loading || !data}/>
          <MetricCard label="Needs verification" value={metric('verification_locations')} icon={FileSearch} tone="amber" foot="Open inspection tasks" loading={loading || !data}/>
          <MetricCard label="High priority" value={metric('high_priority')} icon={AlertTriangle} tone="red" foot="Open priority inspections" loading={loading || !data}/>
        </section>

        <section className="overview-grid">
          <div className="panel incident-panel"><div className="panel-header"><div><div className="section-kicker">CURRENT INCIDENT</div><h2>Situation summary</h2></div><span className="source-chip"><Database size={12}/> Database records</span></div>
            {data?.active_incident ? <div className="incident-detail"><div className="incident-title-row"><div className="incident-symbol"><Waves size={18}/></div><div><h3>{data.active_incident.name}</h3><span className="incident-state"><i/> {data.active_incident.status}</span></div><span className="incident-date">Opened {formatTime(data.active_incident.created_at)}</span></div><p>{data.active_incident.summary || 'No incident summary has been recorded.'}</p></div> : <div className="empty-incident"><div className="empty-icon"><Activity size={21}/></div><div><strong>{loading ? 'Loading incident record?' : error ? 'Incident record unavailable' : 'No active incident recorded'}</strong><p>{error ? 'The incident state cannot be confirmed until the API is available.' : 'When an incident is added to the system, its verified summary will appear here.'}</p></div></div>}
            <div className="incident-foot"><span><ShieldCheck size={14}/> Model outputs require human review</span><span className="foot-separator"></span><span>Summary reflects stored records</span></div>
          </div>
          <div className="panel alert-panel"><div className="panel-header"><div><div className="section-kicker">ADMIN QUEUE</div><h2>Alert review</h2></div><div className="alert-count">{data ? metric('pending_alerts') : '?'}<span>pending</span></div></div><div className="alert-state-card"><div className="alert-state-icon"><Bell size={17}/></div><div><strong>{!data ? 'Alert queue unavailable' : metric('pending_alerts') ? 'Drafts require admin review' : 'No pending alert drafts'}</strong><p>{error ? 'Queue status cannot be confirmed until the API is available.' : metric('pending_alerts') ? 'Review source evidence and approve before any alert is published.' : 'AI cannot publish public warnings. Admin review is required.'}</p></div></div><div className="alert-bottom"><span className="approval-label"><ShieldCheck size={14}/> Human approval required</span><span className="quiet-action" title="Alert management is scheduled for Phase 7">Alert centre planned <ArrowUpRight size={14}/></span></div></div>
        </section>

        <section className="lower-grid">
          <div className="panel activity-panel"><div className="panel-header"><div><div className="section-kicker">LATEST RECORDS</div><h2>Recent analysis activity</h2></div><span className="activity-total"><Clock3 size={13}/> Last 6 jobs</span></div>
            {data?.recent_activity.length ? <div className="activity-list">{data.recent_activity.map(item => <div className="activity-row" key={item.id}><div className="file-icon"><FileSearch size={16}/></div><div className="activity-main"><strong>{item.dataset_name}</strong><span>Analysis job #{item.id}</span></div><span className={`job-status status-${item.status.replace(/[^a-z0-9_-]/gi, '').toLowerCase()}`}>{item.status.replaceAll('_', ' ')}</span><time>{formatTime(item.created_at)}</time></div>)}</div> : <div className="empty-activity"><div className="empty-icon"><Clock3 size={20}/></div><div><strong>{loading ? 'Loading recent records?' : error ? 'Activity records unavailable' : 'No analysis activity yet'}</strong><p>{error ? 'Recent jobs cannot be confirmed until the API is available.' : loading ? 'Retrieving the latest jobs from the database.' : 'Uploaded datasets and analysis jobs will appear here once recorded.'}</p></div></div>}
            <div className="table-note">Activity is loaded from saved analysis jobs. No demo events are shown.</div>
          </div>
          <div className="panel map-panel"><div className="panel-header"><div><div className="section-kicker">SPATIAL COVERAGE</div><h2>Map preview</h2></div><Map size={17} className="map-header-icon"/></div><div className="map-placeholder"><div className="map-center"><div className="map-pin"><Map size={17}/></div><strong>Interactive map planned for Phase 6</strong><span>Georeferenced observations will appear here when available.</span></div></div><div className="map-legend"><span><ShieldCheck size={13}/> Location provenance will be recorded with observations</span></div></div>
        </section>
        <footer className="page-footer"><span><span className="footer-mark"><Waves size={13}/></span> DisasterLens AI <b>?</b> Uncertainty-aware flood assessment</span><span><span className="footer-indicator"></span> Decision support only ? Not an official emergency service</span></footer>
        </> : <UploadsPage onUploaded={() => { void refresh() }} />}
      </div>
    </main>
  </div>
}

function MetricCard({ label, value, icon: Icon, tone, foot, loading }: { label: string; value: number; icon: typeof Database; tone: string; foot: string; loading: boolean }) {
  return <article className="metric-card"><div className="metric-top"><span className="metric-label">{label}</span><span className={`metric-icon ${tone}`}><Icon size={17} strokeWidth={1.8}/></span></div><div className="metric-value">{loading ? <span className="skeleton-value">?</span> : value.toLocaleString()}</div><div className="metric-foot"><span className={`metric-foot-icon ${tone}`}>{tone === 'red' || tone === 'amber' ? <ArrowUpRight size={13}/> : <ArrowDownRight size={13}/>}</span>{foot}</div><div className={`metric-accent ${tone}`}></div></article>
}

export default App
