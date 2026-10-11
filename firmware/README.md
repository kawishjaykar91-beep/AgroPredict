# ESP32 Firmware — Agricultural Intelligence Platform

The plug-and-play Arduino sketch for the ESP32 microcontroller lives in [`firmware/greenhouse_esp32/`](greenhouse_esp32/).

---

## 1. Hardware Architecture & Pin Mapping

Target Board: **ESP32 DevKit V1 (30-pin / 36-pin)**

| Sensor / Module | Measurement | Pin / Interface | Payload Key | Unit |
| :--- | :--- | :--- | :--- | :--- |
| **BMP280** | Temperature | I²C (SDA=GPIO 21, SCL=GPIO 22) | `air_temperature_c` | `C` |
| **BMP280** | Pressure | I²C (SDA=GPIO 21, SCL=GPIO 22) | `pressure_hpa` | `hPa` |
| **BH1750** | Light Intensity | I²C (SDA=GPIO 21, SCL=GPIO 22) | `illuminance_lux` | `lux` |
| **HW-103** | Rain Detection | Analog ADC1 (GPIO 35) | `rain_detected` | `binary` (0/1) |
| **Water Level**| Water Tank Depth | Analog ADC1 (GPIO 32) | `water_level_pct` | `%` (0–100) |
| **Capacitive Soil** | Soil Moisture | Analog ADC1 (GPIO 34) | *Skipped while faulty* | *Simulated in backend* |
| **BOOT Button** | Config Portal Trigger | GPIO 0 (Hold 3s) | Setup AP trigger | — |

> **Note on Soil Moisture**: The physical capacitive soil moisture sensor on this hardware is currently faulty. The firmware deliberately skips transmitting uncalibrated readings so the backend simulator feed maintains continuous, validated moisture metrics.

---

## 2. Plug-and-Play Provisioning (No Source Code Edits)

The firmware integrates **WiFiManager** and **ESP32 NVS (Preferences)** for persistent, zero-recompile network and backend configuration.

### How Provisioning Works:
1. **First Boot / Wi-Fi Unavailable**:
   - The ESP32 automatically starts a secure WPA2 Wi-Fi Access Point:
     - **SSID**: `AgriIntel-<MAC>` (e.g. `AgriIntel-A1B2`)
     - **WPA2 Password**: Cryptographically random 12-character device-specific key generated from ESP32 hardware TRNG (`esp_random()`) and persisted in NVS.
     - **Password Retrieval**: Never exposed in ordinary serial logs. To view it, the owner must either:
       - Hold the physical **BOOT** button (GPIO 0) for 3 seconds, or
       - Type `setup-key` in the USB Serial terminal (115 200 baud).
     - **IP**: `192.168.4.1`
2. **Captive Portal**:
   - Connect your phone or laptop to `AgriIntel-<MAC>` using the WPA2 password. A captive portal popup will appear (or navigate to `http://192.168.4.1` in your browser).
   - Click **Configure WiFi**.
   - Select your local 2.4 GHz Wi-Fi SSID and enter the Wi-Fi password.
   - Enter your configuration parameters:
     - **Backend URL**: e.g. `https://agricultural-intelligence-backend.onrender.com` (or local LAN `http://192.168.1.50:8000`)
     - **Device API Key**: Your personal Device Key copied from your logged-in dashboard (rendered as a password input; sent as `X-API-Key`)
     - **Sensor ID**: e.g. `esp32-greenhouse-01`
   - Click **Save**. SoftAP shuts down automatically once connected.
3. **Persistent Flash Storage (NVS)**:
   - Credentials and settings are saved to non-volatile flash memory using `Preferences.h`.
   - The ESP32 reboots, connects to your Wi-Fi, and begins streaming live sensor readings.
4. **On-Demand Configuration Mode**:
   - To change Wi-Fi networks or point to a new backend URL at any time:
     - **Option A**: Hold down the **BOOT** button (GPIO 0) on the ESP32 for **3 seconds**.
     - **Option B**: Type `c` or `config` in the USB Serial Monitor (115 200 baud).
     - **Option C (Factory Reset)**: Type `reset` in the Serial Monitor to wipe saved Wi-Fi and NVS settings.

---

## 3. HTTPS & TLS Security

- **Strict Certificate Verification**: The firmware supports both `http://` (local testing) and `https://` (Render/production).
- **Certificate Verification**: When connecting over `https://`, the firmware uses `esp_crt_bundle_attach` from the ESP-IDF root CA bundle (which validates Let's Encrypt, Google Trust Services, Cloudflare, DigiCert, etc.).
- **Security Policy**: The firmware **never** calls `setInsecure()`, guaranteeing encrypted, authenticated transmission.
- **Authentication**: When `API_KEY` is provided, requests include the `X-API-Key` header, validated by the backend with timing-safe constant-time comparisons (`hmac.compare_digest`).

---

## 4. Required Arduino Libraries

Before flashing, install these libraries in the Arduino IDE (**Tools** → **Manage Libraries...**):

1. **WiFiManager** by tzapu (version ≥ 2.0.16)
2. **ArduinoJson** by Benoît Blanchon (version ≥ 7.0)
3. **Adafruit BMP280 Library** by Adafruit
4. **Adafruit Unified Sensor** by Adafruit
5. **BH1750** by Christopher Laws
6. **ESP32 Core** by Espressif Systems (version ≥ 2.0.10 or 3.0+)

---

## 5. First-Time Flashing Step-by-Step

### Using Arduino IDE 2.x:
1. Connect your ESP32 DevKit V1 to your computer via micro-USB.
2. In Arduino IDE:
   - Select **Tools** → **Board** → **esp32** → **ESP32 Dev Module**.
   - Select **Tools** → **Port** → your ESP32's COM port (e.g. `COM3` on Windows).
   - Set **Upload Speed**: `921600`.
   - Set **Flash Frequency**: `80MHz`.
3. Open [`firmware/greenhouse_esp32/greenhouse_esp32.ino`](greenhouse_esp32/greenhouse_esp32.ino).
4. Click **Upload** (`Ctrl + U`).
   *(If your board does not auto-reset into bootloader, hold down the `BOOT` button when `Connecting......` appears in the terminal until uploading begins).*
5. Open the **Serial Monitor** at **115 200 baud**.
6. Connect to `AgriIntel-Setup` Wi-Fi on your phone and complete the captive portal setup!

---

## 6. Serial Commands Quick Reference

| Command | Action |
| :--- | :--- |
| `status` | Prints Wi-Fi connection, IP, RSSI, target backend URL, and sensor ID. |
| `c` or `config` | Launches the `AgriIntel-Setup` captive portal for network reconfiguration. |
| `reset` | Wipes saved NVS configuration and Wi-Fi credentials, then restarts. |
