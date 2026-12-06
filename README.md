# Legacy Advantage Air

A Home Assistant integration for older **Advantage Air MyAir3** air conditioning controllers, the ones running **iZS10.3** firmware. The official [Advantage Air integration](https://www.home-assistant.io/integrations/advantage_air/) only supports newer controllers (MyAir4, MyPlace, e-zone) and can't talk to these.

It works entirely on your local network. No cloud account or subscription is needed.

> This project isn't affiliated with or endorsed by Advantage Air. It talks to the controller's local web interface, which isn't officially documented. See [docs/API.md](docs/API.md) for what's known about it.

![Example dashboard](docs/images/dashboard.png)

## Is my controller supported?

Probably, if all of these are true:

- It's an Advantage Air MyAir3 system, controlled by the older MyAir app.
- Opening `http://<controller IP>/getSystemData` in a browser returns XML that starts with `<iZS10.3>`.

It has been tested with three iZS10.3 controllers, with 3 and 4 zones. If yours reports a different version in that XML, it may still work. Please [open an issue](https://github.com/CdG1202/legacy_advantage_air/issues) either way so this list can be updated.

## What you get

Each controller becomes a device in Home Assistant with:

| Entity | What it does |
| --- | --- |
| **Climate** | Turn the system on or off; set the mode (cool, heat, fan only), the fan speed (low, medium, high) and the target temperature (16–32 °C). Shows the temperature measured at the controller. |
| **Fan, one per zone** | Turn a zone on or off, and set how far its damper is open, from 10% to 100% in 10% steps. Constant zones can't be turned off, matching the controller. |

**Constant zones** are zones the installer set to stay open, so the system always has somewhere to send air. They're named with "(constant)" on the end, for example "Lounge Area (constant)", and have a padlock icon and a **Constant zone: Yes** attribute. They can't be turned off, only adjusted. If you rename one, consider keeping "(constant)" in the name so it stays obvious. Dashboard cards still draw an on/off switch for them; using it gives the error "does not support action fan.turn_off". In your own dashboards, set constant zones to open their details on tap rather than toggle.

A zone shows as **on** only when both the zone is open and the air conditioner is running. Changing a zone while the air conditioner is off is refused with an error, and a zone opened from Home Assistant comes back at the percentage it last had.

## Installation

### HACS (recommended)

1. In Home Assistant, open **HACS**.
2. Open the menu (three dots, top right) and choose **Custom repositories**.
3. Add `https://github.com/CdG1202/legacy_advantage_air` with the type **Integration**.
4. Search for **Legacy Advantage Air**, open it and select **Download**.
5. Restart Home Assistant.

HACS will tell you when a new version is available.

### Manual

1. Download the latest release from the [releases page](https://github.com/CdG1202/legacy_advantage_air/releases).
2. Copy the `custom_components/legacy_advantage_air` folder into your Home Assistant `config/custom_components/` folder.
3. Restart Home Assistant.

## Setup

1. Give each controller a fixed IP address in your router (a DHCP reservation), so it doesn't change.
2. In Home Assistant, go to **Settings → Devices & services → Add integration** and search for **Legacy Advantage Air**.
3. Enter the controller's IP address. The port is almost always `80`, and the password is the controller's local password, which is `password` unless it has been changed.
4. Repeat for each controller.

### Options

Select **Configure** on the integration to change the **poll interval**: how often Home Assistant reads the controller. The default is 60 seconds, and it can be set from 30 to 600 seconds.

Changes you make from Home Assistant show straight away. The poll interval only affects how quickly changes made elsewhere, in the MyAir app or on the wall panel, appear in Home Assistant. Polling more often puts more load on the controller (see [Known issues](#known-issues)).

If a controller's IP address changes, use **Reconfigure** on its entry to update it without losing your entities.

## Example dashboard

[examples/dashboard.yaml](examples/dashboard.yaml) has the dashboard shown at the top of this page. It uses only built-in cards: a thermostat card for the system and a tile for each zone. To use it, create a new dashboard, open it, choose **Edit → ⋮ → Raw configuration editor**, replace everything with the file's contents, and change the entity IDs to yours.

## Apple Home

The entities work with Apple Home through Home Assistant's built-in [HomeKit Bridge](https://www.home-assistant.io/integrations/homekit/) integration:

1. Go to **Settings → Devices & services → Add integration → HomeKit Bridge**.
2. Choose the **climate** and **fan** domains, or include just this integration's entities.
3. Scan the pairing code from Home Assistant's notifications in the Home app.

The air conditioner appears as a thermostat, and each zone appears as a fan you can turn on and off and set with its speed slider. Constant zones still show an on/off switch in the Home app, but turning one off won't work.

## Not implemented

The controller can do some things this integration doesn't (yet):

- **Schedules, zone timers and the controller's clock.** The controller has endpoints for these, but they aren't used. Home Assistant automations can do the same job.
- **Renaming zones.** Zone names come from the controller. Rename them in the MyAir app, or rename the entities in Home Assistant.
- **Per-zone temperatures.** The controllers tested report no zone temperature sensors, so no zone sensors are created.
- **Other modes.** Only cool, heat and fan only are supported. There's no dry or auto mode.
- **Remote or cloud access.** The integration only works on your local network.
- **Instant updates.** The controller can't notify Home Assistant of changes, so changes made in the MyAir app or on the wall panel appear at the next poll.
- **Recovering a frozen controller.** See below.

Contributions are welcome. See [docs/API.md](docs/API.md) for the endpoints that are known but unused.

## Known issues

- **The controller's web server can freeze.** After running for days or weeks, an iZS10.3 controller can stop answering web requests while still responding to ping. The MyAir app and Home Assistant both lose contact, and the only fix is to power cycle the controller. There's no remote restart command. This is a firmware problem, but the integration keeps its request rate low (one request at a time, polling once a minute by default) to avoid making it worse.
- **Slow start after a power cut.** If Home Assistant starts before the controllers are back, the integration retries automatically until they respond.

## Troubleshooting

- **"Couldn't reach the controller" during setup.** Check that `http://<controller IP>/getSystemData` opens in a browser on the same network. If it doesn't, the controller may have frozen (see above) or the IP address may be wrong.
- **Entities are unavailable.** Same check as above. The integration recovers by itself once the controller responds again.
- **Something else.** Download the diagnostics (**Settings → Devices & services → Legacy Advantage Air → ⋮ → Download diagnostics**) and attach them to a [new issue](https://github.com/CdG1202/legacy_advantage_air/issues/new/choose). The password and MAC address are removed automatically.

For more detail in the log, add this to `configuration.yaml`:

```yaml
logger:
  logs:
    custom_components.legacy_advantage_air: debug
```

## Upgrading from version 1.x

Version 2.0.0 keeps your existing entities, entity IDs, dashboards, automations and HomeKit accessories. Two things change:

- The separate "Zone On/Off" binary sensors are removed. The zone's fan entity already shows the same on/off state.
- The `legacy_advantage_air.force_refresh` service is removed. Use **homeassistant.update_entity** on any of the integration's entities instead.

Entities you haven't renamed get new display names based on the device, such as "Advantage Air 192.168.1.50 Office".

See [CHANGELOG.md](CHANGELOG.md) for the full list of changes.

## Licence

[MIT](LICENSE)
