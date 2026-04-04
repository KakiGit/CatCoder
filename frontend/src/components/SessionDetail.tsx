import { useParams, useNavigate } from 'react-router-dom';
import { useSessions } from '../hooks/useSessions';
import { RemotionPlayer } from './RemotionPlayer';
import { fetchOpencodeLog, fetchWebpageTimeline, getVideoUrl, getWebpageFrameUrl } from '../api/client';
import { useEffect, useState } from 'react';
import type { OpencodeInteraction, WebpageTimeline } from '../types/session';
import { ArrowLeft, Clock, MousePointer, Video, Code } from 'lucide-react';
import { formatDistanceToNow, format } from 'date-fns';

export function SessionDetail() {
  const { id } = useParams<{ id: string }>();
  const navigate = useNavigate();
  const { getSession, loading } = useSessions();
  const session = getSession(id!);

  const [opencode, setOpencode] = useState<OpencodeInteraction[]>([]);
  const [timeline, setTimeline] = useState<WebpageTimeline | null>(null);
  const [activeTab, setActiveTab] = useState<'video' | 'frames'>('video');

  useEffect(() => {
    if (id) {
      fetchOpencodeLog(id)
        .then(setOpencode)
        .catch(() => setOpencode([]));
      fetchWebpageTimeline(id)
        .then(setTimeline)
        .catch(() => setTimeline(null));
    }
  }, [id]);

  if (loading) {
    return (
      <div className="flex items-center justify-center h-64 text-gray-400">
        Loading...
      </div>
    );
  }

  if (!session) {
    return (
      <div className="text-center py-12">
        <div className="text-red-400 mb-4">Session not found</div>
        <button
          onClick={() => navigate('/')}
          className="text-blue-400 hover:text-blue-300"
        >
          Return to dashboard
        </button>
      </div>
    );
  }

  const startTime = new Date(session.start_time);
  const endTime = session.end_time ? new Date(session.end_time) : null;

  return (
    <div className="space-y-6">
      <div className="flex items-center gap-4">
        <button
          onClick={() => navigate('/')}
          className="p-2 hover:bg-gray-700 rounded text-gray-400 hover:text-white"
        >
          <ArrowLeft className="w-5 h-5" />
        </button>
        <div>
          <h1 className="text-2xl font-bold text-white">{session.id}</h1>
          <div className="text-sm text-gray-400">
            {format(startTime, 'PPpp')}
            {endTime && ` - ${format(endTime, 'PPpp')}`}
          </div>
        </div>
      </div>

      <div className="flex gap-4 text-sm">
        <div className="flex items-center gap-2 text-gray-400">
          <Clock className="w-4 h-4" />
          <span>{Math.floor(session.duration)} seconds</span>
        </div>
        <div className="flex items-center gap-2 text-gray-400">
          <MousePointer className="w-4 h-4" />
          <span>{session.button_events.length} actions</span>
        </div>
      </div>

      <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
        <div>
          <div className="flex gap-2 mb-4">
            <button
              onClick={() => setActiveTab('video')}
              className={`px-4 py-2 rounded text-sm ${
                activeTab === 'video'
                  ? 'bg-blue-500 text-white'
                  : 'bg-gray-700 text-gray-300 hover:bg-gray-600'
              }`}
            >
              <Video className="w-4 h-4 inline mr-2" />
              Video
            </button>
            <button
              onClick={() => setActiveTab('frames')}
              className={`px-4 py-2 rounded text-sm ${
                activeTab === 'frames'
                  ? 'bg-blue-500 text-white'
                  : 'bg-gray-700 text-gray-300 hover:bg-gray-600'
              }`}
            >
              Frames
            </button>
          </div>

          {activeTab === 'video' ? (
            session.video_path ? (
              <video
                src={getVideoUrl(session.id)}
                controls
                className="w-full rounded-lg bg-black"
              />
            ) : (
              <RemotionPlayer sessionId={session.id} />
            )
          ) : (
            <div className="grid grid-cols-3 gap-2 max-h-96 overflow-auto">
              {timeline?.frames.map((frame) => (
                <div key={frame.frame_number} className="relative">
                  <img
                    src={getWebpageFrameUrl(session.id, frame.frame_number)}
                    alt={`Frame ${frame.frame_number}`}
                    className="w-full rounded border border-gray-700"
                  />
                  <div className="absolute bottom-0 left-0 right-0 bg-black/70 text-xs text-white p-1">
                    #{frame.frame_number}
                  </div>
                </div>
              ))}
              {!timeline && (
                <div className="col-span-3 text-center text-gray-500 py-8">
                  No frames available
                </div>
              )}
            </div>
          )}
        </div>

        <div className="space-y-4">
          <div>
            <h2 className="text-lg font-semibold mb-2 text-white flex items-center gap-2">
              <MousePointer className="w-4 h-4" />
              Button Events
            </h2>
            <div className="bg-gray-800 rounded-lg p-3 max-h-48 overflow-auto">
              {session.button_events.length === 0 ? (
                <div className="text-gray-500 text-sm">No button events</div>
              ) : (
                <div className="space-y-2">
                  {session.button_events.map((event, i) => (
                    <div
                      key={i}
                      className="flex justify-between items-center text-sm border-b border-gray-700 pb-2 last:border-0"
                    >
                      <span className="text-blue-400">{event.button_id}</span>
                      <span className="text-gray-400">{event.action}</span>
                      <span className="text-gray-500 text-xs">
                        {format(new Date(event.timestamp), 'HH:mm:ss')}
                      </span>
                    </div>
                  ))}
                </div>
              )}
            </div>
          </div>

          <div>
            <h2 className="text-lg font-semibold mb-2 text-white flex items-center gap-2">
              <Code className="w-4 h-4" />
              Opencode Interactions
            </h2>
            <div className="bg-gray-800 rounded-lg p-3 max-h-64 overflow-auto">
              {opencode.length === 0 ? (
                <div className="text-gray-500 text-sm">No opencode interactions</div>
              ) : (
                <div className="space-y-4">
                  {opencode.map((interaction, i) => (
                    <div key={i} className="border-b border-gray-700 pb-3 last:border-0">
                      <div className="text-sm font-medium text-blue-400">Prompt:</div>
                      <div className="text-sm text-gray-300 mt-1">
                        {interaction.request.prompt}
                      </div>
                      {interaction.response.content && (
                        <>
                          <div className="text-sm font-medium text-green-400 mt-2">
                            Response:
                          </div>
                          <div className="text-sm text-gray-300 mt-1 whitespace-pre-wrap">
                            {interaction.response.content.slice(0, 500)}
                            {interaction.response.content.length > 500 && '...'}
                          </div>
                        </>
                      )}
                    </div>
                  ))}
                </div>
              )}
            </div>
          </div>
        </div>
      </div>
    </div>
  );
}