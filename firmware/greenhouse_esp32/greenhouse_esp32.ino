/*
 * Agricultural Intelligence Platform — ESP32 Plug-and-Play Firmware
 *
 * Hardware:
 *   ESP32 DevKit V1
 *   BMP280: temperature (air_temperature_c, C) and pressure (pressure_hpa, hPa) over I2C (SDA=21, SCL=22)
 *   BH1750: illuminance (illuminance_lux, lux) over I2C (SDA=21, SCL=22)
 *   HW-103: binary rain detection (rain_detected, binary) on GPIO 35
 *   Water-level sensor: analog water level (water_level_pct, %) on GPIO 32
 *   Soil-moisture sensor: skipped while faulty (retains backend simulator feed)
 *
 * Plug-and-Play Features:
 *   - WiFiManager captive-portal provisioning (WPA2 AP "AgriIntel-<MAC>" at 192.168.4.1)
 *   - Persistent settings stored in NVS via Preferences.h across power cycles
 *   - On-demand configuration portal via BOOT button (GPIO 0 held 3s) or Serial command ('c')
 *   - Non-blocking Wi-Fi auto-reconnection with bounded retry backoff
 *   - Secure HTTPS support with TLS certificate verification (via esp_crt_bundle)
 *   - Device API-Key authentication (X-API-Key header)
 *   - Posts readings to POST /api/readings
 */

#include <Arduino.h>
#include <WiFi.h>
#include <WiFiClient.h>
#include <WiFiClientSecure.h>
#include <HTTPClient.h>
#include <ArduinoJson.h>
#include <Wire.h>
#include <Adafruit_BMP280.h>
#include <BH1750.h>
#include <Preferences.h>
#include <WiFiManager.h>
#include <math.h>
#include <string.h>

#if __has_include(<esp_crt_bundle.h>)
#include <esp_crt_bundle.h>
#define HAS_ESP_CRT_BUNDLE 1
#endif

#if __has_include("secrets.h")
#include "secrets.h"
#else
#define WIFI_SSID ""
#define WIFI_PASSWORD ""
#define BACKEND_URL "http://192.168.1.50:8000/api/readings"
#define API_KEY ""
#define SENSOR_ID "esp32-greenhouse-01"
#endif

// Pin mapping
constexpr int PIN_I2C_SDA = 21;
constexpr int PIN_I2C_SCL = 22;
constexpr int PIN_SOIL = 34;
constexpr int PIN_RAIN = 35;
constexpr int PIN_WATER_LEVEL = 32;
constexpr int PIN_BOOT_BUTTON = 0; // BOOT button on ESP32 DevKit V1 (active LOW)

// Timing
constexpr unsigned long SAMPLE_INTERVAL_MS = 5000UL;
constexpr unsigned long WIFI_RETRY_INTERVAL_MS = 5000UL;
constexpr unsigned long HTTP_TIMEOUT_MS = 5000UL;
constexpr unsigned int PORTAL_TIMEOUT_SECONDS = 180; // 3 minutes timeout to prevent permanent blocking

// Storage & Runtime Configuration
Preferences preferences;
char backendUrl[128] = BACKEND_URL;
char apiKey[64] = API_KEY;
char sensorId[64] = SENSOR_ID;
bool shouldSaveConfig = false;

// Sensors
Adafruit_BMP280 bmp;
BH1750 lightMeter;

bool bmpReady = false;
bool lightReady = false;
unsigned long lastSampleAtMs = 0;
unsigned long lastWifiRetryMs = 0;

// Callback notifying us of the need to save config
void saveConfigCallback() {
    Serial.println("[portal] user submitted configuration form; will persist to NVS");
    shouldSaveConfig = true;
}

// Load persisted configuration from NVS flash memory
static void loadSavedConfig() {
    preferences.begin("agri-intel", true);
    String savedBackend = preferences.getString("backend_url", BACKEND_URL);
    String savedKey = preferences.getString("api_key", API_KEY);
    String savedSensor = preferences.getString("sensor_id", SENSOR_ID);
    preferences.end();

    if (savedBackend.length() > 0) {
        strncpy(backendUrl, savedBackend.c_str(), sizeof(backendUrl) - 1);
        backendUrl[sizeof(backendUrl) - 1] = '\0';
    }
    if (savedKey.length() > 0) {
        strncpy(apiKey, savedKey.c_str(), sizeof(apiKey) - 1);
        apiKey[sizeof(apiKey) - 1] = '\0';
    }
    if (savedSensor.length() > 0) {
        strncpy(sensorId, savedSensor.c_str(), sizeof(sensorId) - 1);
        sensorId[sizeof(sensorId) - 1] = '\0';
    }

    Serial.println("[nvs] loaded configuration:");
    Serial.printf("      backend_url: %s\n", backendUrl);
    Serial.printf("      sensor_id:   %s\n", sensorId);
    Serial.printf("      api_key:     %s\n", strlen(apiKey) > 0 ? "********" : "(none)");
}

// Persist configuration to NVS flash memory
static void persistConfig() {
    preferences.begin("agri-intel", false);
    preferences.putString("backend_url", backendUrl);
    preferences.putString("api_key", apiKey);
    preferences.putString("sensor_id", sensorId);
    preferences.end();
    Serial.println("[nvs] configuration successfully persisted to flash");
}

// Build the readings endpoint whether BACKEND_URL is a base URL
// or already includes /api/readings.
static String readingsUrl() {
    String url = String(backendUrl);
    url.trim();

    while (url.endsWith("/")) {
        url.remove(url.length() - 1);
    }

    if (!url.endsWith("/api/readings")) {
        url += "/api/readings";
    }

    return url;
}

// Generate a device-unique Access Point SSID based on the ESP32 hardware MAC
static String getDeviceSsid() {
    uint8_t mac[6];
    WiFi.macAddress(mac);
    char buf[32];
    snprintf(buf, sizeof(buf), "AgriIntel-%02X%02X", mac[4], mac[5]);
    return String(buf);
}

// Generate or retrieve a persistent cryptographically random, device-specific WPA2 setup password (12 chars)
static String getOrGenerateSetupPassword() {
    preferences.begin("agri-intel", false);
    String pass = preferences.getString("setup_pass", "");
    if (pass.length() < 10) {
        // High-entropy alphanumeric string using ESP32 hardware TRNG (esp_random())
        const char charset[] = "23456789ABCDEFGHJKLMNPQRSTUVWXYZabcdefghijkmnopqrstuvwxyz";
        const size_t charsetSize = sizeof(charset) - 1;
        char generated[13];
        for (size_t i = 0; i < 12; i++) {
            uint32_t r = esp_random();
            generated[i] = charset[r % charsetSize];
        }
        generated[12] = '\0';
        pass = String(generated);
        preferences.putString("setup_pass", pass);
    }
    preferences.end();
    return pass;
}

// Reveal device setup credentials over secure physical channel (USB serial or physical BOOT button)
static void printSetupCredentials(const char* trigger) {
    String apSsid = getDeviceSsid();
    String apPass = getOrGenerateSetupPassword();
    Serial.println("==================================================");
    Serial.printf( "[auth] Physical verification (%s):\n", trigger);
    Serial.printf( "[auth] Wi-Fi Hotspot:    %s\n", apSsid.c_str());
    Serial.printf( "[auth] Setup Password:  %s\n", apPass.c_str());
    Serial.println("[auth] Portal URL:       http://192.168.4.1");
    Serial.println("==================================================");
}

// Run WiFiManager captive portal with WPA2 security and masked API key input
static void startProvisioningPortal(bool forcePortal = false) {
    WiFiManager wm;
    wm.setSaveConfigCallback(saveConfigCallback);
    wm.setConfigPortalTimeout(PORTAL_TIMEOUT_SECONDS);
    wm.setConnectTimeout(15);

    // Custom captive portal parameters (API key field rendered as password input)
    WiFiManagerParameter custom_backend_url("backend", "Backend URL (http/https)", backendUrl, sizeof(backendUrl));
    WiFiManagerParameter custom_api_key("apikey", "Device API Key (X-API-Key)", apiKey, sizeof(apiKey), "type='password'");
    WiFiManagerParameter custom_sensor_id("sensorid", "Sensor ID", sensorId, sizeof(sensorId));

    wm.addParameter(&custom_backend_url);
    wm.addParameter(&custom_api_key);
    wm.addParameter(&custom_sensor_id);

    String apSsid = getDeviceSsid();
    String apPass = getOrGenerateSetupPassword();

    bool connected = false;
    if (forcePortal) {
        Serial.println("==================================================");
        Serial.printf( "[portal] Starting secure setup hotspot: %s (WPA2)\n", apSsid.c_str());
        Serial.println("[portal] Setup password is protected. To reveal:");
        Serial.println("[portal] - Send 'setup-key' via USB Serial monitor, OR");
        Serial.println("[portal] - Hold physical BOOT button (GPIO 0) for 3s");
        Serial.println("[portal] Connect and navigate to http://192.168.4.1\n");
        Serial.println("==================================================");
        connected = wm.startConfigPortal(apSsid.c_str(), apPass.c_str());
    } else {
        Serial.println("[wifi] connecting with saved credentials (secure hotspot on failure)...");
        connected = wm.autoConnect(apSsid.c_str(), apPass.c_str());
    }

    if (shouldSaveConfig) {
        strncpy(backendUrl, custom_backend_url.getValue(), sizeof(backendUrl) - 1);
        backendUrl[sizeof(backendUrl) - 1] = '\0';

        strncpy(apiKey, custom_api_key.getValue(), sizeof(apiKey) - 1);
        apiKey[sizeof(apiKey) - 1] = '\0';

        strncpy(sensorId, custom_sensor_id.getValue(), sizeof(sensorId) - 1);
        sensorId[sizeof(sensorId) - 1] = '\0';

        persistConfig();
        shouldSaveConfig = false;
    }

    if (connected) {
        // Tear down SoftAP radio so hotspot is not left broadcasting
        WiFi.mode(WIFI_STA);
        Serial.printf("\n[wifi] connected! IP address: %s\n", WiFi.localIP().toString().c_str());
    } else {
        WiFi.mode(WIFI_STA);
        Serial.println("\n[wifi] portal timeout or Wi-Fi not connected; continuing to sampling loop...");
    }
}

// POST one reading using the simulator-compatible JSON shape.
static int httpPost(
    const char* sensorType,
    float value,
    const char* unit
) {
    if (WiFi.status() != WL_CONNECTED) {
        Serial.println("[post] skipped: Wi-Fi disconnected");
        return -1;
    }

    JsonDocument doc;
    doc["sensor_id"] = sensorId;
    doc["type"] = sensorType;
    doc["value"] = value;
    doc["unit"] = unit;

    char body[256];
    size_t len = serializeJson(doc, body, sizeof(body));

    if (len == 0 || len >= sizeof(body)) {
        Serial.println("[post] JSON serialization failed");
        return -1;
    }

    String url = readingsUrl();
    HTTPClient http;
    http.setTimeout(HTTP_TIMEOUT_MS);

    bool isHttps = url.startsWith("https://");
    WiFiClientSecure secureClient;
    WiFiClient plainClient;

    if (isHttps) {
#if defined(HAS_ESP_CRT_BUNDLE)
        // Verify TLS certificate against the system root CA bundle (Let's Encrypt, GTS, etc.)
        secureClient.setCACertBundle(esp_crt_bundle_attach);
#endif
        // Certificate validation is retained — setInsecure() is NOT called.
        if (!http.begin(secureClient, url)) {
            Serial.println("[post] http.begin(secure) failed");
            return -1;
        }
    } else {
        if (!http.begin(plainClient, url)) {
            Serial.println("[post] http.begin(plain) failed");
            return -1;
        }
    }

    http.addHeader("Content-Type", "application/json");

    if (strlen(apiKey) > 0) {
        http.addHeader("X-API-Key", apiKey);
    }

    int status = http.POST(reinterpret_cast<uint8_t*>(body), len);

    Serial.printf(
        "[post] %s %.2f %s -> HTTP %d\n",
        sensorType,
        value,
        unit,
        status
    );

    if (status < 0) {
        Serial.printf(
            "[post] network error: %s\n",
            http.errorToString(status).c_str()
        );
    } else if (status >= 400) {
        String response = http.getString();
        Serial.printf(
            "[post] server response: %s\n",
            response.c_str()
        );
    }

    http.end();
    return status;
}

// Read sensors and send available measurements.
static void sampleAndSend() {
    // BMP280: temperature and pressure only; it does NOT measure humidity.
    if (bmpReady) {
        float temp = bmp.readTemperature();
        if (isfinite(temp)) {
            httpPost("air_temperature_c", temp, "C");
        } else {
            Serial.println("[bmp280] temperature read failed");
        }

        float pressure = bmp.readPressure();
        if (isfinite(pressure) && pressure > 0) {
            httpPost("pressure_hpa", pressure / 100.0f, "hPa");
        } else {
            Serial.println("[bmp280] pressure read failed");
        }
    } else {
        Serial.println("[bmp280] unavailable; skipping readings");
    }

    // BH1750: illuminance.
    if (lightReady) {
        float lux = lightMeter.readLightLevel();
        if (isfinite(lux) && lux >= 0) {
            httpPost("illuminance_lux", lux, "lux");
        } else {
            Serial.println("[bh1750] light read failed");
        }
    } else {
        Serial.println("[bh1750] unavailable; skipping reading");
    }

    // HW-103 rain sensor: binary detection signal (0=dry, 1=rain)
    int rainRaw = analogRead(PIN_RAIN);
    float rainDetected = (rainRaw < 3000) ? 1.0f : 0.0f;
    httpPost("rain_detected", rainDetected, "binary");

    // Water-level sensor: raw ADC converted to nominal percentage (0-100%)
    int waterRaw = analogRead(PIN_WATER_LEVEL);
    float waterPct = (waterRaw / 4095.0f) * 100.0f;
    waterPct = constrain(waterPct, 0.0f, 100.0f);
    httpPost("water_level_pct", waterPct, "%");

    // Keep simulator-provided soil moisture intact (sensor is faulty).
    Serial.println("[soil] skipping faulty soil sensor; retaining simulator feed");
}

void setup() {
    Serial.begin(115200);
    delay(300);

    Serial.println();
    Serial.println("==================================================");
    Serial.println(" Agricultural Intelligence Platform — ESP32 Node ");
    Serial.println("==================================================");

    analogReadResolution(12);

    pinMode(PIN_BOOT_BUTTON, INPUT_PULLUP);
    pinMode(PIN_RAIN, INPUT);
    pinMode(PIN_WATER_LEVEL, INPUT);
    pinMode(PIN_SOIL, INPUT);

    Wire.begin(PIN_I2C_SDA, PIN_I2C_SCL);

    bmpReady = bmp.begin(0x76);
    if (!bmpReady) {
        bmpReady = bmp.begin(0x77);
    }
    if (!bmpReady) {
        Serial.println("[error] BMP280 not found at 0x76 or 0x77; check wiring");
    } else {
        Serial.println("[sensor] BMP280 initialized");
    }

    lightReady = lightMeter.begin(BH1750::CONTINUOUS_HIGH_RES_MODE);
    if (!lightReady) {
        Serial.println("[error] BH1750 initialization failed");
    } else {
        Serial.println("[sensor] BH1750 initialized");
    }

    // Load persisted settings from NVS
    loadSavedConfig();

    // Check if user is holding BOOT button on power-up to force config portal
    bool forcePortal = (digitalRead(PIN_BOOT_BUTTON) == LOW);
    if (forcePortal) {
        Serial.println("[boot] BOOT button detected on startup -> launching captive portal");
    }

    // Start Wi-Fi & configuration portal
    startProvisioningPortal(forcePortal);

    Serial.printf("[config] target endpoint: %s\n", readingsUrl().c_str());
    Serial.println("[boot] initialization complete. Entering monitoring loop.");
    Serial.println("Tip: Hold BOOT button for 3s or send 'setup-key' via Serial to view secure setup password.");
}

void loop() {
    // 1. Check for manual configuration trigger via Serial or BOOT button
    if (Serial.available()) {
        String cmd = Serial.readStringUntil('\n');
        cmd.trim();
        if (cmd == "c" || cmd == "config" || cmd == "setup") {
            Serial.println("[cmd] opening captive portal...");
            startProvisioningPortal(true);
        } else if (cmd == "setup-key" || cmd == "key" || cmd == "pass") {
            printSetupCredentials("Serial command");
        } else if (cmd == "reset") {
            Serial.println("[cmd] resetting all saved NVS and Wi-Fi credentials...");
            preferences.begin("agri-intel", false);
            preferences.clear();
            preferences.end();
            WiFiManager wm;
            wm.resetSettings();
            Serial.println("[cmd] reset complete. Rebooting...");
            delay(1000);
            ESP.restart();
        } else if (cmd == "status") {
            Serial.printf("[status] Wi-Fi: %s (IP: %s, RSSI: %d dBm)\n",
                          WiFi.status() == WL_CONNECTED ? "Connected" : "Disconnected",
                          WiFi.localIP().toString().c_str(), WiFi.RSSI());
            Serial.printf("[status] Endpoint: %s\n", readingsUrl().c_str());
            Serial.printf("[status] Sensor ID: %s\n", sensorId);
        }
    }

    if (digitalRead(PIN_BOOT_BUTTON) == LOW) {
        unsigned long pressStart = millis();
        bool held = false;
        while (digitalRead(PIN_BOOT_BUTTON) == LOW) {
            if (millis() - pressStart >= 3000) {
                held = true;
                break;
            }
            delay(50);
        }
        if (held) {
            printSetupCredentials("BOOT button held 3s");
            startProvisioningPortal(true);
        }
    }

    // 2. Non-blocking Wi-Fi reconnection
    if (WiFi.status() != WL_CONNECTED) {
        unsigned long now = millis();
        if (now - lastWifiRetryMs >= WIFI_RETRY_INTERVAL_MS) {
            lastWifiRetryMs = now;
            Serial.println("[wifi] disconnected; attempting non-blocking reconnect...");
            WiFi.reconnect();
        }
        return;
    }

    // 3. Periodic sampling & transmission
    unsigned long now = millis();
    if (now - lastSampleAtMs >= SAMPLE_INTERVAL_MS) {
        lastSampleAtMs = now;
        sampleAndSend();
    }
}
