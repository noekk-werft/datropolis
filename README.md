# Datropolis

**Your folders as a neon city.** See what fills your disk, fly through it, and race the streets at the height of the light trails. [Deutsch](README.de.md)

Districts are folders. Towers are the folders and files inside. Height is size, colour is file type, and light is age: fresh things glow, things nobody touched for five years stand in the dark.

![The whole window](docs/window.jpg)

| ![City from above](docs/city.jpg) | ![Steering the paper plane](docs/plane.jpg) | ![Preview without marked folders](docs/preview.jpg) |
|---|---|---|
| City from above | Steering the paper plane | Preview without marked folders |

## Start

[Download the ZIP](https://github.com/noekk-werft/datropolis/releases/latest), unpack it, double click `Datropolis.cmd` and choose a folder. Windows 10 or 11, no installation, no account, no Internet. You can also drop a folder onto `Datropolis.cmd`.

The folder `python` holds unchanged, signed files of Python. Everything else is readable text, there is no exe of our own. Windows may still warn on the first start, because the ZIP comes from the Internet.

## What it does

- **Start right away:** the city grows while your folder is still being read, and you can already fly around in it.
- **Fly in:** click a folder. Zoom out, press Esc or use the path to go one level up. "Overview" shows the whole city again.
- **Loose files:** the district with the files that are directly in the open folder. Empty folders and all folders after the 28 biggest stand there too, and then it is called "Smaller folders and files".
- **"... more":** a district shows its 48 biggest buildings. The rest is inside this collective building, click it to fly in.
- **Flyover and Light rider:** let the city drive you around. Space stops, W and S change the speed.
- **Steer yourself:** press A or D during a ride and you fly a paper plane, folded from a file. "Autopilot" hands the controls back. Enter takes you into the building ahead, Backspace one level up, right next to where you came from.
- **Fresh, Forgotten, Space hogs:** light up what changed in the last 30 days, what nobody touched for five years, and the ten biggest buildings.
- **Open:** double click a file in the city or in the list, or show it in Explorer. The button "In Explorer" opens the folder you are in.
- **Scan again:** reads the same folder once more, so that the city is up to date.
- **Sort** the list by size or by name.
- **Cleanup list:** mark things with a right click, the M key or the box in the list. Copy the paths or save them as CSV. After the next scan, everything you deleted shows as "Already gone". "Other scan" means that it is not in the folder you scanned. The preview shows the city without them. System files such as `pagefile.sys` and the Windows folder get a warning and are left out when you copy the paths.
- **Photo and video:** save the city as PNG or MP4. Folder names never appear in them. H hides the controls.
- **Glow:** the neon shine around the lights. It switches itself off if the city stutters.
- **Search** the whole scan, also with wildcards such as `*.pdf`. Filter by file type.
- **Music:** our own piece as a loop, off until you switch it on.
- **Taskbar:** choose "Add to Start menu", then right click Datropolis in the Start menu and pin it. Pinning the open window directly may pin Edge instead.
- English and German.

Heights are compressed, so a tower twice as high is not twice as big. The list on the left has the exact numbers.

## What it does not do

- It never deletes, moves or changes your files.
- It reads names, sizes and dates, not contents.
- It sends nothing anywhere. The window talks to a small server on your own computer (127.0.0.1) that other web sites and other devices cannot use.
- It does not start programs or scripts. A double click shows those in Explorer.
- It does not download cloud files. OneDrive files that are only online count as 0 bytes.
- Links and junctions are not followed. In folders with more than 300 files, the smaller ones are grouped by type ("... smaller files"), and search does not find them one by one.

Settings, the last scan, the cleanup list and the window profile of Microsoft Edge are in `%LOCALAPPDATA%\Datropolis`. Delete that folder and the unpacked one to remove everything. If you added it, also delete the Start menu entry.

## Run or build from source

Needs Python 3.12 or newer and no packages:

```
python datropolis.py [folder]
python -m unittest discover tests
python tools\make_zip.py
```

`make_zip.py` packs the ZIP into `release` and prints its checksum. It takes the files from your installed Python (python.org, 64 bit).

## Credits

[three.js](https://threejs.org) 0.160.0 (MIT) and the font Chakra Petch (SIL Open Font License) are included, their licences are next to them. Inspired by SGI's fsn and by TreeSize. Built with the help of Claude (Anthropic).

[MIT License](LICENSE)
