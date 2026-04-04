import { useLiveStream } from '../hooks/useLiveStream';

export function LiveStream() {
  const { streamUrl, isLive, error, reconnect } = useLiveStream();

  return (
    <div className="relative rounded-lg overflow-hidden bg-gray-900 aspect-video">
      {isLive ? (
        <img
          src={streamUrl}
          alt="ESP32-CAM Live Stream"
          className="w-full h-full object-cover"
          onError={() => reconnect()}
        />
      ) : (
        <div className="flex flex-col items-center justify-center h-full text-gray-400 gap-3">
          <div className="text-lg">Stream unavailable</div>
          {error && <div className="text-sm text-red-400">{error}</div>}
        </div>
      )}

      <div className="absolute top-3 left-3 flex items-center gap-2 bg-black/50 px-2 py-1 rounded">
        <div
          className={`w-2 h-2 rounded-full ${
            isLive ? 'bg-red-500 animate-pulse' : 'bg-gray-500'
          }`}
        />
        <span className="text-white text-sm font-medium">LIVE</span>
      </div>

      {!isLive && (
        <button
          onClick={reconnect}
          className="absolute bottom-3 right-3 px-3 py-1.5 bg-blue-500 hover:bg-blue-600 text-white text-sm rounded transition-colors"
        >
          Reconnect
        </button>
      )}
    </div>
  );
}