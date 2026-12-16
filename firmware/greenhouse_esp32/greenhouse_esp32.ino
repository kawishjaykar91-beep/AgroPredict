/*
 * Agricultural Intelligence Platform — ESP32 USB Serial Firmware
 *
 * Hardware:
 *   - ESP32 DevKit V1 (30-pin / 36-pin)
 *   - BMP280: Temperature (air_temperature_c, C) and Pressure (pressure_hpa, hPa)
 *             via I2C (SDA=GPIO 21, SCL=GPIO 22)
 *   - BH1750: Ambient Light (illuminance_lux, lux)
 *             via I2C (SDA=GPIO 21, SCL=GPIO 22)
 *   - Rain Sensor: Raw ADC on GPIO 35 (rain_raw, adc)
 *   - Water Level Sensor: Raw ADC on GPIO 32 (water_level_raw, adc)
 *   - Soil Moisture: Hardware sensor faulty; skipped intentionally to maintain
 *     clean validated telemetry (soil simulated in backend baseline)
 *
 * Telemetry Protocol:
 *   - Baud rate: 115200 baud
 *   - Format: Newline-delimited JSON (NDJSON)
 *   - Non-JSON diagnostic messages are prefixed with "[DIAG] " so the backend
 *     serial bridge safely ignores them without JSON parse errors.
 *   - Pure USB serial — no Wi-Fi, HTTP, credentials, or API keys required.
 */

#include <Arduino.h>
#include <Wire.h>
#include <Adafruit_BMP280.h>
#include <BH1750.h>
#include <ArduinoJson.h>
#include <math.h>

// Sensor ID identifier
static const char SENSOR_ID[] = "esp32-greenhouse-01";

// Hardware Pin Configuration
constexpr int PIN_I2C_SDA = 21;
constexpr int PIN_I2C_SCL = 22;
constexpr int PIN_RAIN_ADC = 35;       // Analog input 1 (ADC1)
constexpr int PIN_WATER_LEVEL_ADC = 32; // Analog input 1 (ADC1)

// Telemetry Timing
constexpr unsigned long SAMPLE_INTERVAL_MS = 2500UL; // 2.5 second telemetry cycle
unsigned long lastSampleTimeMs = 0;

// Sensor Drivers
Adafruit_BMP280 bmp;
BH1750 lightMeter;

bool bmpAvailable = false;
bool lightMeterAvailable = false;

// Helper to emit one clean NDJSON record
static void emitReading(const char* type, float value, const char* unit) {
    if (!isfinite(value)) {
        return;
    }

    StaticJsonDocument<192> doc;
    doc["sensor_id"] = SENSOR_ID;
    doc["type"] = type;
    doc["value"] = serialized(String(value, 2));
    doc["unit"] = unit;
    doc["source"] = "esp32";

    serializeJson(doc, Serial);
    Serial.write('\n');
}

void setup() {
    Serial.begin(115200);
    delay(200);

    Serial.println("[DIAG] ESP32 USB Serial Telemetry Node Initializing...");

    // ADC Resolution: 12-bit (0 - 4095)
    analogReadResolution(12);

    pinMode(PIN_RAIN_ADC, INPUT);
    pinMode(PIN_WATER_LEVEL_ADC, INPUT);

    // Initialize I2C bus
    Wire.begin(PIN_I2C_SDA, PIN_I2C_SCL);

    // Initialize BMP280 (check default 0x76, fallback to 0x77)
    bmpAvailable = bmp.begin(0x76);
    if (!bmpAvailable) {
        bmpAvailable = bmp.begin(0x77);
    }

    if (bmpAvailable) {
        Serial.println("[DIAG] BMP280 initialized successfully.");
    } else {
        Serial.println("[DIAG] BMP280 not found on 0x76 or 0x77. Check I2C wiring.");
    }

    // Initialize BH1750 light sensor
    lightMeterAvailable = lightMeter.begin(BH1750::CONTINUOUS_HIGH_RES_MODE);
    if (lightMeterAvailable) {
        Serial.println("[DIAG] BH1750 initialized successfully.");
    } else {
        Serial.println("[DIAG] BH1750 initialization failed. Check I2C wiring.");
    }

    Serial.println("[DIAG] ESP32 USB Serial ready at 115200 baud.");
}

void loop() {
    unsigned long now = millis();

    // Check if sampling interval elapsed
    if (now - lastSampleTimeMs >= SAMPLE_INTERVAL_MS) {
        lastSampleTimeMs = now;

        // 1. BMP280: Temperature and Pressure
        if (bmpAvailable) {
            float temp = bmp.readTemperature();
            if (isfinite(temp) && temp > -50.0f && temp < 85.0f) {
                emitReading("air_temperature_c", temp, "C");
            }

            float pressure = bmp.readPressure();
            if (isfinite(pressure) && pressure > 30000.0f && pressure < 120000.0f) {
                emitReading("pressure_hpa", pressure / 100.0f, "hPa");
            }
        }

        // 2. BH1750: Illuminance
        if (lightMeterAvailable) {
            float lux = lightMeter.readLightLevel();
            if (isfinite(lux) && lux >= 0.0f && lux <= 120000.0f) {
                emitReading("illuminance_lux", lux, "lux");
            }
        }

        // 3. HW-103 Rain Sensor: Raw ADC reading
        int rainRaw = analogRead(PIN_RAIN_ADC);
        if (rainRaw >= 0 && rainRaw <= 4095) {
            emitReading("rain_raw", static_cast<float>(rainRaw), "adc");
        }

        // 4. Water-Level Sensor: Raw ADC reading
        int waterRaw = analogRead(PIN_WATER_LEVEL_ADC);
        if (waterRaw >= 0 && waterRaw <= 4095) {
            emitReading("water_level_raw", static_cast<float>(waterRaw), "adc");
        }

        // Flush serial buffer
        Serial.flush();
    }
}
