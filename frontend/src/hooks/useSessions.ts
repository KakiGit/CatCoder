import { useState, useEffect, useCallback } from 'react';
import { fetchSessions, fetchSession } from '../api/client';
import type { Session } from '../types/session';

export function useSessions() {
  const [sessions, setSessions] = useState<Session[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  const loadSessions = useCallback(async () => {
    try {
      setLoading(true);
      const sessionIds = await fetchSessions();
      const sessionDetails = await Promise.all(
        sessionIds.map(async (s) => {
          try {
            return await fetchSession(s.id);
          } catch {
            return null;
          }
        })
      );
      setSessions(sessionDetails.filter((s): s is Session => s !== null));
      setError(null);
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Failed to load sessions');
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    loadSessions();
  }, [loadSessions]);

  const getSession = useCallback(
    (id: string) => sessions.find((s) => s.id === id),
    [sessions]
  );

  return { sessions, loading, error, getSession, reload: loadSessions };
}