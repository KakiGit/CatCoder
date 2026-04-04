# Session Logs

## Overview

Each session now creates a dedicated log file (`session.log`) in the session folder for debugging and monitoring purposes.

## Log File Location

Logs are stored in the session folder:
```
workspace/<session_id>/session.log
```

Example: `workspace/20260405174518/session.log`

## What Gets Logged

### Session Lifecycle
- Session start/end timestamps
- Session duration
- Total button events

### Button Events
- Button ID
- Action (press/release)
- Timestamp

### Video Recording
- Recording start/stop
- Pre-buffer duration
- Resolution
- Frame count
- Transcoding events
- Errors (stream disconnection, writer failures)

### Webpage Recording  
- Recording start/stop
- Frame capture events
- Frame filenames
- Blank placeholder creation (when page unavailable)
- Errors (connection refused, screenshot failures)

### Opencode Interactions
- Prompt queued
- Prompt processing started
- Prompt completed
- Token usage
- Tool calls
- History sync
- Errors and warnings

## Log Format

```
2026-04-05 18:05:49 - INFO - Session started - ID: 20260405174518, Start time: 2026-04-05T18:05:49
2026-04-05 18:05:49 - INFO - Button event - Button: button_1, Action: press, Timestamp: 2026-04-05T18:05:49
2026-04-05 18:05:50 - INFO - Video recorder - Recording started: Path: workspace/20260405174518/video.mp4, Pre-buffer: 10.5s
2026-04-05 18:05:51 - INFO - Webpage recorder - Frame captured: Frame #0, File: frame_00000.png
2026-04-05 18:06:00 - WARNING - Webpage recorder - Failed to capture frame #5, used blank placeholder: Connection refused
2026-04-05 18:06:30 - INFO - Session ended - ID: 20260405174518, Duration: 41.23s
```

## Log Levels

- **INFO**: Normal events (start/stop, button presses, frame captures)
- **WARNING**: Recoverable issues (blank placeholder, missing hash)
- **ERROR**: Serious problems (stream disconnected, writer failed, opencode error)
- **DEBUG**: Detailed information (frame numbers, timestamps)

## Benefits

1. **Debugging**: Easily identify what happened during a session
2. **Troubleshooting**: See errors and warnings with timestamps
3. **Monitoring**: Track video/webpage recording health
4. **Audit**: Full history of all events in chronological order
5. **Performance**: Measure timing between events

## Example Usage

To check logs for a specific session:
```bash
cat workspace/20260405174518/session.log
```

To find errors:
```bash
grep ERROR workspace/20260405174518/session.log
```

To see webpage recording issues:
```bash
grep "Webpage recorder" workspace/20260405174518/session.log
```

## Implementation

The `SessionLogger` class (`src/session_logger.py`) manages per-session logging:
- Creates a dedicated logger for each session
- Writes to `session.log` in the session folder
- Automatically removes logger when session ends
- Integrated with video recorder, webpage recorder, and prompt queue