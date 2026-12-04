# Verifying the package (Windows)

## Screenshots with headless Edge

The in-app browser can't open file:// pages, and starting a local web server may be refused. Headless
Edge renders local files directly, and the viewer works from file:// because it uses plain scripts.

PowerShell:

```powershell
$edge = "C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe"
if (-not (Test-Path $edge)) { $edge = "C:\Program Files\Microsoft\Edge\Application\msedge.exe" }
$out = "<scratchpad>\shot.png"
Start-Process -FilePath $edge -Wait -ArgumentList "--headless=new","--use-angle=swiftshader",
  "--enable-unsafe-swiftshader","--window-size=1400,850","--virtual-time-budget=8000",
  "--screenshot=`"$out`"","`"file:///C:/path/to/Project/assembly/index.html?view=box&xray=1`""
```

- For the SVG diagram, drop the swiftshader flags and use a window the size of the viewBox.
- Then Read the PNG to look at it.
- Viewer URL options: `view=front|angle|side|<part id>`, `explode=0..100`, `xray=1`, `existing=0`,
  `labels=0`, `select=<part id>`. Check at least: default view, pulled apart, a close-up of the
  electronics box with x-ray, and a close-up of whatever part does the main job.
- Wiring steps page (no breadboard): `index.html?doc=steps&step=N`; breadboard: `?doc=breadboard&step=N`.
- Location page (campus map): `index.html?doc=location&campus=angle|top|street|pin`. Check the pin
  sits on the right spot. Add `&seethrough=0` to see JUMP's measured roof solid.
- A model made from a CAD file (step-model-data.js) can be several MB: use
  `--virtual-time-budget=20000`, and check it stands upright and isn't mirrored.
- Screenshots can't test hover with a real mouse; say so in the report.
- Several screenshots in a row: start each Edge with its own `--user-data-dir` (a new scratch folder),
  through PowerShell `Start-Process -Wait`. Run back to back from Git Bash, only the first file was written.

## Arduino projects

The Arduino IDE ships arduino-cli at
`C:\Program Files\Arduino IDE\resources\app\lib\backend\resources\arduino-cli.exe`. It shares the
IDE's config, so libraries installed with it show up in the IDE.

```bash
arduino-cli board list
arduino-cli compile --fqbn arduino:avr:nano:cpu=atmega328 <sketch-folder>
arduino-cli upload -p COM3 --fqbn arduino:avr:nano:cpu=atmega328 <sketch-folder>
```

- Clone Nanos show as "Unknown". If upload says "not in sync", try the other bootloader
  (`cpu=atmega328old`).
- Installing a library downloads it: ask the user first.
- Close the IDE's Serial Monitor/Plotter before uploading or reading the port. To read serial output,
  use PowerShell's `System.IO.Ports.SerialPort` for a fixed number of seconds.
