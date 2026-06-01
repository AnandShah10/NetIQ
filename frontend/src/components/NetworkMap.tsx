import { useActiveConnections } from '../hooks/useApi';
import { Share2, Server, AppWindow } from 'lucide-react';

export default function NetworkMap() {
  const { connections } = useActiveConnections();

  // Group connections by application
  const appGroups: Record<string, Set<string>> = {};
  connections.forEach(conn => {
    if (!appGroups[conn.process_name]) {
      appGroups[conn.process_name] = new Set();
    }
    appGroups[conn.process_name].add(conn.remote_hostname || conn.remote_ip);
  });

  const apps = Object.keys(appGroups).sort();

  return (
    <div className="fade-in" style={{ display: 'flex', flexDirection: 'column', gap: '2rem' }}>
      <div className="glass-panel">
        <h2><Share2 size={24} color="var(--accent-cyan)" /> Network Topology Map</h2>
        <p className="text-muted">A real-time structural view of local applications and their remote connections.</p>
      </div>

      <div className="grid-2">
        {apps.length === 0 ? (
          <div className="glass-panel text-muted" style={{ gridColumn: '1 / -1', textAlign: 'center', padding: '3rem' }}>
            No active external connections detected.
          </div>
        ) : (
          apps.map(app => (
            <div key={app} className="glass-panel" style={{ display: 'flex', flexDirection: 'column', gap: '1rem' }}>
              <div style={{ display: 'flex', alignItems: 'center', gap: '0.75rem', borderBottom: '1px solid var(--border-color)', paddingBottom: '0.75rem' }}>
                <AppWindow color="var(--accent-purple)" size={20} />
                <strong style={{ fontSize: '1.1rem' }}>{app}</strong>
                <span style={{ marginLeft: 'auto', fontSize: '0.8rem', background: 'rgba(255,255,255,0.1)', padding: '0.2rem 0.5rem', borderRadius: '12px' }}>
                  {appGroups[app].size} Destinations
                </span>
              </div>
              <ul style={{ listStyle: 'none', padding: 0, margin: 0, display: 'flex', flexDirection: 'column', gap: '0.5rem', maxHeight: '200px', overflowY: 'auto' }}>
                {Array.from(appGroups[app]).map(dest => (
                  <li key={dest} style={{ display: 'flex', alignItems: 'center', gap: '0.5rem', color: 'var(--text-muted)', fontSize: '0.9rem' }}>
                    <Server size={14} color="var(--accent-cyan)" />
                    <span style={{ whiteSpace: 'nowrap', overflow: 'hidden', textOverflow: 'ellipsis' }}>{dest}</span>
                  </li>
                ))}
              </ul>
            </div>
          ))
        )}
      </div>
    </div>
  );
}
