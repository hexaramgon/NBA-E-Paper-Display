# NBA E-Paper Display

<img width="3021" height="3021" alt="IMG_0683" src="https://github.com/user-attachments/assets/66f9e393-6dde-4716-a90f-7da2bd396135" />


A Raspberry Pi and a Waveshare 7.5" e-paper screen showing the time, date, weather and up to four of today's NBA games. It redraws every minute. When there are more than four games, it picks four at random each time so they all get shown.

## What you need

- Raspberry Pi with Raspberry Pi OS **Bookworm** (built on a Pi 3 Model B, 64-bit)
- Waveshare 7.5" **V2 black and white** e-paper panel (800x480) and its driver HAT
- Wi-Fi or Ethernet
- A free API key from https://openweathermap.org/api (NBA scores need no key)

## Setup

### 1. Connect the screen

Turn the Pi off, press the HAT onto the 40 GPIO pins, and connect the panel's ribbon cable to the HAT. If you use loose wires instead:

| Screen | Pi GPIO (BCM) | Physical pin |
|--------|---------------|--------------|
| VCC    | 3.3V          | 1            |
| GND    | GND           | 6            |
| DIN    | 10 (MOSI)     | 19           |
| CLK    | 11 (SCLK)     | 23           |
| CS     | 8 (CE0)       | 24           |
| DC     | 25            | 22           |
| RST    | 17            | 11           |
| BUSY   | 24            | 18           |
| PWR    | 18            | 12           |

### 2. Install

Copy this folder to the Pi, open a terminal in it, and run:

    bash install.sh

This installs the packages, turns on SPI and creates `config.env`. If it says SPI is not active yet, run `sudo reboot`.

### 3. Add your settings

    nano config.env

Set your OpenWeatherMap key and city.

### 4. Test it

    ./run.sh --preview    # only makes screen.png, so you can check the picture
    ./run.sh              # updates the real screen

### 5. Make it run by itself

    ./install.sh --autostart

This adds a cron job that runs every minute, including after a reboot. It replaces the old `waveshare-epaper-display` job if there is one, and saves your old crontab in your home folder first.

To stop it, run `crontab -e` and delete the line containing `run.sh`.

## About the driver

This was the fiddly part the first time. Now:

- **SPI must be on.** It is how the Pi talks to the screen. `install.sh` does it; by hand it is `sudo raspi-config` > Interface Options > SPI > Yes, then reboot. Check with `ls /dev/spidev0.0`.
- **The Waveshare driver is already here**, in `waveshare_epd/`. No need to download the big `e-Paper` repository.
- **Don't use `sudo pip3 install spidev`.** Bookworm blocks it. `install.sh` gets everything through `apt`.

## If something goes wrong

Look at `display.log` first; it holds the most recent run.

| Problem | Fix |
|---------|-----|
| Screen never changes | Check `crontab -l` has the `run.sh` line, then run `./run.sh` and read the error |
| `No such file or directory` from spidev | SPI is off. See above, then reboot |
| `GPIO busy` | Something else is using the screen, such as the old display's cron job |
| `The e-paper screen is not responding` | Turn the Pi off, reseat the HAT and both ends of the ribbon cable, and use a proper 5V 2.5A power supply. |
| Lightning bolt or "Undervoltage detected" | The power supply or cable is too weak. Use the official Pi one |
| Garbled or blank picture | Loose ribbon cable, or a different panel model |
| "Weather unavailable" | Check the key and city in `config.env`. New keys can take a while to activate |
| "Scores unavailable" | No internet, or ESPN changed its feed. The feed is public but unofficial |

Waveshare advises leaving at least 3 minutes between refreshes to make the panel last longer. Every minute keeps the clock right. To slow it down, run `crontab -e` and change the first `*` to `*/3`.

## What's in here

| File | What it does |
|------|--------------|
| `display.py` | Gets the weather and scores, draws the picture, sends it to the screen |
| `template.svg` | The layout |
| `icons/` | Weather icons |
| `waveshare_epd/` | Screen driver |
| `run.sh` | Runs one update |
| `install.sh` | Setup |
| `config.env` | Your settings and API key. Git ignores it so it never gets uploaded |
| `config.env.sample` | Blank settings that `install.sh` copies |

Layout and icons are based on https://github.com/mendhak/waveshare-epaper-display. The driver is from https://github.com/waveshareteam/e-Paper.
