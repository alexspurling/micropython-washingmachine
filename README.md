### Steps to deploy the project to an ESP32 S3 on Windows

1. Install [uv](https://docs.astral.sh/uv/)
2. Install the project dependencies (creates `.venv` with esptool etc.)
   ```
   uv sync
   ```
3. Download the MicroPython firmware `.bin` from https://micropython.org/download/ESP32_GENERIC_S3/
   (use the plain `.bin` — not `.uf2`, `.app-bin`, `.elf` or `.map`)
4. Find the serial port (e.g. `COM3`) and flash your device with esptool
   ```
   uv run esptool --chip esp32s3 --port COM3 erase-flash
   uv run esptool --chip esp32s3 --port COM3 write-flash 0 ESP32_GENERIC_S3-20260824-v1.29.0.bin
   ```
5. Set `serial_device` in `push.py` to your port (e.g. `COM3`), then push the code to the board (press the reset button if necessary to put the board into its initial boot mode):
   ```
   uv run python push.py
   ```
6. To view the serial output, use PuTTY and connect to the serial port (e.g. COM5) at 115200 baud

### Steps to deploy the project to an ESP32 S3 on Linux / Mac

1. Install [uv](https://docs.astral.sh/uv/)
2. Install the project dependencies (creates `.venv` with esptool etc.)
   ```
   uv sync
   ```
3. Download the MicroPython firmware `.bin` from https://micropython.org/download/ESP32_GENERIC_S3/
   (use the plain `.bin` — not `.uf2`, `.app-bin`, `.elf` or `.map`)
4. Find the device name (could be `/dev/tty.SLAB_USBtoUART`, `/dev/tty.usbserial-01613E00`, `/dev/ttyACM0` or something similar)
5. Flash your device and install the firmware with esptool
   ```
   uv run esptool --chip esp32s3 --port /dev/ttyACM0 erase-flash
   uv run esptool --chip esp32s3 --port /dev/ttyACM0 write-flash 0 ESP32_GENERIC_S3-20260824-v1.29.0.bin
   ```
6. Set `serial_device` in `push.py` to your port, then push the code to the board (press the reset button if necessary to put the board into its initial boot mode):
   ```
   uv run python push.py
   ```
7. To view files run
   ```bash
   uv run python pyboard.py -f ls
   ```
8. To monitor the serial output, simply run:
   ```bash
   uv run python pyboard.py
   ```
   To follow printed output continuously:
   ```bash
   uv run python pyboard.py --follow
   ```
   Or, use picocom / pyserial-miniterm:
```bash
  picocom /dev/ttyACM0 -b115200
  (if the board is awake, just press return to get to the REPL)
  (to reset to the board, press ctrl-d)
  (to quit, press ctrl-a ctrl-x)
```
```bash
  uv run pyserial-miniterm /dev/ttyACM0 115200
```

### Configuration

Secrets live in `src/secrets.py` (gitignored). It must define:

- `WIFI_SSID` and `WIFI_PASSWORD`
- `NTFY_TOPIC` — ntfy topic for wash-done notifications (published to `https://ntfy.sh/<topic>`)
- `HA_URL` and `HA_TOKEN` — optional Home Assistant reporting. Both must be set, otherwise the board skips HA discovery and reporting (and does not connect to Wi-Fi for it). Home Assistant is auto-discovered via mDNS at runtime; `HA_URL` is only used as a fallback.

### Steps to set up IntelliJ IDEA

1. Install the Micropython plugin
2. Open the project. This will create a new Java project
3. Go to Project Structure
4. Choose the Python SDK as the project SDK (select the project's `.venv` interpreter created by `uv sync`)
5. Go to Modules. You will see an existing "java" module
6. Remove this module
7. Click "+". Choose "Import module"
8. Choose the main project folder
9. When asked, select the Python SDK
10. Click Next > Next > Finish
11. Go to Facets
12. Click Add > Micropython Support
13. Select ESP8266 from the drop down
14. Untick "autodetect path" and enter the path to your device (e.g. `/dev/tty.usbserial-01613E00`)
15. Close the Project Structure dialog
