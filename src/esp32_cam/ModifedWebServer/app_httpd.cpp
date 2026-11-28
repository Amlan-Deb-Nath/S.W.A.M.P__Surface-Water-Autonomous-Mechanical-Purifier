#include "Arduino.h"
#include "board_config.h"
#include "camera_index.h"
#include "esp32-hal-ledc.h"
#include "esp_camera.h"
#include "esp_http_server.h"
#include "esp_timer.h"
#include "img_converters.h"

// Bring in the global flags and variables from the main .ino file
extern bool manual_override;
extern HardwareSerial Serial1;
extern String latest_sensor_data;
extern bool sensor_collection_enabled;

#if defined(LED_GPIO_NUM)
#define CONFIG_LED_MAX_INTENSITY 255
int led_duty = 0;
bool isStreaming = false;
#endif

typedef struct {
  httpd_req_t *req;
  size_t len;
} jpg_chunking_t;

#define PART_BOUNDARY "123456789000000000000987654321"
static const char *_STREAM_CONTENT_TYPE =
    "multipart/x-mixed-replace;boundary=" PART_BOUNDARY;
static const char *_STREAM_BOUNDARY = "\r\n--" PART_BOUNDARY "\r\n";
static const char *_STREAM_PART = "Content-Type: image/jpeg\r\nContent-Length: "
                                  "%u\r\nX-Timestamp: %d.%06d\r\n\r\n";

httpd_handle_t stream_httpd = NULL;
httpd_handle_t camera_httpd = NULL;

#if defined(LED_GPIO_NUM)
void enable_led(bool en) {
  int duty = en ? led_duty : 0;
  if (en && isStreaming && (led_duty > CONFIG_LED_MAX_INTENSITY)) {
    duty = CONFIG_LED_MAX_INTENSITY;
  }
  ledcWrite(LED_GPIO_NUM, duty);
}
#endif

static esp_err_t parse_get(httpd_req_t *req, char **obuf) {
  char *buf = NULL;
  size_t buf_len = 0;

  buf_len = httpd_req_get_url_query_len(req) + 1;
  if (buf_len > 1) {
    buf = (char *)malloc(buf_len);
    if (!buf) {
      httpd_resp_send_500(req);
      return ESP_FAIL;
    }
    if (httpd_req_get_url_query_str(req, buf, buf_len) == ESP_OK) {
      *obuf = buf;
      return ESP_OK;
    }
    free(buf);
  }
  httpd_resp_send_404(req);
  return ESP_FAIL;
}

// =========================================================================
// CUSTOM: Handler for Web Interface Manual Control with PC Debugging
// =========================================================================
static esp_err_t action_handler(httpd_req_t *req) {
  char *buf = NULL;
  char cmd[64]; // Enlarged: SET_X:lat,lon can be ~28 chars

  if (parse_get(req, &buf) == ESP_OK) {
    if (httpd_query_key_value(buf, "go", cmd, sizeof(cmd)) == ESP_OK) {

      // 1. Mode Switching
      if (!strcmp(cmd, "auto")) {
        manual_override = false;
        Serial1.println("AUTO");
        Serial.println("[ESP32 Web] Mode → AUTO");
      } else if (!strcmp(cmd, "manual")) {
        manual_override = true;
        Serial1.println("MANUAL");
        Serial.println("[ESP32 Web] Mode → MANUAL");
      }
      // 2. Speed — allowed in ANY mode (was incorrectly gated behind
      // manual_override)
      else if (!strncmp(cmd, "SPEED:", 6)) {
        Serial1.println(cmd);
        Serial.print("[ESP32 Web] Sent: ");
        Serial.println(cmd);
      }
      // 3. GPS Corner Setting — allowed in any mode, forwarded as-is to Mega
      else if (!strncmp(cmd, "SET_", 4)) {
        Serial1.println(cmd);
        Serial.print("[ESP32 Web] Corner cmd: ");
        Serial.println(cmd);
      }
      // 4. Sensor Data Toggle — MUST be before the manual_override gate
      //    (was previously in a dead else-if branch when manual_override==true)
      else if (!strcmp(cmd, "start_sensor")) {
        sensor_collection_enabled = true;
        Serial1.println("START_SENSOR");
        Serial.println(
            "[ESP32 Web] *** FETCH DATA ON — Sent: START_SENSOR ***");
      } else if (!strcmp(cmd, "stop_sensor")) {
        sensor_collection_enabled = false;
        latest_sensor_data = "";
        Serial1.println("STOP_SENSOR");
        Serial.println(
            "[ESP32 Web] *** FETCH DATA OFF — Sent: STOP_SENSOR ***");
      }
      // 5. AI Brain specific commands — bypass uppercase translation
      else if (!strcmp(cmd, "PAUSE_AUTO")) {
        Serial1.println("PAUSE_AUTO");
        Serial.println("[ESP32 Web] → PAUSE_AUTO");
      } else if (!strcmp(cmd, "RESUME_AUTO")) {
        Serial1.println("RESUME_AUTO");
        Serial.println("[ESP32 Web] → RESUME_AUTO");
      } else if (!strcmp(cmd, "AUTO")) {
        Serial1.println("AUTO");
        Serial.println("[ESP32 Web] → AUTO");
      } else if (!strcmp(cmd, "ai_fwd")) {
        Serial1.println("fwd");
        Serial.println("[ESP32 Web] → fwd (AI)");
      } else if (!strcmp(cmd, "ai_rev")) {
        Serial1.println("backward");
        Serial.println("[ESP32 Web] → backward (AI)");
      } else if (!strcmp(cmd, "ai_left")) {
        Serial1.println("left");
        Serial.println("[ESP32 Web] → left (AI)");
      } else if (!strcmp(cmd, "ai_right")) {
        Serial1.println("right");
        Serial.println("[ESP32 Web] → right (AI)");
      } else if (!strcmp(cmd, "ai_stop")) {
        Serial1.println("stop");
        Serial.println("[ESP32 Web] → stop (AI)");
      }

      // 6. Manual Directional commands (from Web UI) — translated to uppercase
      // Set manual_override so ESP32 flag stays in sync with actual bot state.
      else if (!strcmp(cmd, "fwd")) {
        manual_override = true;
        Serial1.println("FORWARD");
        Serial.println("[ESP32 Web] → FORWARD");
      } else if (!strcmp(cmd, "rev")) {
        manual_override = true;
        Serial1.println("BACKWARD");
        Serial.println("[ESP32 Web] → BACKWARD");
      } else if (!strcmp(cmd, "left")) {
        manual_override = true;
        Serial1.println("LEFT");
        Serial.println("[ESP32 Web] → LEFT");
      } else if (!strcmp(cmd, "right")) {
        manual_override = true;
        Serial1.println("RIGHT");
        Serial.println("[ESP32 Web] → RIGHT");
      } else if (!strcmp(cmd, "stop")) {
        manual_override = true;
        Serial1.println("STOP");
        Serial.println("[ESP32 Web] → STOP");
      }
    }
    free(buf);
  }

  httpd_resp_set_hdr(req, "Access-Control-Allow-Origin", "*");
  return httpd_resp_send(req, NULL, 0);
}

// =========================================================================
// CUSTOM: Handler to serve Arduino Sensor Data to the UI Table
// =========================================================================
static esp_err_t sensordata_handler(httpd_req_t *req) {
  httpd_resp_set_type(req, "text/plain");
  httpd_resp_set_hdr(req, "Access-Control-Allow-Origin", "*");

  // Send whatever string the Arduino gave us directly back to the webpage
  esp_err_t res = httpd_resp_send(req, latest_sensor_data.c_str(),
                                  latest_sensor_data.length());

  // Clear the data so we don't send duplicate data on the next fetch
  latest_sensor_data = "";

  return res;
}

static size_t jpg_encode_stream(void *arg, size_t index, const void *data,
                                size_t len) {
  jpg_chunking_t *j = (jpg_chunking_t *)arg;
  if (!index) {
    j->len = 0;
  }
  if (httpd_resp_send_chunk(j->req, (const char *)data, len) != ESP_OK) {
    return 0;
  }
  j->len += len;
  return len;
}

static esp_err_t capture_handler(httpd_req_t *req) {
  camera_fb_t *fb = NULL;
  esp_err_t res = ESP_OK;

#if defined(LED_GPIO_NUM)
  enable_led(true);
  vTaskDelay(150 / portTICK_PERIOD_MS);
  fb = esp_camera_fb_get();
  enable_led(false);
#else
  fb = esp_camera_fb_get();
#endif

  if (!fb) {
    return ESP_FAIL;
  }

  httpd_resp_set_type(req, "image/jpeg");
  httpd_resp_set_hdr(req, "Content-Disposition",
                     "inline; filename=capture.jpg");
  httpd_resp_set_hdr(req, "Access-Control-Allow-Origin", "*");

  if (fb->format == PIXFORMAT_JPEG) {
    res = httpd_resp_send(req, (const char *)fb->buf, fb->len);
  } else {
    jpg_chunking_t jchunk = {req, 0};
    res = frame2jpg_cb(fb, 80, jpg_encode_stream, &jchunk) ? ESP_OK : ESP_FAIL;
    httpd_resp_send_chunk(req, NULL, 0);
  }
  esp_camera_fb_return(fb);
  return res;
}

// =========================================================================
// CUSTOM: Burst Capture Handler — streams N fresh JPEG frames as multipart
// GET /burst         → captures 10 frames (default)
// GET /burst?count=5 → captures 5 frames  (max 20)
// =========================================================================
static esp_err_t burst_handler(httpd_req_t *req) {
  int burst_count = 10;

  // Parse optional ?count= param without sending 404 on missing query string
  size_t qlen = httpd_req_get_url_query_len(req) + 1;
  if (qlen > 1) {
    char *qbuf = (char *)malloc(qlen);
    if (qbuf) {
      if (httpd_req_get_url_query_str(req, qbuf, qlen) == ESP_OK) {
        char count_str[8] = {0};
        if (httpd_query_key_value(qbuf, "count", count_str,
                                  sizeof(count_str)) == ESP_OK) {
          int n = atoi(count_str);
          if (n >= 1 && n <= 20)
            burst_count = n;
        }
      }
      free(qbuf);
    }
  }

  Serial.printf("[Burst] Starting: %d frames\n", burst_count);

  esp_err_t res = httpd_resp_set_type(req, _STREAM_CONTENT_TYPE);
  if (res != ESP_OK)
    return res;
  httpd_resp_set_hdr(req, "Access-Control-Allow-Origin", "*");

  int captured = 0;
  for (int i = 0; i < burst_count; i++) {
    camera_fb_t *fb = NULL;
    uint8_t *jpg_buf = NULL;
    size_t jpg_len = 0;
    bool need_free = false;

#if defined(LED_GPIO_NUM)
    enable_led(true);
    vTaskDelay(40 / portTICK_PERIOD_MS);
#endif

    fb = esp_camera_fb_get();

#if defined(LED_GPIO_NUM)
    enable_led(false);
#endif

    if (!fb) {
      Serial.printf("[Burst] Frame %d/%d: camera grab failed\n", i + 1,
                    burst_count);
      continue;
    }

    if (fb->format != PIXFORMAT_JPEG) {
      bool ok = frame2jpg(fb, 80, &jpg_buf, &jpg_len);
      esp_camera_fb_return(fb);
      fb = NULL;
      if (!ok) {
        Serial.printf("[Burst] Frame %d/%d: JPEG convert failed\n", i + 1,
                      burst_count);
        continue;
      }
      need_free = true;
    } else {
      jpg_buf = fb->buf;
      jpg_len = fb->len;
    }

    char part_hdr[160];
    size_t hlen = snprintf(part_hdr, sizeof(part_hdr),
                           "Content-Type: image/jpeg\r\nContent-Length: "
                           "%u\r\nX-Frame-Index: %d\r\n\r\n",
                           jpg_len, i + 1);

    res =
        httpd_resp_send_chunk(req, _STREAM_BOUNDARY, strlen(_STREAM_BOUNDARY));
    if (res == ESP_OK)
      res = httpd_resp_send_chunk(req, part_hdr, hlen);
    if (res == ESP_OK)
      res = httpd_resp_send_chunk(req, (const char *)jpg_buf, jpg_len);

    if (fb) {
      esp_camera_fb_return(fb);
      fb = NULL;
    }
    if (need_free) {
      free(jpg_buf);
      jpg_buf = NULL;
    }

    if (res != ESP_OK) {
      Serial.printf("[Burst] Frame %d/%d: send failed\n", i + 1, burst_count);
      break;
    }

    captured++;
    Serial.printf("[Burst] Frame %d/%d sent (%u bytes)\n", i + 1, burst_count,
                  jpg_len);
    vTaskDelay(30 / portTICK_PERIOD_MS); // Small inter-frame gap
  }

  httpd_resp_send_chunk(req, NULL, 0); // Terminate chunked response
  Serial.printf("[Burst] Done: %d/%d frames sent\n", captured, burst_count);
  return ESP_OK;
}

static esp_err_t stream_handler(httpd_req_t *req) {
  camera_fb_t *fb = NULL;
  struct timeval _timestamp;
  esp_err_t res = ESP_OK;
  size_t _jpg_buf_len = 0;
  uint8_t *_jpg_buf = NULL;
  char *part_buf[128];

  res = httpd_resp_set_type(req, _STREAM_CONTENT_TYPE);
  if (res != ESP_OK) {
    return res;
  }
  httpd_resp_set_hdr(req, "Access-Control-Allow-Origin", "*");

#if defined(LED_GPIO_NUM)
  isStreaming = true;
  enable_led(true);
#endif

  while (true) {
    fb = esp_camera_fb_get();
    if (!fb) {
      res = ESP_FAIL;
    } else {
      _timestamp.tv_sec = fb->timestamp.tv_sec;
      _timestamp.tv_usec = fb->timestamp.tv_usec;
      if (fb->format != PIXFORMAT_JPEG) {
        bool jpeg_converted = frame2jpg(fb, 80, &_jpg_buf, &_jpg_buf_len);
        esp_camera_fb_return(fb);
        fb = NULL;
        if (!jpeg_converted) {
          res = ESP_FAIL;
        }
      } else {
        _jpg_buf_len = fb->len;
        _jpg_buf = fb->buf;
      }
    }
    if (res == ESP_OK) {
      res = httpd_resp_send_chunk(req, _STREAM_BOUNDARY,
                                  strlen(_STREAM_BOUNDARY));
    }
    if (res == ESP_OK) {
      size_t hlen = snprintf((char *)part_buf, 128, _STREAM_PART, _jpg_buf_len,
                             _timestamp.tv_sec, _timestamp.tv_usec);
      res = httpd_resp_send_chunk(req, (const char *)part_buf, hlen);
    }
    if (res == ESP_OK) {
      res = httpd_resp_send_chunk(req, (const char *)_jpg_buf, _jpg_buf_len);
    }
    if (fb) {
      esp_camera_fb_return(fb);
      fb = NULL;
      _jpg_buf = NULL;
    } else if (_jpg_buf) {
      free(_jpg_buf);
      _jpg_buf = NULL;
    }
    if (res != ESP_OK) {
      break;
    }
  }
#if defined(LED_GPIO_NUM)
  isStreaming = false;
  enable_led(false);
#endif
  return res;
}

static esp_err_t cmd_handler(httpd_req_t *req) {
  char *buf = NULL;
  char variable[32];
  char value[32];

  if (parse_get(req, &buf) != ESP_OK) {
    return ESP_FAIL;
  }
  if (httpd_query_key_value(buf, "var", variable, sizeof(variable)) != ESP_OK ||
      httpd_query_key_value(buf, "val", value, sizeof(value)) != ESP_OK) {
    free(buf);
    httpd_resp_send_404(req);
    return ESP_FAIL;
  }
  free(buf);

  int val = atoi(value);
  sensor_t *s = esp_camera_sensor_get();
  int res = 0;

  if (!strcmp(variable, "framesize")) {
    if (s->pixformat == PIXFORMAT_JPEG)
      res = s->set_framesize(s, (framesize_t)val);
  } else if (!strcmp(variable, "quality")) {
    res = s->set_quality(s, val);
  } else if (!strcmp(variable, "hmirror")) {
    res = s->set_hmirror(s, val);
  } else if (!strcmp(variable, "vflip")) {
    res = s->set_vflip(s, val);
  }
#if defined(LED_GPIO_NUM)
  else if (!strcmp(variable, "led_intensity")) {
    led_duty = val;
    if (isStreaming) {
      enable_led(true);
    }
  }
#endif
  else {
    res = -1;
  }

  if (res < 0) {
    return httpd_resp_send_500(req);
  }
  httpd_resp_set_hdr(req, "Access-Control-Allow-Origin", "*");
  return httpd_resp_send(req, NULL, 0);
}

static esp_err_t status_handler(httpd_req_t *req) {
  static char json_response[1024];
  sensor_t *s = esp_camera_sensor_get();
  char *p = json_response;
  char *end = json_response + sizeof(json_response);

  *p++ = '{';
  p += snprintf(p, end - p, "\"framesize\":%u,", s->status.framesize);
  p += snprintf(p, end - p, "\"quality\":%u,", s->status.quality);
  p += snprintf(p, end - p, "\"hmirror\":%u,", s->status.hmirror);
  p += snprintf(p, end - p, "\"vflip\":%u", s->status.vflip);
#if defined(LED_GPIO_NUM)
  p += snprintf(p, end - p, ",\"led_intensity\":%u", led_duty);
#else
  p += snprintf(p, end - p, ",\"led_intensity\":%d", -1);
#endif

  *p++ = '}';
  *p++ = 0;

  httpd_resp_set_type(req, "application/json");
  httpd_resp_set_hdr(req, "Access-Control-Allow-Origin", "*");
  return httpd_resp_send(req, json_response, strlen(json_response));
}

static esp_err_t index_handler(httpd_req_t *req) {
  httpd_resp_set_type(req, "text/html");
  httpd_resp_set_hdr(req, "Content-Encoding", "gzip");
  sensor_t *s = esp_camera_sensor_get();
  if (s != NULL) {
    // Serve your updated UI design to the browser
    return httpd_resp_send(req, (const char *)index_ov3660_html_gz,
                           index_ov3660_html_gz_len);
  } else {
    return httpd_resp_send_500(req);
  }
}

void startCameraServer() {
  httpd_config_t config = HTTPD_DEFAULT_CONFIG();
  config.max_uri_handlers = 16;

  httpd_uri_t index_uri = {.uri = "/",
                           .method = HTTP_GET,
                           .handler = index_handler,
                           .user_ctx = NULL};
  httpd_uri_t status_uri = {.uri = "/status",
                            .method = HTTP_GET,
                            .handler = status_handler,
                            .user_ctx = NULL};
  httpd_uri_t cmd_uri = {.uri = "/control",
                         .method = HTTP_GET,
                         .handler = cmd_handler,
                         .user_ctx = NULL};
  httpd_uri_t capture_uri = {.uri = "/capture",
                             .method = HTTP_GET,
                             .handler = capture_handler,
                             .user_ctx = NULL};
  httpd_uri_t stream_uri = {.uri = "/stream",
                            .method = HTTP_GET,
                            .handler = stream_handler,
                            .user_ctx = NULL};

  // Custom Action, Data & Burst endpoints
  httpd_uri_t action_uri = {.uri = "/action",
                            .method = HTTP_GET,
                            .handler = action_handler,
                            .user_ctx = NULL};
  httpd_uri_t sensordata_uri = {.uri = "/sensordata",
                                .method = HTTP_GET,
                                .handler = sensordata_handler,
                                .user_ctx = NULL};
  httpd_uri_t burst_uri = {.uri = "/burst",
                           .method = HTTP_GET,
                           .handler = burst_handler,
                           .user_ctx = NULL};

  if (httpd_start(&camera_httpd, &config) == ESP_OK) {
    httpd_register_uri_handler(camera_httpd, &index_uri);
    httpd_register_uri_handler(camera_httpd, &cmd_uri);
    httpd_register_uri_handler(camera_httpd, &status_uri);
    httpd_register_uri_handler(camera_httpd, &capture_uri);

    // Attach our custom endpoints
    httpd_register_uri_handler(camera_httpd, &action_uri);
    httpd_register_uri_handler(camera_httpd, &sensordata_uri);
    httpd_register_uri_handler(camera_httpd, &burst_uri);
  }

  config.server_port += 1;
  config.ctrl_port += 1;
  if (httpd_start(&stream_httpd, &config) == ESP_OK) {
    httpd_register_uri_handler(stream_httpd, &stream_uri);
  }
}

void setupLedFlash() {
#if defined(LED_GPIO_NUM)
  ledcAttach(LED_GPIO_NUM, 5000, 8);
#endif
}