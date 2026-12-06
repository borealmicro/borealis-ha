# Borealis for Home Assistant

**Borealis** is a replacement controller for Nanoleaf light panels: a small ESP32-C3 board that plugs into a panel, powered over USB-C, and runs the panels as a Matter light (Apple Home, Google Home, Alexa) with scenes, music-reactive effects and automatic brightness from an ambient light sensor. It also has a local HTTP/UDP API, used by the Borealis app and the Home Assistant integration. The first board, borealis-A1, drives Nanoleaf Aurora (Light Panels).

**This repository** is the Home Assistant integration, installable with HACS.

Home Assistant integration for [Borealis](https://github.com/borealmicro/borealis-fw) controllers for Nanoleaf light panels. It talks to the controller over your local network (no cloud) and polls it every 5 seconds.

Each controller becomes a light with:

- on/off and brightness;
- RGB colour, shown as the running scene's main colour while a scene plays;
- the controller's scenes as effects (choose **Off** to stop the scene and go back to the plain colour; the light stays on).

Names stay in step: renaming the device in Home Assistant renames the controller (so the Borealis app and Matter controllers see the new name), and renames made elsewhere show up in Home Assistant.

The integration and Matter can run side by side. Use this one for scenes, which Matter can't select.

## Installation

Requires Home Assistant 2025.3 or later.

### Marketplace (Home Assistant 2026.11 and later)

[![Open your Home Assistant instance and open this repository in the Marketplace.](https://my.home-assistant.io/badges/marketplace_repository.svg)](https://my.home-assistant.io/redirect/marketplace_repository/?owner=borealmicro&repository=borealis-ha&category=integration)

1. Select the button above, or go to **Settings → Marketplace**, select **Add from link** and enter `borealmicro/borealis-ha`.
2. Open **Borealis** and select **Install**.

Until Borealis is listed in the Marketplace catalog, adding it from a link needs a GitHub connection: the Marketplace asks you to connect GitHub the first time.

### HACS (Home Assistant before 2026.11)

1. In HACS, open the menu → **Custom repositories**, and add `https://github.com/borealmicro/borealis-ha` as an **Integration**.
2. Install **Borealis**, then restart Home Assistant.

### Manually

Download the latest [release](https://github.com/borealmicro/borealis-ha/releases/latest), copy `custom_components/borealis` into the `custom_components` folder of your Home Assistant configuration, then restart Home Assistant.

## Setup

Controllers on the same network are discovered automatically (mDNS `_borealis._tcp`): accept the notification under **Settings → Devices & services**. To add one by hand, choose **Add integration → Borealis** and enter its IP address or hostname.

A controller that gets a new IP address is found again by its device ID; nothing needs changing.

[![Open your Home Assistant instance and start setting up Borealis.](https://my.home-assistant.io/badges/config_flow_start.svg)](https://my.home-assistant.io/redirect/config_flow_start/?domain=borealis)

## Notes

- The controller's local API has no authentication. Anything on your network can control it.
- API reference: [borealis-fw/docs/http-api.md](https://github.com/borealmicro/borealis-fw/blob/main/docs/http-api.md).

## Borealis repositories

| Repository | What it holds |
|---|---|
| [borealis-fw](https://github.com/borealmicro/borealis-fw) | Controller firmware (ESP-IDF, esp-matter) and the API reference |
| [borealis-hw](https://github.com/borealmicro/borealis-hw) | Hardware: KiCad schematics, PCBs and production files |
| **borealis-ha** (this one) | Home Assistant integration (HACS) |
| borealis-mobile | The Borealis app for iOS and Android (private) |

## License

MIT. See [LICENSE](LICENSE).

Boreal Micro is not affiliated with or endorsed by Nanoleaf. Borealis is an independent aftermarket product; Nanoleaf product names are used only to describe compatibility.
