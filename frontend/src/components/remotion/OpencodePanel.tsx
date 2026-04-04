import React, { useRef, useLayoutEffect } from 'react';
import { OpencodeInteraction } from './types';

interface Props {
  interactions: OpencodeInteraction[];
  currentSeconds: number;
  scale: number;
  sessionStartTime: string;
}

const TOOL_ICONS: Record<string, string> = {
  bash: '⌘',
  read: '📄',
  write: '✏️',
  edit: '📝',
  glob: '🔍',
  grep: '🔎',
  fetch: '🌐',
  webfetch: '🌐',
};

const STATUS_COLORS: Record<string, string> = {
  completed: '#4ade80',
  error: '#f87171',
  running: '#60a5fa',
  pending: '#a0a0a0',
};

const ESP_START_OFFSET = 10;

export const OpencodePanel: React.FC<Props> = ({ interactions, currentSeconds, scale, sessionStartTime }) => {
  const scrollContainerRef = useRef<HTMLDivElement>(null);
  
  const sessionStart = new Date(sessionStartTime).getTime();
  const adjustedSeconds = currentSeconds - ESP_START_OFFSET;
  
  const currentInteraction = interactions
    .map((interaction, index) => {
      const userTime = new Date(interaction.timestamp).getTime();
      const assistantTime = interaction.assistant_timestamp 
        ? new Date(interaction.assistant_timestamp).getTime()
        : userTime + 30000;
      
      const reasoningStart = userTime + 500;
      const reasoningEnd = userTime + Math.min(assistantTime - userTime, 15000);
      const responseStart = reasoningEnd;
      
      return {
        interaction,
        index,
        userRelativeTime: Math.max(0, (userTime - sessionStart) / 1000),
        assistantRelativeTime: Math.max(0, (assistantTime - sessionStart) / 1000),
        reasoningStartTime: Math.max(0, (reasoningStart - sessionStart) / 1000),
        reasoningEndTime: Math.max(0, (reasoningEnd - sessionStart) / 1000),
        responseStartTime: Math.max(0, (responseStart - sessionStart) / 1000),
      };
    })
    .filter(item => item.userRelativeTime <= adjustedSeconds && adjustedSeconds >= 0)
    .sort((a, b) => b.userRelativeTime - a.userRelativeTime)[0];

  const interactionIndex = currentInteraction?.index ?? -1;
  const interactionCount = interactions.length;

  const textOpacity = currentInteraction ? 1 : 0;
  const slideX = currentInteraction ? 0 : 50 * scale;

  const interaction = currentInteraction?.interaction;
  const userRelativeTime = currentInteraction?.userRelativeTime ?? 0;
  const assistantRelativeTime = currentInteraction?.assistantRelativeTime ?? 0;
  const reasoningStartTime = currentInteraction?.reasoningStartTime ?? 0;
  const reasoningEndTime = currentInteraction?.reasoningEndTime ?? 0;
  const responseStartTime = currentInteraction?.responseStartTime ?? 0;
  
  const showPrompt = adjustedSeconds >= userRelativeTime;
  const showReasoning = adjustedSeconds >= reasoningStartTime;
  const reasoningProgress = showReasoning && (reasoningEndTime - reasoningStartTime) > 0
    ? Math.min((adjustedSeconds - reasoningStartTime) / (reasoningEndTime - reasoningStartTime), 1)
    : 0;
  const showTools = reasoningProgress > 0.3;
  const showResponse = adjustedSeconds >= responseStartTime;
  const responseProgress = showResponse && (assistantRelativeTime - responseStartTime) > 0
    ? Math.min((adjustedSeconds - responseStartTime) / (assistantRelativeTime - responseStartTime), 1)
    : 0;

  const isActive = adjustedSeconds >= userRelativeTime && adjustedSeconds <= assistantRelativeTime;
  const totalProgress = isActive && (assistantRelativeTime - userRelativeTime) > 0
    ? Math.min((adjustedSeconds - userRelativeTime) / (assistantRelativeTime - userRelativeTime), 1)
    : 1;

  const promptText = interaction?.request.prompt?.slice(0, 300) || '';
  const responseText = interaction?.response.content?.slice(0, 500) || '';
  const reasoning = interaction?.response.reasoning;
  const reasoningText = reasoning?.slice(0, Math.floor(reasoningProgress * (reasoning?.length || 200))) || '';
  const toolCalls = interaction?.response.tool_calls || [];
  const tokens = interaction?.response.tokens;

  useLayoutEffect(() => {
    const container = scrollContainerRef.current;
    if (!container) return;
    
    const isNearBottom = container.scrollHeight - container.scrollTop - container.clientHeight < 100 * scale;
    
    if (isNearBottom || reasoningProgress > 0 || responseProgress > 0) {
      container.scrollTo({
        top: container.scrollHeight,
        behavior: 'smooth'
      });
    }
  }, [reasoningText, showTools, showResponse, responseProgress, scale]);

  const width = 800 * scale;
  const height = 600 * scale;
  const contentHeight = height - 60 * scale;

  return (
    <div
      style={{
        position: 'absolute',
        right: 20 * scale,
        bottom: 20 * scale,
        width,
        height,
        backgroundColor: 'rgba(30, 30, 30, 0.95)',
        borderRadius: 8 * scale,
        boxShadow: `0 ${4 * scale}px ${20 * scale}px rgba(0, 0, 0, 0.4)`,
        fontFamily: 'monospace',
        fontSize: 24 * scale,
        color: 'white',
        padding: 12 * scale,
        overflow: 'hidden',
        border: `${1 * scale}px solid rgba(255,255,255,0.1)`,
        zIndex: 5,
      }}
    >
      <div
        style={{
          borderBottom: `${1 * scale}px solid rgba(255,255,255,0.1)`,
          paddingBottom: 8 * scale,
          marginBottom: 8 * scale,
          fontSize: 28 * scale,
          fontWeight: 'bold',
          color: '#4ade80',
          display: 'flex',
          alignItems: 'center',
          justifyContent: 'space-between',
        }}
      >
        <div style={{ display: 'flex', alignItems: 'center', gap: 6 * scale }}>
          <div
            style={{
              width: 8 * scale,
              height: 8 * scale,
              borderRadius: 4 * scale,
              backgroundColor: isActive ? '#60a5fa' : '#4ade80',
            }}
          />
          Opencode
        </div>
        {isActive && (
          <span style={{ fontSize: 20 * scale, color: '#60a5fa' }}>
            {Math.round(totalProgress * 100)}%
          </span>
        )}
      </div>

      {currentInteraction ? (
        <div
          ref={scrollContainerRef}
          style={{
            position: 'relative',
            height: contentHeight,
            overflowY: 'auto',
            overflowX: 'hidden',
            opacity: textOpacity,
            transform: `translateX(${slideX}px)`,
          }}
        >
          {showPrompt && (
            <div style={{ marginBottom: 10 * scale }}>
              <span style={{ color: '#60a5fa', fontWeight: 'bold', fontSize: 20 * scale }}>Prompt:</span>
              <div
                style={{
                  fontSize: 18 * scale,
                  color: '#a0a0a0',
                  marginTop: 4 * scale,
                  lineHeight: 1.4,
                  whiteSpace: 'pre-wrap',
                  wordBreak: 'break-word',
                }}
              >
                {promptText}
                {interaction?.request.prompt?.length > 300 && '...'}
              </div>
            </div>
          )}

          {reasoning && showReasoning && reasoningProgress > 0 && (
            <div
              style={{
                marginBottom: 8 * scale,
                padding: `${6 * scale}px ${8 * scale}px`,
                backgroundColor: 'rgba(139, 92, 246, 0.15)',
                borderRadius: 4 * scale,
                borderLeft: `${3 * scale}px solid #8b5cf6`,
              }}
            >
              <div style={{ display: 'flex', alignItems: 'center', gap: 4 * scale, marginBottom: 4 * scale }}>
                <span style={{ color: '#8b5cf6', fontSize: 18 * scale, fontWeight: 'bold' }}>Thinking</span>
                {reasoningProgress < 1 && (
                  <span style={{ color: '#c4b5fd', fontSize: 14 * scale }}>
                    {Math.round(reasoningProgress * 100)}%
                  </span>
                )}
              </div>
              <div
                style={{
                  fontSize: 16 * scale,
                  color: '#c4b5fd',
                  lineHeight: 1.4,
                  whiteSpace: 'pre-wrap',
                  wordBreak: 'break-word',
                }}
              >
                {reasoningText}
                {reasoningProgress < 1 && reasoning?.length > reasoningText.length && '...'}
              </div>
            </div>
          )}

          {toolCalls.length > 0 && showTools && (
            <div style={{ marginBottom: 8 * scale }}>
              <div style={{ display: 'flex', alignItems: 'center', gap: 4 * scale, marginBottom: 4 * scale }}>
                <span style={{ color: '#fbbf24', fontSize: 18 * scale, fontWeight: 'bold' }}>Tools ({toolCalls.length})</span>
              </div>
              <div style={{ display: 'flex', gap: 4 * scale, flexWrap: 'wrap' }}>
                {toolCalls.slice(0, 6).map((tool, i) => {
                  const icon = TOOL_ICONS[tool.name] || 'o';
                  const color = STATUS_COLORS[tool.status] || '#a0a0a0';
                  return (
                    <div
                      key={i}
                      style={{
                        padding: `${3 * scale}px ${6 * scale}px`,
                        backgroundColor: 'rgba(96, 165, 250, 0.2)',
                        borderRadius: 3 * scale,
                        fontSize: 16 * scale,
                        display: 'flex',
                        alignItems: 'center',
                        gap: 3 * scale,
                      }}
                    >
                      <span>{icon}</span>
                      <span style={{ color }}>{tool.name}</span>
                    </div>
                  );
                })}
              </div>
            </div>
          )}

          {interaction.response.content && showResponse && responseProgress > 0 && (
            <div style={{ marginBottom: 10 * scale }}>
              <span style={{ color: '#f472b6', fontWeight: 'bold', fontSize: 20 * scale }}>Response:</span>
              <div
                style={{
                  fontSize: 18 * scale,
                  color: '#a0a0a0',
                  marginTop: 4 * scale,
                  lineHeight: 1.4,
                  whiteSpace: 'pre-wrap',
                  wordBreak: 'break-word',
                }}
              >
                {responseText}
                {interaction.response.content.length > 500 && '...'}
              </div>
            </div>
          )}

          {interaction.response.code_changes && totalProgress > 0.9 && (
            <div
              style={{
                marginTop: 6 * scale,
                padding: `${3 * scale}px ${6 * scale}px`,
                backgroundColor: 'rgba(74, 222, 128, 0.1)',
                borderRadius: 4 * scale,
                borderLeft: `${3 * scale}px solid #4ade80`,
                fontSize: 18 * scale,
              }}
            >
              <span style={{ color: '#4ade80' }}>Code changes</span>
            </div>
          )}
        </div>
      ) : (
        <div
          style={{
            color: '#666',
            display: 'flex',
            alignItems: 'center',
            justifyContent: 'center',
            height: '80%',
          }}
        >
          No interactions recorded
        </div>
      )}

      <div
        style={{
          position: 'absolute',
          bottom: 8 * scale,
          right: 8 * scale,
          fontSize: 18 * scale,
          color: 'rgba(255,255,255,0.3)',
          display: 'flex',
          alignItems: 'center',
          gap: 8 * scale,
        }}
      >
        {tokens && totalProgress > 0.5 && (
          <span style={{ color: '#60a5fa' }}>
            {tokens.input + tokens.output + tokens.reasoning} tokens
          </span>
        )}
        {interactionIndex >= 0 ? `${interactionIndex + 1}/${interactionCount}` : ''}
      </div>

      <div
        style={{
          position: 'absolute',
          bottom: 8 * scale,
          left: 12 * scale,
          fontSize: 18 * scale,
          color: 'rgba(255,255,255,0.3)',
        }}
      >
        {interaction?.timestamp ? new Date(interaction.timestamp).toLocaleTimeString() : ''}
      </div>
    </div>
  );
};