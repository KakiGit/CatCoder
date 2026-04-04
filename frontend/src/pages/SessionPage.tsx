import { SessionList } from '../components/SessionList';
import { Sidebar } from '../components/Sidebar';

export function SessionsPage() {
  return (
    <div className="flex h-screen bg-gray-900">
      <Sidebar />

      <main className="flex-1 p-6 overflow-auto">
        <div className="max-w-6xl mx-auto">
          <SessionList />
        </div>
      </main>
    </div>
  );
}