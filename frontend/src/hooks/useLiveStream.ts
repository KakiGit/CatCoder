import { useState, useEffect, useCallback } from 'react';
import { getStreamUrl } from '../api/client';

export function useLiveStream() {
  const [streamUrl, setStreamUrl] = useState(getStreamUrl());
  const [isLive, setIsLive] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const checkStream = useCallback(async () => {
    try {
      const controller = new AbortController();
      const timeoutId = setTimeout(() => controller.abort(), 3000);
      
      const res = await fetch(streamUrl, {
        method: 'HEAD',
        signal: controller.signal,
      });
      
      clearTimeout(timeoutId);
      setIsLive(res.ok);
      setError(null);
    } catch {
      setIsLive(false);
      setError('Stream unavailable');
    }
  }, [streamUrl]);

  useEffect(() => {
    checkStream();
    const interval = setInterval(checkStream, 10000);
    return () => clearInterval(interval);
  }, [checkStream]);

  const reconnect = useCallback(() => {
    const timestamp = Date.now();
    setStreamUrl(`${getStreamUrl()}?t=${timestamp}`);
    setIsLive(false);
    setTimeout(() => {
      setIsLive(true);
    }, 500);
  }, []);

  return { streamUrl, isLive, error, reconnect };
}