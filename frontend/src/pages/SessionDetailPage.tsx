import { SessionDetail } from '../components/SessionDetail';
import { Sidebar } from '../components/Sidebar';

export function SessionDetailPage() {
  return (
    <div className="flex h-screen bg-gray-900">
      <Sidebar />

      <main className="flex-1 p-6 overflow-auto">
        <div className="max-w-6xl mx-auto">
          <SessionDetail />
        </div>
      </main>
    </div>
  );
}