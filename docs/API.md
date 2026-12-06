# MyAir3 (iZS10.3) local API

These are notes on the local web API of Advantage Air MyAir3 controllers running iZS10.3 firmware, worked out from observed traffic and testing. Advantage Air hasn't published any of this, so treat it as a best guess. Corrections are welcome.

## Basics

- **Transport:** plain HTTP on port 80. The server identifies itself as `Contiki/2.4`, a small embedded web server.
- **Requests:** every call is a `GET` with its parameters in the query string, for example `http://192.168.1.50/getZoneData?zone=2`.
- **Responses:** XML wrapped in an `<iZS10.3>` root element. Every response includes:
  - `<request>`: the endpoint that was called
  - `<mac>`: the controller's MAC address, without separators
  - `<authenticated>`: `1` if the client is logged in, otherwise `0`
  - `<ack>`: `1` if a command was accepted, `0` if it was rejected or the request failed. Read requests only include it on failure.
- **One request at a time:** the server handles requests one at a time and is easily overwhelmed. Send requests one after another, not in parallel.

## Authentication

```
GET /login?password=password
```

```xml
<iZS10.3><request>login</request><mac>0004a38fXXXX</mac><authenticated>1</authenticated></iZS10.3>
```

The factory password is `password`. After logging in, the client's later requests return data. Until then, every request returns `<authenticated>0</authenticated>` and no data. The session expires after roughly ten minutes without a login, so clients should log in again whenever a response says `<authenticated>0</authenticated>`.

## Reading state

### `getSystemData`

No parameters. Includes at least:

| Field | Meaning |
| --- | --- |
| `airconOnOff` | `1` on, `0` off |
| `mode` | `1` cool, `2` heat, `3` fan only |
| `fanSpeed` | `1` low, `2` medium, `3` high |
| `centralActualTemp` | Temperature measured at the controller, °C |
| `centralDesiredTemp` | Target temperature, °C |
| `numberOfZones` | Number of zones. Some controllers report more than they have, so check each zone's response. |
| `zsConstantZone1`–`zsConstantZone3` | Zone numbers of constant zones (zones that are always open), or `0` if unused |

### `getZoneData?zone=N`

Returns the zone inside a `<zoneN>` element:

```xml
<zone3>
  <name>OFFICE</name>
  <setting>1</setting>
  <userPercentSetting>60</userPercentSetting>
  <maxDamper>100</maxDamper>
  <minDamper>0</minDamper>
  <userPercentAvail>1</userPercentAvail>
  <actualTemp>0.0</actualTemp>
  <desiredTemp>24.0</desiredTemp>
  <RFstrength>0</RFstrength>
  <hasLowBatt>0</hasLowBatt>
  <hasMotorError>0</hasMotorError>
  <hasClimateControl>0</hasClimateControl>
</zone3>
```

| Field | Meaning |
| --- | --- |
| `name` | Zone name as set in the MyAir app |
| `setting` | `1` open, `0` closed |
| `userPercentSetting` | How far the damper opens, 10–100 in steps of 10. Kept while the zone is closed and used next time it opens. |
| `actualTemp`, `desiredTemp`, `hasClimateControl` | Per-zone temperature control. `0.0` and `0` on systems without zone sensors. |

A zone number that doesn't exist returns `<ack>0</ack>` and no zone element.

## Changing settings

### `setSystemData`

Takes any of the `getSystemData` fields above as parameters, for example:

```
GET /setSystemData?airconOnOff=1&mode=1
GET /setSystemData?fanSpeed=3
GET /setSystemData?centralDesiredTemp=22
```

Returns `<ack>1</ack>` on success.

### `setZoneData`

```
GET /setZoneData?zone=N&zoneSetting=1&userPercentSetting=60    open zone N at 60%
GET /setZoneData?zone=N&zoneSetting=0                          close zone N
```

Two quirks that are easy to get wrong:

1. **The write parameter is `zoneSetting`,** even though `getZoneData` reports it as `setting`. A request using `setting=` is ignored.
2. **Closing a zone must not include `userPercentSetting`.** If it does, the controller rejects the request with `<ack>0</ack>`. The zone keeps its last percentage for the next time it opens.

## Known but unused endpoints

The MyAir app also uses these. Their parameters and responses haven't been worked out.

| Endpoint | Purpose |
| --- | --- |
| `getScheduleData`, `setScheduleData` | Schedules (`schedule=N`) |
| `getZoneTimerData`, `setZoneTimerData` | Zone on/off timers |
| `getClockData`, `setClockData` | The controller's clock |
| `changeName` | Rename the system or a zone |

No endpoint has been found for restarting the controller.

## Trying it out

With `curl`, using a cookie file to keep the session:

```bash
curl -c /tmp/myair.txt "http://192.168.1.50/login?password=password"
curl -b /tmp/myair.txt "http://192.168.1.50/getSystemData"
curl -b /tmp/myair.txt "http://192.168.1.50/getZoneData?zone=1"
```
