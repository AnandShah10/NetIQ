import { BarChart, Bar, XAxis, YAxis, Tooltip, ResponsiveContainer, Cell } from 'recharts';

function formatBytes(bytes: number) {
  if (bytes === 0) return '0 B';
  const k = 1024;
  const sizes = ['B', 'KB', 'MB', 'GB'];
  const i = Math.floor(Math.log(bytes) / Math.log(k));
  return parseFloat((bytes / Math.pow(k, i)).toFixed(1)) + ' ' + sizes[i];
}

export default function TopApps({ apps }: { apps: any[] }) {
  const CustomTooltip = ({ active, payload }: any) => {
    if (active && payload && payload.length) {
      const app = payload[0].payload;
      return (
        <div className="custom-tooltip">
          <p>{app.process_name}</p>
          <div className="label">Total: {formatBytes(app.total_bytes)}</div>
          <div className="label">Down: {formatBytes(app.total_recv)}</div>
          <div className="label">Up: {formatBytes(app.total_sent)}</div>
        </div>
      );
    }
    return null;
  };

  return (
    <div className="glass-panel" style={{ height: '350px', display: 'flex', flexDirection: 'column' }}>
      <h2 style={{ marginBottom: '1rem' }}>Top Applications</h2>
      <div style={{ flex: 1, minHeight: 0 }}>
        <ResponsiveContainer width="100%" height="100%">
          <BarChart data={apps} layout="vertical" margin={{ top: 0, right: 30, left: 0, bottom: 0 }}>
            <XAxis type="number" hide />
            <YAxis 
              dataKey="process_name" 
              type="category" 
              axisLine={false} 
              tickLine={false} 
              tick={{ fill: 'var(--text-main)', fontSize: 12 }} 
              width={150} 
            />
            <Tooltip cursor={{ fill: 'rgba(255, 255, 255, 0.05)' }} content={<CustomTooltip />} />
            <Bar dataKey="total_bytes" radius={[0, 4, 4, 0]}>
              {apps.map((_, index) => (
                <Cell key={`cell-${index}`} fill={index % 2 === 0 ? 'var(--accent-cyan)' : 'var(--accent-purple)'} />
              ))}
            </Bar>
          </BarChart>
        </ResponsiveContainer>
      </div>
    </div>
  );
}
