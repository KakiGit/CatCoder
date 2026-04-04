import { useSessions } from '../hooks/useSessions';
import { SessionCard } from './SessionCard';
import { useNavigate } from 'react-router-dom';
import { RefreshCw } from 'lucide-react';

export function SessionList() {
  const { sessions, loading, error, reload } = useSessions();
  const navigate = useNavigate();

  if (loading) {
    return (
      <div className="flex items-center justify-center py-12 text-gray-400">
        Loading sessions...
      </div>
    );
  }

  if (error) {
    return (
      <div className="flex flex-col items-center justify-center py-12 text-red-400 gap-3">
        <div>Error: {error}</div>
        <button
          onClick={reload}
          className="px-4 py-2 bg-gray-700 hover:bg-gray-600 rounded text-white text-sm"
        >
          Retry
        </button>
      </div>
    );
  }

  return (
    <div className="space-y-4">
      <div className="flex items-center justify-between">
        <h2 className="text-lg font-semibold text-white">Recent Sessions</h2>
        <button
          onClick={reload}
          className="p-2 hover:bg-gray-700 rounded text-gray-400 hover:text-white"
          title="Refresh"
        >
          <RefreshCw className="w-4 h-4" />
        </button>
      </div>

      {sessions.length === 0 ? (
        <div className="text-center text-gray-500 py-12">
          No sessions yet. Press a button to start!
        </div>
      ) : (
        <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-4">
          {sessions.map((session) => (
            <SessionCard
              key={session.id}
              session={session}
              onClick={() => navigate(`/session/${session.id}`)}
            />
          ))}
        </div>
      )}
    </div>
  );
}