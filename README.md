# Sona Clock Chimes

Custom user chime and alarm support for Sona Talking Clock (`sona-clock`), plus the `sona-clock-chime` CLI tool for creating and installing custom chimes and alarms from local audio files or media URLs.

## Custom Sounds Directory

`sona-clock` scans `$XDG_DATA_HOME/sona-clock/sounds` (default `~/.local/share/sona-clock/sounds`) ahead of the built-in Sona sound packs.

Supported files in `~/.local/share/sona-clock/sounds/`:
- `chime_<id>.wav` (or `.ogg` / `.oga` when `spacing` is `0`)
- `alarm_<id>.ogg` (or `.oga` / `.wav`)
- `<id>.json` optional metadata:
  ```json
  {
    "name": "Display Name",
    "chime_name": "Display Name",
    "alarm_name": "Display Name",
    "spacing": 0
  }
  ```

## Usage

Install a custom chime from a media URL or local file:

```bash
sona-clock-chime \
  --id my_chime \
  --name "My Chime" \
  --input path/to/audio.wav \
  --chime-start 0 --chime-duration 8.4 \
  --activate --chime-frequency hour
```

List installed chimes and alarms:

```bash
sona-clock list-sounds
```

Test the configured hourly chime immediately:

```bash
sona-clock test
```

## Pushing to Android

Install Talking Clock for Android (`TalkingClock.apk`) and push your custom chimes, alarms, and hourly settings to a connected phone over ADB:

```bash
sona-clock-android-push
```

