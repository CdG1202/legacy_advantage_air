# Changelog

All notable changes to this project are listed here. Versions follow [semantic versioning](https://semver.org/).

## [2.0.0] - Unreleased

First public release.

### Added

- Install and update through HACS.
- Each controller appears as a device, with its entities grouped under it.
- Setup checks that the controller responds, and refuses to add the same controller twice.
- **Reconfigure**, for when a controller's IP address or password changes.
- A poll interval option (30–600 seconds, default 60).
- Diagnostics download, with the password and MAC address removed.
- Constant zones are named "<zone> (constant)" and marked with a padlock icon and a "Constant zone" attribute.
- Clear error messages when a command fails, when a zone is changed while the air conditioner is off, or when a constant zone is turned off.

### Changed

- Zone sliders move in 10% steps, matching the controller.
- A zone that's off now shows 0% rather than its saved percentage.
- Entities you haven't renamed get display names based on the device.
- Requests to the controller are sent one at a time.
- Setup retries automatically if a controller isn't responding yet, for example after a power cut.

### Fixed

- Turning a zone off from Home Assistant failed with "No success confirmation".
- Constant zones offered an off button.
- Controllers that report more zones than they have got an extra "Zone N" entity.

### Removed

- The "Zone On/Off" binary sensors. The zone fan entities show the same state.
- The `legacy_advantage_air.force_refresh` service. Use `homeassistant.update_entity` instead.
- The `test_fresh_session` service.

## [1.x]

Private versions before the first public release.

[2.0.0]: https://github.com/CdG1202/legacy_advantage_air/releases/tag/v2.0.0
