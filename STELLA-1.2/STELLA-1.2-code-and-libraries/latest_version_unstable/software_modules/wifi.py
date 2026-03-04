"""
Connect to wifi.
Exports socket_pool(), connected()

You must setup the file CIRCUITPY/settings.toml:
    CIRCUITPY_WIFI_SSID="Your WiFi SSID Here"
    CIRCUITPY_WIFI_PASSWORD="Your WiFi Password Here"

# Usage

## Test as standalone: 

    copy this to CIRCUITPY/code.py

## Use from another device/ module

    try:
        import devices.wifi as inet_lan
    except ImportError as e:
        if not str(e).endswith("'devices.wifi'"):
            raise e
        pass

    if not inet_lan:
        try ethernet...

    if not inet_lan:
        # "noop" this module if it requires an internet connection
        # or disable stuff that needs internet
    else:
        internet hardware is available, connection may not be up yet
        if inet_lan.connected()
            internet is connected
            enable stuff that can use it
        
NB: the wifi connection seems to be cached across at least reloads,
so, you may get a wifi connection with previous settings.toml at boot,
before code.py can run.
But, this code will re-connect with the new settings.toml, so you can change
the wifi ssid.

"""

DEBUG=False # verbosity

# Detect required hardware (and other resources)

# can't do wifi if no ssid/password
import os,sys
ssid = os.getenv("CIRCUITPY_WIFI_SSID", None)
password = os.getenv("CIRCUITPY_WIFI_PASSWORD", None)

# Password can be None for some ssid's (distinct from the empty string ""!)
if ssid==None:
    print("❌ No wifi: no settings.toml `CIRCUITPY_WIFI_SSID` (and maybe CIRCUITPY_WIFI_PASSWORD)")
    # GC us
    def connected():
        return False
    def loop():
        pass

else:

    # need wifi library
    try:
        import wifi
    except ImportError as e:
        if not str(e).endswith("'devices.wifi'"):
            raise e
        # The module isn't there
        # this module usually means "built-in" wifi
        # fixme: another `devices` module for external wifi
        wifi = None

    if wifi==None:
        print("❌ No wifi: no `wifi` (built-in) python module")
        # GC us
        def connected():
            return False
        def loop():
            pass

    # (actual connection is a dynamic issue)
    else:
        import socketpool

        inet = wifi.radio # for non-socket services, e.g. mdns

        # Hardware (and "resources") detected!
        print("wifi supported")

        from software_modules import every
        Every = every.Every

        def socket_pool():
            return socketpool.SocketPool(wifi.radio)

        # try not to be too intrusive when we retry the wifi connection
        # FIXME: check if async can help avoid blocking here?
        connect_retry = Every(30) # and immediately
        first_time = True

        def is_connected():
            return wifi.radio.connected if wifi else False

        def ipv4_address():
            return wifi.radio.ipv4_address

        def connected():
            global first_time

            # NB: the wifi connection seems to be cached across at least reloads
            # so, before code.py, the device will try to connect to wifi
            # we force a re-connection with the current settings.toml (first_time==True)
            # fixme: does that cause anything if the ssid/pass is the same?

            if first_time or (not wifi.radio.connected and connect_retry()):
                try:
                    try:
                        # Connect to the Wi-Fi network
                        wifi.radio.connect(ssid, password)
                        print(f"✅ Wifi {ssid} : {wifi.radio.ipv4_address}")
                        return True

                    except OSError as e:
                        if 'No network with that ssid' in str(e):
                            if first_time or DEBUG:
                                print(f"❌ no wifi w/ssid {ssid}")
                        else:
                            raise e
                finally:
                    first_time = False
            else:
                return wifi.radio.connected

        # no initialize(), connect at loop() or on demand

        readvertise = Every(60) # << mDNS TTL. and advertise immediately
        def loop():
            connected() # side-effect is to connect/re-connect

if __name__ == "__main__":
    print("Standalone test")
    DEBUG=True
    # no initialize()
    if 'socket_pool': # proxy for "if devices.wifi"
        while True:
            loop()
    else:
        print("Exit, no wifi")

