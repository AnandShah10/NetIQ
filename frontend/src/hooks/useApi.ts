import { useState, useEffect } from 'react';

const API_BASE = 'http://127.0.0.1:8000/api';

export function useLiveStats() {
  const [data, setData] = useState<any>(null);
  const [history, setHistory] = useState<any[]>([]);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    let active = true;
    const fetchStats = async () => {
      try {
        const res = await fetch(`${API_BASE}/stats/live`);
        if (!res.ok) throw new Error('API Error');
        const json = await res.json();
        if (active) {
          setData(json);
          setHistory((prev) => {
            const next = [...prev, json].slice(-30); // Keep last 30 data points for live graph
            return next;
          });
          setError(null);
        }
      } catch (err: any) {
        if (active) setError(err.message);
      }
    };

    fetchStats();
    const interval = setInterval(fetchStats, 2000);
    return () => {
      active = false;
      clearInterval(interval);
    };
  }, []);

  return { data, history, error };
}

export function useTopApps() {
  const [apps, setApps] = useState<any[]>([]);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    let active = true;
    const fetchApps = async () => {
      try {
        const res = await fetch(`${API_BASE}/apps/top?limit=10`);
        if (!res.ok) throw new Error('API Error');
        const json = await res.json();
        if (active) {
          setApps(json.apps);
          setError(null);
        }
      } catch (err: any) {
        if (active) setError(err.message);
      }
    };

    fetchApps();
    const interval = setInterval(fetchApps, 10000); // refresh every 10s
    return () => {
      active = false;
      clearInterval(interval);
    };
  }, []);

  return { apps, error };
}

export function useTopDomains() {
  const [domains, setDomains] = useState<any[]>([]);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    let active = true;
    const fetchDomains = async () => {
      try {
        const res = await fetch(`${API_BASE}/domains/top?limit=15`);
        if (!res.ok) throw new Error('API Error');
        const json = await res.json();
        if (active) {
          setDomains(json.domains);
          setError(null);
        }
      } catch (err: any) {
        if (active) setError(err.message);
      }
    };

    fetchDomains();
    const interval = setInterval(fetchDomains, 10000); // refresh every 10s
    return () => {
      active = false;
      clearInterval(interval);
    };
  }, []);

  return { domains, error };
}

export function useActiveConnections() {
  const [connections, setConnections] = useState<any[]>([]);
  
  useEffect(() => {
    let active = true;
    const fetchConns = async () => {
      try {
        const res = await fetch(`${API_BASE}/connections/active`);
        if (!res.ok) return;
        const json = await res.json();
        if (active) setConnections(json.connections);
      } catch (err) {}
    };
    fetchConns();
    const interval = setInterval(fetchConns, 5000);
    return () => { active = false; clearInterval(interval); };
  }, []);

  return { connections };
}

export function useSettingsData() {
  const [status, setStatus] = useState<any>(null);
  const [excluded, setExcluded] = useState<string[]>([]);
  const [refreshTrigger, setRefreshTrigger] = useState(0);

  const refresh = () => setRefreshTrigger(r => r + 1);

  useEffect(() => {
    const load = async () => {
      try {
        const [statRes, exclRes] = await Promise.all([
          fetch(`${API_BASE}/status`),
          fetch(`${API_BASE}/excluded`)
        ]);
        if (statRes.ok) setStatus(await statRes.json());
        if (exclRes.ok) {
          const exJson = await exclRes.json();
          setExcluded(exJson.excluded);
        }
      } catch (e) {}
    };
    load();
  }, [refreshTrigger]);

  const addExcluded = async (name: string) => {
    await fetch(`${API_BASE}/excluded`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ process_name: name })
    });
    refresh();
  };

  const removeExcluded = async (name: string) => {
    await fetch(`${API_BASE}/excluded/${name}`, { method: 'DELETE' });
    refresh();
  };

  const purgeData = async (days: number) => {
    await fetch(`${API_BASE}/maintenance/purge?days=${days}`, { method: 'POST' });
    refresh();
  };

  return { status, excluded, addExcluded, removeExcluded, purgeData, refresh };
}
