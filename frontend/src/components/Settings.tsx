import { useState } from 'react';
import { useSettingsData } from '../hooks/useApi';
import { Settings as SettingsIcon, ShieldAlert, Database, Trash2, Plus } from 'lucide-react';

export default function Settings() {
  const { status, excluded, addExcluded, removeExcluded, purgeData } = useSettingsData();
  const [newExclusion, setNewExclusion] = useState('');

  const handleAdd = (e: React.FormEvent) => {
    e.preventDefault();
    if (newExclusion.trim()) {
      addExcluded(newExclusion.trim());
      setNewExclusion('');
    }
  };

  return (
    <div className="fade-in" style={{ display: 'flex', flexDirection: 'column', gap: '2rem' }}>
      
      <div className="glass-panel" style={{ display: 'flex', alignItems: 'center', gap: '1rem' }}>
        <SettingsIcon size={32} color="var(--accent-purple)" />
        <div>
          <h2 style={{ margin: 0 }}>System Settings</h2>
          <p className="text-muted" style={{ margin: 0, fontSize: '0.9rem' }}>Manage tracker configuration and database maintenance</p>
        </div>
      </div>

      <div className="grid-2">
        {/* Exclusions Panel */}
        <div className="glass-panel" style={{ display: 'flex', flexDirection: 'column', gap: '1.5rem' }}>
          <h3 style={{ display: 'flex', alignItems: 'center', gap: '0.5rem', margin: 0 }}>
            <ShieldAlert size={20} color="var(--accent-cyan)" /> Tracking Exclusions
          </h3>
          <p className="text-muted" style={{ fontSize: '0.9rem', margin: 0 }}>
            Traffic from these applications will be ignored by the collector.
          </p>

          <form onSubmit={handleAdd} style={{ display: 'flex', gap: '0.5rem' }}>
            <input 
              type="text" 
              placeholder="e.g. Code.exe, spotify.exe" 
              className="input-field" 
              value={newExclusion}
              onChange={e => setNewExclusion(e.target.value)}
            />
            <button type="submit" className="btn btn-primary" style={{ display: 'flex', alignItems: 'center', gap: '0.25rem', whiteSpace: 'nowrap' }}>
              <Plus size={16} /> Add
            </button>
          </form>

          <ul style={{ listStyle: 'none', padding: 0, margin: 0, display: 'flex', flexDirection: 'column', gap: '0.5rem', maxHeight: '250px', overflowY: 'auto' }}>
            {excluded.map(ex => (
              <li key={ex} style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', background: 'rgba(255,255,255,0.02)', padding: '0.5rem 1rem', borderRadius: '6px' }}>
                <span>{ex}</span>
                <button onClick={() => removeExcluded(ex)} className="btn btn-danger" style={{ padding: '0.25rem 0.5rem', fontSize: '0.8rem' }}>
                  Remove
                </button>
              </li>
            ))}
            {excluded.length === 0 && <li className="text-muted" style={{ fontStyle: 'italic' }}>No excluded applications.</li>}
          </ul>
        </div>

        {/* Database Maintenance Panel */}
        <div className="glass-panel" style={{ display: 'flex', flexDirection: 'column', gap: '1.5rem' }}>
          <h3 style={{ display: 'flex', alignItems: 'center', gap: '0.5rem', margin: 0 }}>
            <Database size={20} color="var(--accent-purple)" /> Database Maintenance
          </h3>
          
          {status && status.db_stats && (
            <div style={{ display: 'flex', flexDirection: 'column', gap: '0.75rem', background: 'rgba(0,0,0,0.2)', padding: '1rem', borderRadius: '8px' }}>
              <div style={{ display: 'flex', justifyContent: 'space-between' }}>
                <span className="text-muted">DB Size:</span>
                <strong style={{ color: 'var(--accent-cyan)' }}>{status.db_stats.db_size_mb.toFixed(2)} MB</strong>
              </div>
              <div style={{ display: 'flex', justifyContent: 'space-between' }}>
                <span className="text-muted">Bandwidth Snapshots:</span>
                <strong>{status.db_stats.bandwidth_snapshots.toLocaleString()}</strong>
              </div>
              <div style={{ display: 'flex', justifyContent: 'space-between' }}>
                <span className="text-muted">Connections Logged:</span>
                <strong>{status.db_stats.connections.toLocaleString()}</strong>
              </div>
              <div style={{ display: 'flex', justifyContent: 'space-between' }}>
                <span className="text-muted">DNS Cache Entries:</span>
                <strong>{status.db_stats.dns_cache.toLocaleString()}</strong>
              </div>
              <div style={{ display: 'flex', justifyContent: 'space-between' }}>
                <span className="text-muted">Excluded Apps:</span>
                <strong>{status.db_stats.excluded_apps}</strong>
              </div>
              <div style={{ display: 'flex', justifyContent: 'space-between', borderTop: '1px solid var(--border-color)', paddingTop: '0.75rem', marginTop: '0.25rem' }}>
                <span className="text-muted">Uptime:</span>
                <strong>{Math.floor(status.uptime_seconds / 60)} min</strong>
              </div>
              <div style={{ display: 'flex', justifyContent: 'space-between' }}>
                <span className="text-muted">Collector:</span>
                <strong style={{ color: status.collector_running ? 'var(--accent-green)' : '#ef4444' }}>
                  {status.collector_running ? 'Running' : 'Stopped'}
                </strong>
              </div>
            </div>
          )}

          <div style={{ marginTop: 'auto', borderTop: '1px solid var(--border-color)', paddingTop: '1rem' }}>
            <p className="text-muted" style={{ fontSize: '0.85rem', marginBottom: '1rem' }}>
              Purge historical records older than a specific timeframe to free up disk space.
            </p>
            <div style={{ display: 'flex', gap: '0.5rem' }}>
              <button onClick={() => { if(confirm('Purge data older than 7 days?')) purgeData(7); }} className="btn" style={{ flex: 1 }}>
                &gt; 7 Days
              </button>
              <button onClick={() => { if(confirm('Purge data older than 30 days?')) purgeData(30); }} className="btn" style={{ flex: 1 }}>
                &gt; 30 Days
              </button>
              <button onClick={() => { if(confirm('Purge ALL data?')) purgeData(0); }} className="btn btn-danger" style={{ flex: 1, display: 'flex', justifyContent: 'center', alignItems: 'center', gap: '0.25rem' }}>
                <Trash2 size={16} /> All
              </button>
            </div>
          </div>

        </div>
      </div>
    </div>
  );
}
