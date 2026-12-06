# Changelog

All notable changes to this project are listed here. Versions follow [semantic versioning](https://semver.org/).

## [0.9.1] - 2026-12-06

- Added the integration's icon, shown in Home Assistant 2026.3 and newer and in the marketplace.

## [0.9.0] - 2026-12-06

First public release. Tested on three iZS10.3 controllers, with 3 and 4 zones.

- A climate entity per controller: on/off, cool/heat/fan-only modes, fan speed and target temperature.
- A fan entity per zone: on/off, and how far the zone is open in 10% steps.
- Constant zones are named "<zone> (constant)", marked with a padlock icon and a "Constant zone" attribute, and can't be turned off.
- Each controller appears as a device, linked to the controller's status page.
- Setup checks that the controller responds, and refuses to add the same controller twice.
- **Reconfigure**, for when a controller's IP address or password changes.
- A poll interval option (30–600 seconds, default 60).
- Setup retries automatically if a controller isn't responding yet, for example after a power cut.
- Requests to the controller are sent one at a time.
- Diagnostics download, with the password and MAC address removed.
- Clear error messages when a command fails, when a zone is changed while the air conditioner is off, or when a constant zone is turned off.

### Changes from the earlier private version

Existing entities, entity IDs, dashboards, automations and HomeKit accessories carry over.

- Fixed: turning a zone off failed with "No success confirmation".
- Fixed: constant zones offered an off button.
- Fixed: controllers that report more zones than they have got an extra "Zone N" entity.
- Changed: a zone that's off now shows 0% rather than its saved percentage.
- Changed: entities you haven't renamed get display names based on the device.
- Removed: the "Zone On/Off" binary sensors. The zone fan entities show the same state.
- Removed: the `legacy_advantage_air.force_refresh` service. Use `homeassistant.update_entity` instead.
- Removed: the `test_fresh_session` service.

[0.9.1]: https://github.com/CdG1202/legacy_advantage_air/releases/tag/v0.9.1
[0.9.0]: https://github.com/CdG1202/legacy_advantage_air/releases/tag/v0.9.0
