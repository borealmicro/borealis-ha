# Borealis for Home Assistant

Home Assistant integration for [Borealis](https://github.com/borealmicro/borealis-fw) controllers for Nanoleaf light panels. It talks to the controller over your local network (no cloud) and polls it every 5 seconds.

Each controller becomes a light with:

- on/off and brightness;
- RGB colour, shown as the running scene's main colour while a scene plays;
- the controller's scenes as effects (choose **None** to go back to the plain colour).

Names stay in step: renaming the device in Home Assistant renames the controller (so the Borealis app and Matter controllers see the new name), and renames made elsewhere show up in Home Assistant.

The integration and Matter can run side by side. Use this one for scenes, which Matter can't select.

## Installation

### HACS

1. In HACS, open the menu → **Custom repositories**, and add `https://github.com/borealmicro/borealis-ha` as an **Integration**.
2. Install **Borealis**, then restart Home Assistant.

### Manually

Copy `custom_components/borealis` into the `custom_components` folder of your Home Assistant configuration, then restart Home Assistant.

## Setup

Controllers on the same network are discovered automatically (mDNS `_borealis._tcp`): accept the notification under **Settings → Devices & services**. To add one by hand, choose **Add integration → Borealis** and enter its IP address or hostname.

A controller that gets a new IP address is found again by its device ID; nothing needs changing.

Requires Home Assistant 2024.8 or later.

## Notes

- The controller's local API has no authentication. Anything on your network can control it.
- API reference: [borealis-fw/docs/http-api.md](https://github.com/borealmicro/borealis-fw/blob/main/docs/http-api.md).

## License

MIT. See [LICENSE](LICENSE).
