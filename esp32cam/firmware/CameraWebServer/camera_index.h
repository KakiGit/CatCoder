#ifndef CAMERA_INDEX_H
#define CAMERA_INDEX_H

static const char index_html[] PROGMEM = R"rawliteral(
<!DOCTYPE html>
<html>
<head>
    <meta charset="utf-8">
    <meta name="viewport" content="width=device-width,initial-scale=1">
    <title>ESP32-CAM Stream</title>
    <style>
        body { font-family: Arial, sans-serif; margin: 20px; background: #1a1a2e; color: #eee; }
        .container { max-width: 800px; margin: 0 auto; }
        h1 { color: #4ecca3; }
        .stream-container { position: relative; background: #16213e; border-radius: 8px; overflow: hidden; }
        #stream { width: 100%; display: block; }
        .controls { margin-top: 20px; display: flex; gap: 10px; flex-wrap: wrap; }
        button { padding: 10px 20px; border: none; border-radius: 4px; cursor: pointer; font-size: 14px; }
        .btn-primary { background: #4ecca3; color: #1a1a2e; }
        .btn-secondary { background: #0f3460; color: #eee; }
        .status { margin-top: 10px; padding: 10px; background: #16213e; border-radius: 4px; }
        .url-info { font-family: monospace; color: #4ecca3; }
    </style>
</head>
<body>
    <div class="container">
        <h1>ESP32-CAM Stream</h1>
        <div class="stream-container">
            <img id="stream" src="/stream" alt="Camera Stream">
        </div>
        <div class="controls">
            <button class="btn-primary" onclick="location.href='/stream'">Open Stream</button>
            <button class="btn-secondary" onclick="captureSnapshot()">Capture Snapshot</button>
            <button class="btn-secondary" onclick="refreshStatus()">Refresh Status</button>
        </div>
        <div id="status" class="status">Loading...</div>
        <div class="status">
            <strong>Stream URL:</strong> <span class="url-info" id="streamUrl"></span><br>
            <strong>Snapshot URL:</strong> <span class="url-info" id="snapshotUrl"></span>
        </div>
    </div>
    <script>
        function updateUrls() {
            const host = window.location.hostname;
            const port = window.location.port || '81';
            document.getElementById('streamUrl').textContent = 'http://' + host + ':' + port + '/stream';
            document.getElementById('snapshotUrl').textContent = 'http://' + host + ':' + port + '/capture';
        }
        
        function refreshStatus() {
            fetch('/status')
                .then(r => r.json())
                .then(data => {
                    document.getElementById('status').innerHTML = 
                        'WiFi: ' + data.wifi_ssid + ' | RSSI: ' + data.wifi_rssi + ' dBm | ' +
                        'IP: ' + data.ip + ' | Quality: ' + data.quality;
                })
                .catch(e => document.getElementById('status').textContent = 'Error: ' + e);
        }
        
        function captureSnapshot() {
            window.open('/capture', '_blank');
        }
        
        updateUrls();
        refreshStatus();
        setInterval(refreshStatus, 5000);
    </script>
</body>
</html>
)rawliteral";

static const size_t index_html_len = sizeof(index_html);

#endif