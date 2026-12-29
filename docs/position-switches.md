# Position switches: evidence plan for upstream issue #1

Tracking: https://github.com/pccr10001/magicscoop-ha/issues/1

## What the integration already receives

At upstream bb76919, MagicScoopCoordinator._handle_message stores the
MS_CURRENT_STATUS and MS_GET_DIAGNOSE payloads separately, per device.
sensor.py maps RSSI, DC, TOF_P, ROTATE_A and ROTATE_S from diagnostics.
This is a list of mapped fields, **not** a list of all fields on the wire.
The periodic diagnostic refresh is every sixth poll, so a cached reading
can easily predate a position change.

## Collect evidence before proposing a mapping

1. In a test instance, observe existing responses only. Start with field
   names and types. Do not publish payloads, logs, topics, account data,
   device identifiers, credentials or unredacted screenshots.
2. Compare each unit separately with the app's diagnostic display during
   normal use. Record only reviewed candidate values, the response command
   and the time difference from the app observation. Do not induce a jam.
3. Require both switch states and repeated transitions. A pair of switches
   that always change together cannot be distinguished from that sample.
   If a transition was missed, record it as unknown, not as off.

| Unit | App home | App stop | Command | Candidate key/type/value | Sample offset | Result |
| --- | --- | --- | --- | --- | --- | --- |
| A | unknown | unknown | pending | pending | unknown | unverified |
| B | unknown | unknown | pending | pending | unknown | unverified |

## Draft follow-up for issue #1 (not posted)

Thanks again for sharing this integration. I traced the current diagnostic
mapping to RSSI, DC, TOF_P, ROTATE_A and ROTATE_S. I haven't yet confirmed
whether either physical position switch is reported over MQTT. Do you know
if the app's diagnostic view uses a separate command? I can compare two
units and contribute a read-only mapping once the field names and polarity
are verified.

## Proposed PR acceptance checks

- Map only verified independent switch readings. Do not infer them from
  motor current, ToF distance, operation state or configuration switches.
- Test both polarities, missing fields, unexpected values, disconnection,
  stale samples, recovery and isolation between two devices.
- Unsupported or invalid readings must not be shown as off. Include
  English, Simplified Chinese and Traditional Chinese labels.
- Keep diagnostics read-only. No new motion commands, polling changes or
  automation changes. If no verified field exists, report that limitation
  on the issue instead of adding speculative entities.
