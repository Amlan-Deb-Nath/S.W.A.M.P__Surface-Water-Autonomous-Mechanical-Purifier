#include <Arduino.h>
#include "esp_camera.h"
#include <WiFi.h>
#include "board_config.h" // Board Config

// ===========================
// Access Point Credentials 
const char *ssid = "S.W.A.M.P_BOT";
const char *password = "swampbot"; // Password MUST be at least 8 characters!
// ===========================

// GLOBAL VARIABLES: Required by backend handler (app_httpd.cpp)
bool manual_override = true; 
bool sensor_collection_enabled = false;
String latest_sensor_data = ""; // Variable to hold data for the web UI

// Custom RX and TX pins for the ESP32-S3
// These avoid conflicts with the camera bus and USB serial.
#define RX1_PIN 47            // Connect to Mega TX1 (Pin 18)
#define TX1_PIN 21            // Connect to Mega RX1 (Pin 19)

void startCameraServer();
void setupLedFlash();

void setup() {
  Serial.begin(115200);
  
  // Start Serial1 to talk to the Arduino Mega at 115200 baud (both sides must match).
  Serial1.begin(115200, SERIAL_8N1, RX1_PIN, TX1_PIN); // Upgraded from 9600 — must match Mega
  Serial1.setTimeout(100);  // Prevent readStringUntil() from blocking 1s
  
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
  config.frame_size = FRAMESIZE_UXGA;
  config.pixel_format = PIXFORMAT_JPEG;  
  config.grab_mode = CAMERA_GRAB_WHEN_EMPTY;
  config.fb_location = CAMERA_FB_IN_PSRAM;
  config.jpeg_quality = 12;
  config.fb_count = 1;

  // If PSRAM present, initialize with higher resolution settings
  if (config.pixel_format == PIXFORMAT_JPEG) {
    if (psramFound()) {
      config.jpeg_quality = 10;
      config.fb_count = 2;
      config.grab_mode = CAMERA_GRAB_LATEST;
    } else {
      config.frame_size = FRAMESIZE_SVGA;
      config.fb_location = CAMERA_FB_IN_DRAM;
    }
  } else {
    config.frame_size = FRAMESIZE_240X240;
#if CONFIG_IDF_TARGET_ESP32S3
    config.fb_count = 2;
#endif
  }

#if defined(CAMERA_MODEL_ESP_EYE)
  pinMode(13, INPUT_PULLUP);
  pinMode(14, INPUT_PULLUP);
#endif

  // Initialize the camera
  esp_err_t err = esp_camera_init(&config);
  if (err != ESP_OK) {
    Serial.printf("Camera init failed with error 0x%x", err);
    return;
  }

  // Optimize specific sensors (like the OV3660)
  sensor_t *s = esp_camera_sensor_get();
  if (s->id.PID == OV3660_PID) {
    s->set_vflip(s, 1);        
    s->set_brightness(s, 1);   
    s->set_saturation(s, -2);  
  }
  
  if (config.pixel_format == PIXFORMAT_JPEG) {
    s->set_framesize(s, FRAMESIZE_QVGA); // Start stream at standard low latency size
  }

#if defined(CAMERA_MODEL_M5STACK_WIDE) || defined(CAMERA_MODEL_M5STACK_ESP32CAM)
  s->set_vflip(s, 1);
  s->set_hmirror(s, 1);
#endif

#if defined(CAMERA_MODEL_ESP32S3_EYE)
  s->set_vflip(s, 1);
#endif

#if defined(LED_GPIO_NUM)
  setupLedFlash();
#endif

  // Access Point Setup (Hosting own WiFi Network)
  Serial.print("Setting up Wi-Fi Access Point...");
  WiFi.mode(WIFI_AP);
  WiFi.softAP(ssid, password);
  WiFi.setSleep(false); // Prevents WiFi disconnects during heavy streaming

  Serial.println("\n==================================================");
  Serial.print("Wi-Fi Host Hotspot Active! SSID: ");
  Serial.println(ssid);
  Serial.println("==================================================");

  // Start the HTTP servers
  startCameraServer();

  Serial.println("==================================================");
  Serial.println("Camera & Serial Ready!");
  Serial.print("Web UI IP: http://");
  Serial.println(WiFi.softAPIP()); // Usually 192.168.4.1 for AP mode
  Serial.println("==================================================");
}

void loop() {
  // Read any incoming data from the Arduino Mega.
  // readStringUntil() blocks until '\n' or timeout — keep timeout short
  // so we don't starve the HTTP server tasks.
  static char esp32InputBuffer[155]; // Fixed char array to prevent fragmentation
  static uint16_t esp32InputIndex = 0;
  
  while (Serial1.available()) {
    char c = Serial1.read();
    if (c == '\n') {
      esp32InputBuffer[esp32InputIndex] = '\0'; // Null terminate
      String incoming = String(esp32InputBuffer);
      esp32InputIndex = 0; // Reset buffer
      incoming.trim();
      if (incoming.length() > 0) {
        if (incoming.startsWith("ERR:") || incoming.startsWith("CORNER_OK:") || incoming.startsWith("PATH_READY:")) {
          Serial.print("[Mega Feedback]: ");
          Serial.println(incoming);
        } else if (incoming.startsWith("DATA:") && sensor_collection_enabled) {
          latest_sensor_data = incoming.substring(5); // Strip "DATA:" prefix
          Serial.print("[Sensor Data Received]: ");
          Serial.println(latest_sensor_data);
        } else {
          // Log ignored/garbage data — never corrupt sensor table
          Serial.print("[Ignored/Garbage]: ");
          Serial.println(incoming);
        }
      }
    } else if (c != '\r') { // Skip Windows CR characters
      if (esp32InputIndex < 150) {
        esp32InputBuffer[esp32InputIndex++] = c;
      } else {
        Serial.println("[WARN] ESP32 serial buffer overflow, clearing");
        esp32InputIndex = 0; // Discard and reset
      }
    }
  }

  // Yield to FreeRTOS so HTTP server tasks get CPU time.
  // delay() blocks the task; yield() cooperatively releases it without sleeping.
  yield();
}