#!/bin/bash
# Set up the NBA E-Paper Display. Safe to run more than once.
#   ./install.sh             packages, SPI, config
#   ./install.sh --autostart also run it every minute, replacing the old display's cron job
set -e
cd "$(dirname "$(readlink -f "$0")")"
HERE=$PWD

echo "== Installing packages"
sudo apt-get update
sudo apt-get install -y python3-cairosvg python3-requests python3-pil \
    python3-spidev python3-gpiozero python3-lgpio fonts-noto-core

echo "== Turning on SPI (how the Pi talks to the screen)"
sudo raspi-config nonint do_spi 0
sudo usermod -aG spi,gpio "$USER"

if [[ ! -f config.env ]]; then
    (umask 077; cp config.env.sample config.env)
    echo "== Created config.env. Put your OpenWeatherMap key in it."
fi
chmod +x run.sh

if [[ "$1" == "--autostart" ]]; then
    echo "== Setting up the every-minute cron job"
    old=$(crontab -l 2>/dev/null || true)
    if [[ -n "$old" ]]; then
        backup="$HOME/crontab-backup-$(date +%Y%m%d-%H%M%S).txt"
        printf '%s\n' "$old" > "$backup"
        echo "   Old crontab saved to $backup"
    fi
    {
        printf '%s\n' "$old" | grep -vF -e 'waveshare-epaper-display && bash run.sh' -e "$HERE/run.sh" || true
        echo "* * * * * \"$HERE/run.sh\" > \"$HERE/display.log\" 2>&1"
    } | crontab -
fi

ls /dev/spidev0.0 >/dev/null 2>&1 || echo "!! SPI is not active yet. Reboot with: sudo reboot"
echo "== Done. Try: ./run.sh --preview   then: ./run.sh"
