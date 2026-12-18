# Connect the robot to the host

Use the [wiring and assembly guide](README.md) to bring up the ESP32-S3 on the bench. Prepare the laptop for the [local pipeline](../INSTALLATION.md) or configure an [online profile](../CONFIGURATION.md). Both USB and LAN voice sessions play replies through the chosen laptop output in this version. Use `--output-device INDEX` to select it. Check the MAX98357A and board speaker separately using the [test tone](audio.md#max98357a-amplifier-and-speaker).

## USB voice input

Upload the full firmware and close the serial monitor. Start the agent with the board's serial port. This example uses Gemini for response generation. Omit the profile flag for the default Ollama pipeline.

```powershell
.\.venv\Scripts\python.exe -X utf8 -m backend.main --serial-input COM6 --profile gemini
```

Replace `COM6` with the ESP32-S3 port. See [USB voice and display integration](audio.md#usb-voice-and-display-integration) for flashing, microphone diagnostics and echo checks. USB voice input takes priority over LAN microphone streaming while the USB session is active.

## LAN voice input

Connect the laptop and ESP32 to the same trusted Wi-Fi network or phone hotspot. The host defaults to loopback on port `8765`. The command below binds all IPv4 interfaces so the robot can connect over Wi-Fi and the laptop controls can still use loopback. Enter the laptop's actual LAN address in device setup. For example, a laptop at `192.168.1.25` uses the robot endpoint `ws://192.168.1.25:8765/ws/robot`.

```powershell
.\.venv\Scripts\python.exe -X utf8 -m backend.main --robot --robot-bind 0.0.0.0
```

Add `--profile elevenlabs-realtime` for the ElevenLabs Realtime path. The ESP32 streams microphone audio to the host, which starts a Realtime session with its own short-lived credential. The host plays replies on the laptop and sends face states to the device.

The host accepts one compatible robot at a time. The device introduces itself with the RDP 1.0 `system.hello` event. Control traffic is JSON and microphone audio is binary 16 kHz mono signed 16-bit little-endian PCM. [Pinned RDP specification](https://github.com/mthri/saba-ai/blob/23ad89e712f3c533008fea263471289db25e5c61/PROTOCOL.md) · [Device transport diagram](../ARCHITECTURE.md#robot-device-transport)

## Network setup

On first boot without saved settings, the board starts a temporary password-protected Wi-Fi network. Join it from a phone using the details shown on the display. Open the displayed address, enter the Wi-Fi credentials and the laptop address and port, then select **Connect and save**. The device saves settings after Wi-Fi association even if the host is offline. A failed attempt keeps the previous settings and leaves the setup page available.

Tap **SETUP** on the calibrated face screen or hold the TTP223 to reopen setup. Hold the TTP223 again or start a USB voice session to exit setup. Use the same page to update the saved laptop address. Direct credential entry on the touchscreen and shortcuts on extra TTP223 sensors are tracked as [later evaluations](../TASKS.md#after-the-first-physical-release).

## Host controls

With a compatible robot connected, run the following in a second terminal on the laptop host.

```powershell
.\.venv\Scripts\python.exe -X utf8 -m backend.robot_controls status
.\.venv\Scripts\python.exe -X utf8 -m backend.robot_controls volume 0.5
.\.venv\Scripts\python.exe -X utf8 -m backend.robot_controls restart
```

Status reports device memory, Wi-Fi signal, microphone level and audio buffer metrics. Volume changes the laptop output for the connected robot session. Restart reboots the ESP32. [Transport tests](../TESTING.md#deterministic-host-tests)

## Voice interaction and recovery

Use these behaviors as bench acceptance checks for the standard pipeline. See [physical release tasks](../TASKS.md#physical-robot-integration) for the full criteria.

- Enable the microphone and verify that the idle device streams audio for wake detection. A wake phrase alone or a start tap should show the listening face and play “Beepo!”. Include a question after the wake phrase to submit it in the same utterance.
- Tap the calibrated state label or TTP223 while listening to reset the 30-second window. During processing or playback, a start tap should cancel the current response and reopen listening.
- Turn off the microphone on the touchscreen. Capture and transmission should stop, an active reply should finish, and mute should persist across restart. A start tap while muted should show “Microphone off”. See the [touch calibration steps](display-and-touch.md#touchscreen-controller).
- Disconnect the host during a response. The board should clear queued playback, show connection status on a tap and attempt to reconnect. On a recoverable processing error, check the device's short error message and the ready beep with the microphone enabled. Fixed display messages are in English.
