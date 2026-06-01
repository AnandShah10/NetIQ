import { useState } from 'react';
import { Activity, LayoutDashboard, Share2, Settings as SettingsIcon, Menu, X, ArrowDown, ArrowUp } from 'lucide-react';
import { useLiveStats, useTopApps, useTopDomains } from './hooks/useApi';
import LiveGraph from './components/LiveGraph';
import TopApps from './components/TopApps';
import DomainsTable from './components/DomainsTable';
import NetworkMap from './components/NetworkMap';
import Settings from './components/Settings';

function formatBytes(bytes: number) {
  if (!bytes) return '0 B';
  const k = 1024;
  const sizes = ['B', 'KB', 'MB', 'GB'];
  const i = Math.floor(Math.log(bytes) / Math.log(k));
  return parseFloat((bytes / Math.pow(k, i)).toFixed(1)) + ' ' + sizes[i];
}

function formatSpeed(bytesPerSec: number) {
  if (!bytesPerSec) return '0 B/s';
  const k = 1024;
  const sizes = ['B/s', 'KB/s', 'MB/s', 'GB/s'];
  const i = Math.floor(Math.log(bytesPerSec) / Math.log(k));
  return parseFloat((bytesPerSec / Math.pow(k, i)).toFixed(1)) + ' ' + sizes[i];
}

function Dashboard() {
  const { data: liveData, history: liveHistory } = useLiveStats();
  const { apps } = useTopApps();
  const { domains } = useTopDomains();

  return (
    <div className="fade-in" style={{ display: 'flex', flexDirection: 'column', gap: '2rem' }}>
      <header style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', flexWrap: 'wrap', gap: '1rem' }}>
        <div>
          <h2 style={{ fontSize: '1.5rem', margin: 0 }}>Overview</h2>
          <p className="text-muted" style={{ fontSize: '0.875rem', marginTop: '0.25rem' }}>Real-time network traffic analysis</p>
        </div>
        {liveData && (
          <div className="stat-pills">
            <div className="glass-panel stat-pill">
              <span className="text-muted" style={{ fontSize: '0.7rem', textTransform: 'uppercase', letterSpacing: '0.05em' }}>
                <ArrowDown size={12} style={{ display: 'inline', verticalAlign: 'middle' }} /> Down
              </span>
              <span style={{ fontSize: '1.15rem', fontWeight: 600, color: 'var(--accent-cyan)' }}>{formatSpeed(liveData.bytes_recv_per_sec)}</span>
            </div>
            <div className="glass-panel stat-pill">
              <span className="text-muted" style={{ fontSize: '0.7rem', textTransform: 'uppercase', letterSpacing: '0.05em' }}>
                <ArrowUp size={12} style={{ display: 'inline', verticalAlign: 'middle' }} /> Up
              </span>
              <span style={{ fontSize: '1.15rem', fontWeight: 600, color: 'var(--accent-purple)' }}>{formatSpeed(liveData.bytes_sent_per_sec)}</span>
            </div>
            <div className="glass-panel stat-pill">
              <span className="text-muted" style={{ fontSize: '0.7rem', textTransform: 'uppercase', letterSpacing: '0.05em' }}>Total</span>
              <span style={{ fontSize: '1.15rem', fontWeight: 600, color: 'var(--accent-green)' }}>{formatBytes(liveData.total_bytes_recv + liveData.total_bytes_sent)}</span>
            </div>
          </div>
        )}
      </header>
      <div className="grid-2">
        <LiveGraph data={liveHistory} />
        <TopApps apps={apps} />
      </div>
      <DomainsTable domains={domains} />
    </div>
  );
}

function App() {
  const [activeTab, setActiveTab] = useState<'dashboard' | 'map' | 'settings'>('dashboard');
  const [sidebarOpen, setSidebarOpen] = useState(false);
  const { error: liveErr } = useLiveStats();

  const switchTab = (tab: 'dashboard' | 'map' | 'settings') => {
    setActiveTab(tab);
    setSidebarOpen(false); // close sidebar on mobile after selecting
  };

  return (
    <div className="app-container">
      {/* Mobile hamburger */}
      <button className="menu-toggle" onClick={() => setSidebarOpen(!sidebarOpen)}>
        {sidebarOpen ? <X size={22} /> : <Menu size={22} />}
      </button>

      {/* Mobile overlay */}
      <div className={`sidebar-overlay ${sidebarOpen ? 'visible' : ''}`} onClick={() => setSidebarOpen(false)} />

      {/* Sidebar */}
      <aside className={`sidebar ${sidebarOpen ? 'open' : ''}`}>
        <div style={{ padding: '0.75rem 0 1.5rem 0', display: 'flex', alignItems: 'center', gap: '0.75rem' }}>
          <div style={{ background: 'linear-gradient(135deg, var(--accent-purple), var(--accent-cyan))', padding: '0.5rem', borderRadius: '10px', flexShrink: 0 }}>
            <Activity size={22} color="#fff" />
          </div>
          <div>
            <h1 style={{ margin: 0, fontSize: '1.15rem', letterSpacing: '-0.04em' }}>NetIQ</h1>
            <span className="text-muted" style={{ fontSize: '0.7rem' }}>Internet Usage Tracker</span>
          </div>
        </div>

        <nav style={{ display: 'flex', flexDirection: 'column', gap: '0.35rem' }}>
          <a href="#" onClick={(e) => { e.preventDefault(); switchTab('dashboard'); }} className={`nav-link ${activeTab === 'dashboard' ? 'active' : ''}`}>
            <LayoutDashboard size={18} /> Dashboard
          </a>
          <a href="#" onClick={(e) => { e.preventDefault(); switchTab('map'); }} className={`nav-link ${activeTab === 'map' ? 'active' : ''}`}>
            <Share2 size={18} /> Network Map
          </a>
          <a href="#" onClick={(e) => { e.preventDefault(); switchTab('settings'); }} className={`nav-link ${activeTab === 'settings' ? 'active' : ''}`}>
            <SettingsIcon size={18} /> Settings
          </a>
        </nav>

        <div style={{ marginTop: 'auto', display: 'flex', flexDirection: 'column', gap: '0.75rem' }}>
          {liveErr && (
            <div className="fade-in" style={{ background: 'rgba(239, 68, 68, 0.1)', border: '1px solid rgba(239, 68, 68, 0.2)', padding: '0.75rem', borderRadius: '8px', color: '#ef4444', fontSize: '0.8rem' }}>
              ⚠ Backend disconnected
            </div>
          )}
          <div className="text-muted" style={{ fontSize: '0.7rem', textAlign: 'center', opacity: 0.5 }}>
            v0.1.0 · All data stays local
          </div>
        </div>
      </aside>

      {/* Main Content */}
      <main className="main-content">
        {activeTab === 'dashboard' && <Dashboard />}
        {activeTab === 'map' && <NetworkMap />}
        {activeTab === 'settings' && <Settings />}
      </main>
    </div>
  );
}

export default App;
