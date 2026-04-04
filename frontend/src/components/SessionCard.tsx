import type { Session } from '../types/session';
import { formatDistanceToNow } from 'date-fns';
import { Play, Clock, MousePointer } from 'lucide-react';
import { getVideoUrl, getWebpageFrameUrl } from '../api/client';

interface Props {
  session: Session;
  onClick: () => void;
}

export function SessionCard({ session, onClick }: Props) {
  const startTime = new Date(session.start_time);
  const thumbnailUrl = session.video_path
    ? getVideoUrl(session.id)
    : getWebpageFrameUrl(session.id, 0);

  return (
    <div
      onClick={onClick}
      className="bg-gray-800 rounded-lg shadow hover:shadow-lg hover:bg-gray-750 transition-all cursor-pointer border border-gray-700"
    >
      <div className="aspect-video relative bg-gray-900 rounded-t-lg overflow-hidden">
        {session.video_path ? (
          <video
            src={thumbnailUrl}
            className="w-full h-full object-cover"
            muted
            preload="metadata"
          />
        ) : (
          <img
            src={thumbnailUrl}
            alt="Session preview"
            className="w-full h-full object-cover"
            onError={(e) => {
              (e.target as HTMLImageElement).style.display = 'none';
            }}
          />
        )}

        <div className="absolute inset-0 flex items-center justify-center opacity-0 hover:opacity-100 transition-opacity bg-black/30">
          <div className="bg-white/90 rounded-full p-3">
            <Play className="w-6 h-6 text-gray-900" />
          </div>
        </div>

        <div className="absolute bottom-2 right-2 bg-black/70 px-2 py-1 rounded text-xs text-white">
          {Math.floor(session.duration)}s
        </div>
      </div>

      <div className="p-4">
        <div className="font-medium text-white truncate">{session.id}</div>
        <div className="text-sm text-gray-400 mt-1">
          {formatDistanceToNow(startTime, { addSuffix: true })}
        </div>
        <div className="flex items-center gap-4 mt-2 text-xs text-gray-500">
          <span className="flex items-center gap-1">
            <Clock className="w-3 h-3" />
            {Math.floor(session.duration)}s
          </span>
          <span className="flex items-center gap-1">
            <MousePointer className="w-3 h-3" />
            {session.button_events.length} actions
          </span>
        </div>
      </div>
    </div>
  );
}