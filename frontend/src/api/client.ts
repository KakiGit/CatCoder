import type { Session, OpencodeInteraction, WebpageTimeline, Config } from '../types/session';

const API_BASE = '/api';

export async function fetchSessions(): Promise<Session[]> {
  const res = await fetch(`${API_BASE}/sessions`);
  if (!res.ok) throw new Error('Failed to fetch sessions');
  const data = await res.json();
  return data.sessions.map((id: string) => ({ id })) as Session[];
}

export async function fetchSession(id: string): Promise<Session> {
  const res = await fetch(`${API_BASE}/sessions/${id}`);
  if (!res.ok) throw new Error('Failed to fetch session');
  return res.json();
}

export async function fetchOpencodeLog(id: string): Promise<OpencodeInteraction[]> {
  const res = await fetch(`${API_BASE}/sessions/${id}/opencode`);
  if (!res.ok) throw new Error('Failed to fetch opencode log');
  return res.json();
}

export async function fetchWebpageTimeline(id: string): Promise<WebpageTimeline> {
  const res = await fetch(`${API_BASE}/sessions/${id}/webpage/timeline`);
  if (!res.ok) throw new Error('Failed to fetch timeline');
  return res.json();
}

export function getVideoUrl(id: string): string {
  return `${API_BASE}/sessions/${id}/video`;
}

export function getWebpageFrameUrl(id: string, frameNum: number): string {
  return `${API_BASE}/sessions/${id}/webpage/frame/${frameNum}`;
}

export async function fetchCurrentSession(): Promise<Session | null> {
  const res = await fetch(`${API_BASE}/sessions/current`);
  if (!res.ok) return null;
  return res.json();
}

export async function fetchConfig(): Promise<Config> {
  const res = await fetch(`${API_BASE}/config`);
  if (!res.ok) throw new Error('Failed to fetch config');
  return res.json();
}

export function getStreamUrl(): string {
  return `${API_BASE}/stream`;
}

export async function endCurrentSession(): Promise<void> {
  const res = await fetch(`${API_BASE}/sessions/current/end`, { method: 'POST' });
  if (!res.ok) throw new Error('Failed to end session');
}