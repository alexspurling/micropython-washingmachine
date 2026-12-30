import time
import machine
from machine import Pin
from micropython import const
import esp32
from lis3dh import Lis3dh
import ntfy
import network
import secrets
import json
import neopixel
import battery
import homeassistant


RGB_LED_PIN = const(48)
LED_PIN = const(34)
INT_PIN = const(17)
BATTERY_EN_PIN = 14
BATTERY_PIN = 10
DELAY_BEFORE_NOTIFICATION = 35  # 35 mins
DAILY_SLEEP_MS = 24 * 60 * 60 * 1000  # 24 hours
WIFI_CONNECT_ATTEMPTS = 60  # give up connecting to WiFi after around 30s

# LED colours for each wake state: (R, G, B, brightness)
COLOUR_RESET = (0, 64, 0, 1)         # reset / code-push window
COLOUR_VIBRATION = (0, 0, 255, 1)       # woke due to accelerometer interrupt
COLOUR_NOTIFICATION = (64, 0, 64, 1)    # woke due to notification timer
COLOUR_DAILY_REPORT = (255, 0, 0, 1)    # woke due to daily battery-report timer

# Flag file that lives on the board's flash filesystem.
# Written before a 35-min notification sleep; checked on timer wake to
# distinguish "notification due" from "daily battery report".
PENDING_NOTIFICATION_FILE = 'pending_notification'


def _pending_notification_set():
    try:
        with open(PENDING_NOTIFICATION_FILE, 'r') as f:
            return True
    except OSError:
        return False


def _pending_notification_write():
    with open(PENDING_NOTIFICATION_FILE, 'w') as f:
        f.write('1')


def _pending_notification_clear():
    try:
        import uos
        uos.remove(PENDING_NOTIFICATION_FILE)
    except OSError:
        pass


class WashingMachine:

    def __init__(self):
        self.led = Pin(LED_PIN, mode=Pin.OUT)
        self.pixel = neopixel.NeoPixel(Pin(RGB_LED_PIN), 1)
        self.colour = None
        self.lis3dh = Lis3dh()
        self.settings_file = 'settings.json'

    def set_colour(self, colour):
        self.colour = colour
        self.show_colour()

    def show_colour(self):
        self.led.on()
        self.pixel[0] = self.colour
        self.pixel.write()

    def turn_off_led(self):
        self.led.off()
        self.pixel[0] = (0, 0, 0, 0)
        self.pixel.write()

    def flash_colour(self):
        self.show_colour()
        time.sleep(0.05)
        self.turn_off_led()
        time.sleep(0.45)

    def do_connect(self):
        wlan = network.WLAN(network.STA_IF)
        wlan.active(True)
        if not wlan.isconnected():
            print(f'Connecting to {secrets.WIFI_SSID}')
            wlan.connect(secrets.WIFI_SSID, secrets.WIFI_PASSWORD)
            loop = 0
            while not wlan.isconnected():
                if loop >= WIFI_CONNECT_ATTEMPTS:
                    print('Failed to connect to WiFi, giving up')
                    return False
                self.flash_colour()
                print(f'Connecting... {loop}')
                loop += 1
        self.show_colour()
        print('network config:', wlan.ifconfig())
        return True

    def load_settings(self):
        try:
            with open(self.settings_file, 'r') as f:
                settings = json.load(f)
        except Exception:
            settings = {}

        if settings:
            sensitivity = settings['sensitivity']
            duration = settings['duration']
            print(f'Setting sensitivity to {sensitivity}, duration to {duration}')
            self.lis3dh.set_sensitivity(sensitivity)
            self.lis3dh.set_duration(duration)

    def print_accel(self):
        self.lis3dh.get_accel()

    def send_notification(self, pct, voltage):
        if not self.do_connect():
            print('Skipping notification: WiFi not connected')
            return
        print('Sending notification...')
        result = ntfy.send_message(f'Washing done. Please hang your clothes to dry now. (battery {pct:.2f}%)')
        print(result)

    def report_battery_to_ha(self, pct, voltage):
        if not homeassistant.is_configured():
            print('Home Assistant not configured (HA_URL and HA_TOKEN must both be set)')
            return
        if not self.do_connect():
            print('Skipping battery report: WiFi not connected')
            return
        print('Reporting battery to Home Assistant...')
        try:
            homeassistant.report_battery(pct, voltage)
        except Exception as e:
            print('Failed to report battery to HA:', e)

    def report_wash_event_to_ha(self):
        if not homeassistant.is_configured():
            print('Home Assistant not configured (HA_URL and HA_TOKEN must both be set)')
            return
        if not self.do_connect():
            print('Skipping wash event report: WiFi not connected')
            return
        print('Reporting wash event to Home Assistant...')
        try:
            homeassistant.report_wash_event()
        except Exception as e:
            print('Failed to report wash event to HA:', e)

    def sleep_before_notification(self):
        self.sleep(DELAY_BEFORE_NOTIFICATION * 60 * 1000)

    def wait_for_next_wake(self):
        wake1 = Pin(INT_PIN, mode=Pin.IN)
        esp32.wake_on_ext0(pin=wake1, level=esp32.WAKEUP_ANY_HIGH)
        self.sleep(DAILY_SLEEP_MS)  # Max 24h — pin interrupt wakes sooner

    def sleep(self, time=None):
        self.turn_off_led()
        print('Going to sleep')
        if time is not None:
            machine.deepsleep(time)
        else:
            machine.deepsleep()

    def start(self):

        print('Device woke')

        # Acquire the battery level now but only print it later when it's more likely that the serial output
        # is being followed
        adc_value, pct, voltage = battery.get_battery_percentage()

        reason = machine.wake_reason()

        print('Got wake reason: ', reason)
        if reason == machine.TIMER_WAKE:
            if _pending_notification_set():
                # 35-min notification timer after vibration detected
                self.set_colour(COLOUR_NOTIFICATION)
                print('Woke due to notification timer')
                print('Sending notification')
                self.send_notification(pct, voltage)
                self.report_wash_event_to_ha()
                _pending_notification_clear()
            else:
                # Daily battery-report timer (24h elapsed with no vibration)
                self.set_colour(COLOUR_DAILY_REPORT)
                print('Woke due to daily timer')
        elif reason == machine.PIN_WAKE:
            self.set_colour(COLOUR_VIBRATION)
            for _ in range(3):
                self.flash_colour()
            print('Woke due to interrupt')
            _pending_notification_write()
            print('Going to deepsleep')
            self.sleep_before_notification()
        else:
            self.set_colour(COLOUR_RESET)
            print('Waiting 15 seconds for a new code push')
            # Loop required so that we can push new code
            # You need to reset (press the button) to get to this part
            for i in range(0, 15):
                print(i)
                time.sleep(1)

        print(f'Battery adc: {adc_value}, pct: {pct:.2f}%, voltage: {voltage:.2f}v')
        self.report_battery_to_ha(pct, voltage)

        print('Loading accelerometer settings before going to sleep')
        self.load_settings()

        print('Going to deepsleep')
        self.wait_for_next_wake()


def run():
    washing_machine = WashingMachine()
    washing_machine.start()
