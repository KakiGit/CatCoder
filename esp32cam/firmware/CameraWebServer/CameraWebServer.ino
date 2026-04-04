#include "esp_camera.h"
#include "camera_pins.h"
#include <WiFi.h>
#include <WiFiClient.h>
#include <WebServer.h>
#include <HTTPClient.h>
#include <esp_http_server.h>
#include <Preferences.h>

static const char* TAG = "CameraWebServer";
static Preferences preferences;

static bool camera_initialized = false;
static bool led_state = false;

typedef struct {
        httpd_req_t *req;
        size_t len;
} jpg_chunking_t;

static size_t jpg_encode_stream(void * arg, size_t index, const void* data, size_t len){
    jpg_chunking_t *j = (jpg_chunking_t *)arg;
    if(!index){
        j->len = 0;
    }
    if(httpd_resp_send_chunk(j->req, (const char *)data, len) != ESP_OK){
        return 0;
    }
    j->len += len;
    return len;
}

static esp_err_t capture_handler(httpd_req_t *req){
    camera_fb_t * fb = esp_camera_fb_get();
    if (!fb) {
        ESP_LOGE(TAG, "Camera capture failed");
        httpd_resp_send_500(req);
        return ESP_FAIL;
    }

    httpd_resp_set_type(req, "image/jpeg");
    httpd_resp_set_hdr(req, "Content-Disposition", "inline; filename=capture.jpg");
    httpd_resp_set_hdr(req, "Access-Control-Allow-Origin", "*");

    esp_err_t res = httpd_resp_send(req, (const char *)fb->buf, fb->len);
    esp_camera_fb_return(fb);
    return res;
}

static esp_err_t stream_handler(httpd_req_t *req){
    camera_fb_t * fb = NULL;
    esp_err_t res = ESP_OK;
    size_t _jpg_buf_len = 0;
    uint8_t * _jpg_buf = NULL;
    char * part_buf[128];

    res = httpd_resp_set_type(req, STREAM_CONTENT_TYPE);
    if(res != ESP_OK){
        return res;
    }

    httpd_resp_set_hdr(req, "Access-Control-Allow-Origin", "*");
    httpd_resp_set_hdr(req, "Cache-Control", "no-cache");
    httpd_resp_set_hdr(req, "Pragma", "no-cache");

    while(true){
        fb = esp_camera_fb_get();
        if (!fb) {
            ESP_LOGE(TAG, "Camera capture failed");
            res = ESP_FAIL;
            break;
        }
        if(fb->format != PIXFORMAT_JPEG){
            bool jpeg_converted = frame2jpg(fb, 80, &_jpg_buf, &_jpg_buf_len);
            if(!jpeg_converted){
                ESP_LOGE(TAG, "JPEG compression failed");
                esp_camera_fb_return(fb);
                res = ESP_FAIL;
            }
        } else {
            _jpg_buf_len = fb->len;
            _jpg_buf = fb->buf;
        }

        if(res == ESP_OK){
            size_t hlen = snprintf((char *)part_buf, 128, STREAM_PART, _jpg_buf_len);
            res = httpd_resp_send_chunk(req, (const char *)part_buf, hlen);
        }
        if(res == ESP_OK){
            res = httpd_resp_send_chunk(req, (const char *)_jpg_buf, _jpg_buf_len);
        }
        if(res == ESP_OK){
            res = httpd_resp_send_chunk(req, STREAM_BOUNDARY, strlen(STREAM_BOUNDARY));
        }
        if(fb->format != PIXFORMAT_JPEG){
            free(_jpg_buf);
        }
        esp_camera_fb_return(fb);
        if(res != ESP_OK){
            break;
        }
    }
    return res;
}

static esp_err_t status_handler(httpd_req_t *req){
    static char json_response[256];

    sensor_t * s = esp_camera_sensor_get();
    if (s == NULL) {
        httpd_resp_send_500(req);
        return ESP_FAIL;
    }

    char * p = json_response;
    *p++ = '{';
    p+=sprintf(p, "\"wifi_ssid\":\"%s\",", WiFi.SSID().c_str());
    p+=sprintf(p, "\"wifi_rssi\":%d,", WiFi.RSSI());
    p+=sprintf(p, "\"ip\":\"%s\",", WiFi.localIP().toString().c_str());
    p+=sprintf(p, "\"framesize\":%d,", s->status.framesize);
    p+=sprintf(p, "\"quality\":%d", s->status.quality);
    *p++ = '}';
    *p++ = 0;

    httpd_resp_set_type(req, "application/json");
    httpd_resp_set_hdr(req, "Access-Control-Allow-Origin", "*");
    httpd_resp_set_hdr(req, "Cache-Control", "no-store");
    return httpd_resp_send(req, json_response, strlen(json_response));
}

static esp_err_t led_handler(httpd_req_t *req){
    led_state = !led_state;
    digitalWrite(LED_GPIO_NUM, led_state ? HIGH : LOW);

    static char json_response[32];
    snprintf(json_response, sizeof(json_response), "{\"led\":%s}", led_state ? "true" : "false");

    httpd_resp_set_type(req, "application/json");
    httpd_resp_set_hdr(req, "Access-Control-Allow-Origin", "*");
    return httpd_resp_send(req, json_response, strlen(json_response));
}

static const uint8_t index_html[] = R"rawliteral(
<!DOCTYPE html>
<html>
<head>
    <title>ESP32-CAM</title>
    <style>
        body { font-family: Arial; text-align: center; margin: 20px; }
        img { max-width: 100%; height: auto; }
        a { display: inline-block; margin: 10px; padding: 10px 20px; background: #007bff; color: white; text-decoration: none; border-radius: 5px; }
    </style>
</head>
<body>
    <h1>ESP32-CAM</h1>
    <img src="/stream" alt="Camera Stream">
    <p><a href="/capture">Capture Snapshot</a></p>
    <p><a href="/status">Status</a></p>
</body>
</html>
)rawliteral";

static const size_t index_html_len = sizeof(index_html) - 1;

static esp_err_t index_handler(httpd_req_t *req){
    httpd_resp_set_type(req, "text/html");
    httpd_resp_set_hdr(req, "Access-Control-Allow-Origin", "*");
    return httpd_resp_send(req, (const char *)index_html, index_html_len);
}

void startCameraServer(){
    httpd_config_t config = HTTPD_DEFAULT_CONFIG();
    config.server_port = 81;
    config.ctrl_port = 81;

    httpd_handle_t stream_httpd = NULL;
    httpd_handle_t camera_httpd = NULL;

    httpd_uri_t index_uri = {
        .uri       = "/",
        .method    = HTTP_GET,
        .handler   = index_handler,
        .user_ctx  = NULL
    };

    httpd_uri_t status_uri = {
        .uri       = "/status",
        .method    = HTTP_GET,
        .handler   = status_handler,
        .user_ctx  = NULL
    };

    httpd_uri_t capture_uri = {
        .uri       = "/capture",
        .method    = HTTP_GET,
        .handler   = capture_handler,
        .user_ctx  = NULL
    };

    httpd_uri_t stream_uri = {
        .uri       = "/stream",
        .method    = HTTP_GET,
        .handler   = stream_handler,
        .user_ctx  = NULL
    };

    httpd_uri_t led_uri = {
        .uri       = "/led",
        .method    = HTTP_GET,
        .handler   = led_handler,
        .user_ctx  = NULL
    };

    Serial.printf("Starting web server on port: '%d'\n", config.server_port);
    if (httpd_start(&stream_httpd, &config) == ESP_OK) {
        httpd_register_uri_handler(stream_httpd, &index_uri);
        httpd_register_uri_handler(stream_httpd, &capture_uri);
        httpd_register_uri_handler(stream_httpd, &status_uri);
        httpd_register_uri_handler(stream_httpd, &stream_uri);
        httpd_register_uri_handler(stream_httpd, &led_uri);
    }

    Serial.printf("Camera server started on port 81\n");
    Serial.printf("Stream URL: http://%s:81/stream\n", WiFi.localIP().toString().c_str());
    Serial.printf("Snapshot URL: http://%s:81/capture\n", WiFi.localIP().toString().c_str());
}

void setup() {
    Serial.begin(115200);
    Serial.setDebugOutput(true);
    Serial.println();

    camera_config_t config;
    config.ledc_channel = LEDC_CHANNEL_0;
    config.ledc_timer = LEDC_TIMER_0;
    config.pin_d0 = Y2_GPIO_NUM;
    config.pin_d1 = Y3_GPIO_NUM;
    config.pin_d2 = Y4_GPIO_NUM;
    config.pin_d3 = Y5_GPIO_NUM;
    config.pin_d4 = Y6_GPIO_NUM;
    config.pin_d5 = Y7_GPIO_NUM;
    config.pin_d6 = Y8_GPIO_NUM;
    config.pin_d7 = Y9_GPIO_NUM;
    config.pin_xclk = XCLK_GPIO_NUM;
    config.pin_pclk = PCLK_GPIO_NUM;
    config.pin_vsync = VSYNC_GPIO_NUM;
    config.pin_href = HREF_GPIO_NUM;
    config.pin_sccb_sda = SIOD_GPIO_NUM;
    config.pin_sccb_scl = SIOC_GPIO_NUM;
    config.pin_pwdn = PWDN_GPIO_NUM;
    config.pin_reset = RESET_GPIO_NUM;
    config.xclk_freq_hz = 20000000;
    config.frame_size = FRAMESIZE_QVGA;
    config.pixel_format = PIXFORMAT_JPEG;
    config.grab_mode = CAMERA_GRAB_LATEST;
    config.fb_location = CAMERA_FB_IN_DRAM;
    config.jpeg_quality = 12;
    config.fb_count = 1;

    esp_err_t err = esp_camera_init(&config);
    if (err != ESP_OK) {
        Serial.printf("Camera init failed with error 0x%x", err);
        camera_initialized = false;
        return;
    }
    camera_initialized = true;

    sensor_t * s = esp_camera_sensor_get();
    if (s->id.PID == OV3660_PID) {
        s->set_vflip(s, 1);
        s->set_brightness(s, 1);
        s->set_saturation(s, -2);
    }
    s->set_framesize(s, FRAMESIZE_QVGA);

    preferences.begin("wifi-config", true);
    String saved_ssid = preferences.getString("ssid", "");
    String saved_password = preferences.getString("password", "");
    preferences.end();

    bool has_credentials = saved_ssid.length() > 0;

    if (has_credentials) {
        Serial.printf("Found saved WiFi credentials for: %s\n", saved_ssid.c_str());
        WiFi.mode(WIFI_STA);
        WiFi.begin(saved_ssid.c_str(), saved_password.c_str());

        Serial.print("Connecting to WiFi");
        int attempts = 0;
        while (WiFi.status() != WL_CONNECTED && attempts < 20) {
            delay(500);
            Serial.print(".");
            attempts++;
        }
    }

    if (WiFi.status() != WL_CONNECTED) {
        if (has_credentials) {
            Serial.println("\nFailed to connect to saved WiFi");
        }
        Serial.println("WiFi not configured. Use configure.py to set credentials.");
        Serial.println("Entering configuration mode...");

        WiFi.mode(WIFI_AP);
        WiFi.softAP("ESP32-CAM-Setup", "configure");
        Serial.println("AP started: ESP32-CAM-Setup (password: configure)");
        Serial.println("Connect and configure via serial or web interface");
    } else {
        Serial.println("");
        Serial.println("WiFi connected");
        startCameraServer();

        Serial.print("Camera Ready! Use 'http://");
        Serial.print(WiFi.localIP());
        Serial.println(":81' to connect");
    }

    pinMode(LED_GPIO_NUM, OUTPUT);
    digitalWrite(LED_GPIO_NUM, LOW);
}

bool parseConfig(String cmd, String &ssid, String &password) {
    if (!cmd.startsWith("CONFIG:")) return false;

    String json = cmd.substring(7);

    int ssidStart = json.indexOf("\"ssid\":\"");
    if (ssidStart < 0) return false;
    ssidStart += 8;
    int ssidEnd = json.indexOf("\"", ssidStart);
    if (ssidEnd < 0) return false;
    ssid = json.substring(ssidStart, ssidEnd);

    int passStart = json.indexOf("\"password\":\"");
    if (passStart < 0) return false;
    passStart += 12;
    int passEnd = json.indexOf("\"", passStart);
    if (passEnd < 0) return false;
    password = json.substring(passStart, passEnd);

    return ssid.length() > 0;
}

void handleConfig(String ssid, String password) {
    Serial.println("OK");

    preferences.begin("wifi-config", false);
    preferences.putString("ssid", ssid);
    preferences.putString("password", password);
    preferences.end();
    Serial.println("WiFi credentials saved to flash");

    if (!camera_initialized) {
        Serial.println("Camera not initialized, retrying...");
        camera_config_t config;
        config.ledc_channel = LEDC_CHANNEL_0;
        config.ledc_timer = LEDC_TIMER_0;
        config.pin_d0 = Y2_GPIO_NUM;
        config.pin_d1 = Y3_GPIO_NUM;
        config.pin_d2 = Y4_GPIO_NUM;
        config.pin_d3 = Y5_GPIO_NUM;
        config.pin_d4 = Y6_GPIO_NUM;
        config.pin_d5 = Y7_GPIO_NUM;
        config.pin_d6 = Y8_GPIO_NUM;
        config.pin_d7 = Y9_GPIO_NUM;
        config.pin_xclk = XCLK_GPIO_NUM;
        config.pin_pclk = PCLK_GPIO_NUM;
        config.pin_vsync = VSYNC_GPIO_NUM;
        config.pin_href = HREF_GPIO_NUM;
        config.pin_sccb_sda = SIOD_GPIO_NUM;
        config.pin_sccb_scl = SIOC_GPIO_NUM;
        config.pin_pwdn = PWDN_GPIO_NUM;
        config.pin_reset = RESET_GPIO_NUM;
        config.xclk_freq_hz = 20000000;
        config.frame_size = FRAMESIZE_QVGA;
        config.pixel_format = PIXFORMAT_JPEG;
        config.grab_mode = CAMERA_GRAB_LATEST;
        config.fb_location = CAMERA_FB_IN_DRAM;
        config.jpeg_quality = 12;
        config.fb_count = 1;

        esp_err_t err = esp_camera_init(&config);
        if (err != ESP_OK) {
            Serial.printf("Camera init failed: 0x%x\n", err);
        } else {
            camera_initialized = true;
            Serial.println("Camera initialized successfully");
        }
    }

    Serial.printf("Connecting to %s...\n", ssid.c_str());

    WiFi.mode(WIFI_STA);
    WiFi.begin(ssid.c_str(), password.c_str());

    int attempts = 0;
    while (WiFi.status() != WL_CONNECTED && attempts < 30) {
        delay(500);
        Serial.print(".");
        attempts++;
    }

    if (WiFi.status() == WL_CONNECTED) {
        Serial.println("\nWiFi connected");
        if (camera_initialized) {
            startCameraServer();
            Serial.printf("Camera Ready! Use 'http://%s:81' to connect\n", WiFi.localIP().toString().c_str());
        } else {
            Serial.println("Camera not available - check hardware");
        }
    } else {
        Serial.println("\nWiFi connection failed");
    }
}

void loop() {
    if (Serial.available()) {
        String cmd = Serial.readStringUntil('\n');
        cmd.trim();

        if (cmd.startsWith("CONFIG:")) {
            String ssid, password;
            if (parseConfig(cmd, ssid, password)) {
                handleConfig(ssid, password);
            } else {
                Serial.println("ERROR: Invalid config format");
            }
        } else if (WiFi.status() == WL_CONNECTED) {
            if (cmd.startsWith("GET_IP")) {
                Serial.println(WiFi.localIP().toString());
            } else if (cmd.startsWith("GET_STATUS")) {
                Serial.printf("{\"ip\":\"%s\",\"rssi\":%d}\n",
                    WiFi.localIP().toString().c_str(), WiFi.RSSI());
            }
        }
    }
}
