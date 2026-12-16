# ESP32 USB Serial Firmware — Agricultural Intelligence Platform

The plug-and-play Arduino sketch for the ESP32 microcontroller lives in [`firmware/greenhouse_esp32/greenhouse_esp32.ino`](greenhouse_esp32/greenhouse_esp32.ino).

This firmware replaces Wi-Fi and HTTP telemetry with a direct, reliable **USB serial connection** between the ESP32 DevKit V1 and the laptop running the Agricultural Intelligence Platform backend.

---

## 1. Hardware Architecture & Pin Mapping

Target Board: **ESP32 DevKit V1 (30-pin / 36-pin)**

| Sensor / Module | Measurement | Pin / Interface | Payload Type Key | Unit |
| :--- | :--- | :--- | :--- | :--- |
| **BMP280** | Temperature | I²C (SDA=GPIO 21, SCL=GPIO 22) | `air_temperature_c` | `C` |
| **BMP280** | Pressure | I²C (SDA=GPIO 21, SCL=GPIO 22) | `pressure_hpa` | `hPa` |
| **BH1750** | Light Intensity | I²C (SDA=GPIO 21, SCL=GPIO 22) | `illuminance_lux` | `lux` |
| **HW-103** | Rain Detection | Analog ADC1 (GPIO 35) | `rain_raw` | `adc` (0–4095) |
| **Water Level**| Water Tank Depth | Analog ADC1 (GPIO 32) | `water_level_raw` | `adc` (0–4095) |
| **Capacitive Soil** | Soil Moisture | Analog ADC1 (GPIO 34) | *Skipped while faulty* | *Simulated in backend* |

> **Note on Soil Moisture**: The physical capacitive soil moisture sensor on this hardware is faulty. The firmware deliberately skips transmitting uncalibrated readings so the backend simulator feed maintains continuous, validated moisture metrics.
>
> **Note on Raw ADC**: Rain and water-level readings are reported as authentic raw ADC integer values (`adc`) without uncalibrated millimetre or percentage conversions.

---

## 2. Telemetry Protocol (115 200 Baud)

- **Transport**: USB Serial over the ESP32 DevKit V1 on-board CP210x / CH340 bridge.
- **Baud Rate**: `115200` baud (8 data bits, no parity, 1 stop bit).
- **Format**: Newline-delimited JSON (NDJSON) — exactly one JSON object per line terminated by `\n`.
- **Diagnostic Safety**: Non-telemetry boot messages begin with `[DIAG]` so the backend serial bridge safely ignores them without JSON parse errors.

### Example Telemetry Frame:
```json
{"sensor_id":"esp32-greenhouse-01","type":"air_temperature_c","value":25.40,"unit":"C","source":"esp32"}
{"sensor_id":"esp32-greenhouse-01","type":"pressure_hpa","value":1012.35,"unit":"hPa","source":"esp32"}
{"sensor_id":"esp32-greenhouse-01","type":"illuminance_lux","value":480.00,"unit":"lux","source":"esp32"}
{"sensor_id":"esp32-greenhouse-01","type":"rain_raw","value":3450.00,"unit":"adc","source":"esp32"}
{"sensor_id":"esp32-greenhouse-01","type":"water_level_raw","value":1240.00,"unit":"adc","source":"esp32"}
```

---

## 3. Required Arduino Libraries

Before flashing, install these libraries in the Arduino IDE (**Tools** → **Manage Libraries...**):

1. **ArduinoJson** by Benoît Blanchon (version ≥ 6.20 or ≥ 7.0)
2. **Adafruit BMP280 Library** by Adafruit
3. **Adafruit Unified Sensor** by Adafruit
4. **BH1750** by Christopher Laws
5. **ESP32 Core** by Espressif Systems (version 3.x or 2.x)

*(Wi-Fi, WiFiManager, and HTTPClient libraries are **no longer required** for USB operation).*

---

## 4. Flashing Step-by-Step (Arduino IDE)

### Using Arduino IDE 2.x:
1. Connect your ESP32 DevKit V1 to your laptop using a micro-USB cable.
2. In Arduino IDE:
   - Select **Tools** → **Board** → **esp32** → **DOIT ESP32 DEVKIT V1** (or **ESP32 Dev Module**).
   - Select **Tools** → **Port** → your ESP32's COM port (e.g. `COM9` on Windows).
   - Set **Upload Speed**: `921600` (or `115200`).
   - Set **Flash Frequency**: `80MHz`.
3. Open [`firmware/greenhouse_esp32/greenhouse_esp32.ino`](greenhouse_esp32/greenhouse_esp32.ino).
4. Click **Upload** (`Ctrl + U`).
   *(If your board does not auto-reset into bootloader, hold down the physical `BOOT` button on the ESP32 when `Connecting......` appears until uploading starts).*
5. **CRITICAL STEP**: **Close the Arduino IDE Serial Monitor**.
   On Windows, a serial COM port can only be opened by **one program at a time**. If Arduino Serial Monitor is left open, the backend cannot access the port and will report `USB Port Busy`.

---

## 5. Identifying the Correct Windows COM Port

To verify your ESP32's COM port:
- **Using PowerShell**:
  ```powershell
  Get-CimInstance -ClassName Win32_SerialPort | Select-Object DeviceID, Name, Description
  ```
  Look for `Silicon Labs CP210x USB to UART Bridge (COMx)` or `USB-SERIAL CH340 (COMx)`.
- **Using Device Manager**:
  Open `devmgmt.msc` → Expand **Ports (COM & LPT)** → note the COM port number (e.g. `COM9`).

---

## 6. Backend Configuration

The Python backend connects to the USB serial stream automatically. Configuration can be customized via `.env` or system environment variables:

| Variable | Default | Description |
| :--- | :--- | :--- |
| `SERIAL_ENABLED` | `true` | Enable or disable USB serial ingestion worker |
| `SERIAL_PORT` | `COM9` | Target serial port on Windows (e.g. `COM9`, `COM3`, or `/dev/ttyUSB0` on Linux) |
| `SERIAL_BAUD_RATE` | `115200` | Baud rate matching the ESP32 firmware |
| `SERIAL_STATION_OWNER_USERNAME` | `operator` | Station owner account for hardware readings (preserves multi-user isolation) |
| `SERIAL_STATION_OWNER_ID` | `None` | Optional explicit user ID for station owner |

---

## 7. Troubleshooting

- **`USB Port Busy`**:
  Another application is holding the COM port open. Close the Arduino IDE Serial Monitor, PuTTY, or any other serial terminal.
- **`USB Disconnected`**:
  Check that the micro-USB cable is securely connected and provides data (some cheap cables are charge-only). Reconnect the cable; the backend automatically re-polls and resumes streaming within 2 seconds without requiring an application restart.
- **`Stale Data` on Dashboard**:
  If the ESP32 is unplugged or powered down, existing dashboard tiles will age naturally and transition to an amber `Stale Data` badge after 15 minutes.

---

## 8. Rollback to Wi-Fi Telemetry

If you ever wish to revert to the original Wi-Fi / SoftAP captive portal architecture:
1. The original Wi-Fi sketch is preserved in [`firmware/greenhouse_esp32/greenhouse_esp32_wifi_legacy.ino.bak`](greenhouse_esp32/greenhouse_esp32_wifi_legacy.ino.bak).
2. Copy `greenhouse_esp32_wifi_legacy.ino.bak` back to `greenhouse_esp32.ino`.
3. Set `SERIAL_ENABLED=false` in `.env`.
4. Upload the sketch to the ESP32 in Arduino IDE.
