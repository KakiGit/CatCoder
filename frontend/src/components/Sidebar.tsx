import { useState, useEffect } from 'react';
import { fetchCurrentSession, endCurrentSession } from '../api/client';
import type { Session } from '../types/session';
import { Home, Video, Settings, Circle } from 'lucide-react';
import { Link, useLocation } from 'react-router-dom';

export function Sidebar() {
  const location = useLocation();
  const [currentSession, setCurrentSession] = useState<Session | null>(null);

  useEffect(() => {
    const poll = async () => {
      try {
        const session = await fetchCurrentSession();
        setCurrentSession(session);
      } catch {
        setCurrentSession(null);
      }
    };

    poll();
    const interval = setInterval(poll, 5000);
    return () => clearInterval(interval);
  }, []);

  const handleEndSession = async () => {
    try {
      await endCurrentSession();
      setCurrentSession(null);
    } catch (err) {
      console.error('Failed to end session:', err);
    }
  };

  const isActive = (path: string) => location.pathname === path;

  return (
    <aside className="w-64 bg-gray-900 border-r border-gray-700 flex flex-col">
      <div className="p-4 border-b border-gray-700">
        <h1 className="text-xl font-bold text-white">Button Coder</h1>
        <p className="text-xs text-gray-400 mt-1">Dashboard</p>
      </div>

      <nav className="flex-1 p-4">
        <ul className="space-y-2">
          <li>
            <Link
              to="/"
              className={`flex items-center gap-3 px-3 py-2 rounded ${
                isActive('/') ? 'bg-blue-500 text-white' : 'text-gray-300 hover:bg-gray-800'
              }`}
            >
              <Home className="w-5 h-5" />
              Dashboard
            </Link>
          </li>
          <li>
            <Link
              to="/sessions"
              className={`flex items-center gap-3 px-3 py-2 rounded ${
                isActive('/sessions') ? 'bg-blue-500 text-white' : 'text-gray-300 hover:bg-gray-800'
              }`}
            >
              <Video className="w-5 h-5" />
              Sessions
            </Link>
          </li>
        </ul>
      </nav>

      <div className="p-4 border-t border-gray-700">
        {currentSession ? (
          <div className="space-y-2">
            <div className="flex items-center gap-2 text-sm">
              <Circle className="w-3 h-3 text-green-500 fill-green-500 animate-pulse" />
              <span className="text-green-400">Recording</span>
            </div>
            <div className="text-xs text-gray-400">
              Session: {currentSession.id}
            </div>
            <div className="text-xs text-gray-400">
              Duration: {Math.floor(currentSession.duration)}s
            </div>
            <button
              onClick={handleEndSession}
              className="w-full mt-2 px-3 py-1.5 bg-red-500 hover:bg-red-600 text-white text-sm rounded"
            >
              End Session
            </button>
          </div>
        ) : (
          <div className="text-sm text-gray-500">
            <div className="flex items-center gap-2">
              <Circle className="w-3 h-3 text-gray-500" />
              <span>Idle</span>
            </div>
            <p className="text-xs mt-1">Press a button to start</p>
          </div>
        )}
      </div>

      <div className="p-4 border-t border-gray-700">
        <Link
          to="/settings"
          className="flex items-center gap-3 px-3 py-2 text-gray-400 hover:text-white hover:bg-gray-800 rounded"
        >
          <Settings className="w-5 h-5" />
          Settings
        </Link>
      </div>
    </aside>
  );
}