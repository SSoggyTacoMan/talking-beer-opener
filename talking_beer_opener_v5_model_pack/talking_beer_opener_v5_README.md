# Talking Beer Opener V5

This is a from-scratch rebuild of the talking bottle opener model.

## Why V5 is different

- The full metal opener is treated as a real metal part, not plastic.
- The opener mouth is exposed through a large top window, so plastic does not block the bottle cap.
- The full metal opener handle is hidden in an upper tunnel. No cutting is needed for the first test.
- The switch body is moved to the side. Only the lever enters the trigger slot.
- Speaker and DFPlayer sit side by side in the middle, with clear space between them.
- Battery and charger are below them, each in its own separate tray.
- Screw bosses are on the perimeter, away from the main components.

## Size

- Body length: 240 mm
- Max body width: about 76.9 mm
- Back shell height: 17.0 mm
- Cover thickness: 4.0 mm
- Total closed thickness: about 21.0 mm

## Parts this layout expects

- DFPlayer Mini
- 28 mm 8 ohm speaker
- 502030 LiPo battery
- TP4056 USB-C charging module
- side/lever microswitch
- full flat metal opener from the uploaded SolidWorks screenshot

## Assembly idea

1. Put the TP4056 at the bottom with USB-C facing the bottom notch.
2. Put the LiPo above it.
3. Put the speaker left-middle and DFPlayer right-middle.
4. Put the microswitch in the right top cradle.
5. Put the full metal opener into the upper tunnel so the head lines up with the top window.
6. Close with the front cover.

## Important honesty note

The uploaded DFPlayer, speaker, switch, and TP4056 included STEP/OBJ reference files. The battery and bottle opener uploads were SolidWorks `.SLDPRT` files, so this script uses dimensioned fitted placeholders for those. The original reference files are included in the `reference_parts` folder so you can import them in Fusion 360 or SolidWorks.

Print the back shell first as a draft fit test. If the metal opener differs from the placeholder, measure overall length, head diameter, handle width, thickness, and tail-hole location, then edit the `METAL` block in the Python script.
