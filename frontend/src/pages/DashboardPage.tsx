import { LiveStream } from '../components/LiveStream';
import { SessionList } from '../components/SessionList';
import { Sidebar } from '../components/Sidebar';

export function DashboardPage() {
  return (
    <div className="flex h-screen bg-gray-900">
      <Sidebar />

      <main className="flex-1 p-6 overflow-auto">
        <div className="max-w-6xl mx-auto space-y-6">
          <section>
            <h2 className="text-lg font-semibold mb-3 text-white">Live Stream</h2>
            <LiveStream />
          </section>

          <section>
            <SessionList />
          </section>
        </div>
      </main>
    </div>
  );
}