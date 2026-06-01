export default function DomainsTable({ domains }: { domains: any[] }) {
  return (
    <div className="glass-panel" style={{ overflowX: 'auto' }}>
      <h2 style={{ marginBottom: '1rem' }}>Top Domains</h2>
      <table className="data-table">
        <thead>
          <tr>
            <th>Domain</th>
            <th>Connections</th>
            <th>Applications</th>
          </tr>
        </thead>
        <tbody>
          {domains.map((domain, i) => (
            <tr key={i}>
              <td style={{ fontWeight: 500 }}>{domain.remote_hostname}</td>
              <td style={{ color: 'var(--accent-cyan)' }}>{domain.connection_count}</td>
              <td className="text-muted" style={{ maxWidth: '300px', whiteSpace: 'nowrap', overflow: 'hidden', textOverflow: 'ellipsis' }}>
                {domain.apps}
              </td>
            </tr>
          ))}
          {domains.length === 0 && (
            <tr>
              <td colSpan={3} style={{ textAlign: 'center', padding: '2rem' }} className="text-muted">
                No domain data available
              </td>
            </tr>
          )}
        </tbody>
      </table>
    </div>
  );
}
