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
- **Choose a folder:** open drives and folders in the side panel. The scan only starts when you click "Build city". The Windows dialog is there too, for example for network paths.
- **Fly in:** click a folder. The mouse wheel takes you to the point under the mouse. Zoom out, press Esc or use the path to go one level up. "Overview" shows the whole city again.
- **Loose files:** the district with the files that are directly in the open folder. Empty folders and all folders after the 28 biggest stand there too, and then it is called "Smaller folders and files".
- **"... more":** a district shows its 48 biggest buildings, the settings allow 24 to 200. The rest is inside this collective building, click it to fly in.
- **Flyover and Light rider:** let the city drive you around. Space stops, W and S change the speed.
- **Steer yourself:** press A or D during a ride and you fly a paper plane, folded from a file, or a tube mail capsule if you choose that in the settings. On a touch screen the button "Steer yourself" starts it, the left and right half of the picture steer. "Autopilot" hands the controls back. Enter takes you into the building ahead, Backspace one level up, right next to where you came from.
- **Fresh, Forgotten, Space hogs:** light up what changed in the last 30 days, what nobody touched for five years, and the ten biggest buildings.
- **Open:** double click a file in the city or in the list, or show it in Explorer. The button "In Explorer" opens the folder you are in.
- **Scan again:** reads the same folder once more, so that the city is up to date.
- **Sort** the list by size or by name.
- **Cleanup list:** mark things with a short right click, the M key or the box in the list. A right click on the street, the ground or the sign of a district marks the whole folder. Copy the paths or save them as CSV. After the next scan, everything you deleted shows as "Already gone". "Other scan" means that it is not in the folder you scanned. The preview shows the city without them. System files such as `pagefile.sys` and the Windows folder get a warning and are left out when you copy the paths.
- **Into the Recycle Bin:** off until you allow it in the settings. Then the cleanup list has a button "Recycle Bin ...". It measures everything again, lists what would go with its size and asks. Nothing is ever deleted for good: on network drives and USB sticks, when the Recycle Bin is switched off or when something does not fit into it any more, Datropolis refuses and says why. The same goes for things Windows needs and for files that are in the cloud only. The space is free once you empty the Recycle Bin.
- **Photo and video:** save the city as PNG or MP4, with music and driving sound if they are on. Folder names never appear in them. H hides the controls.
- **Glow:** the neon shine around the lights. It switches itself off if the city stutters.
- **Search** the whole scan, also with wildcards such as `*.pdf`. Beams of light rise from the matches in the city, and from a whole district if its folder is the match. Running programs are found too: "edge" finds `msedge`, and a click flies to its figure. Filter by file type.
- **ELION:** Windows in person, a figure of light on a citadel behind the city. The light in the tower shows how much memory is in use, the heartbeat follows the processor. The chalice and the spire beside him show the network: a beam comes in when your computer receives data, another goes out when it sends, brighter with more traffic. Only amounts are counted, never contents or destinations. A click shows the real numbers of your computer. They go nowhere.
- **ELION as city adviser:** if he notices something, his sign shows the number of hints: a drive that is almost full, a program that keeps the processor busy for at least a minute, folders that have grown a lot, or much to tidy up. Click ELION to see them, click a hint to get to the place. Nothing opens by itself.
- **Folder watch:** go into a folder, click "Folder watch" and set a limit, for example 60 GB. ELION checks it after every scan and tells you once when the folder is over it. A click takes you there. As long as it stays over the limit it is among his hints. A click on ELION shows all watches.
- **Harbour:** in front of the city every drive and USB stick is a ship at the quay, loaded as full as the drive is. Orange cargo means that less than 10 % is free. The ship of the drive your city lies on is white and stands in a beam of light. Click "Harbour" to fly there, click a ship to scan its drive. Plug in a stick and a ship sails in, pull it out and it leaves. Datropolis asks network drives only once per start and after a scan, so that they can sleep. Until one answers, its ship lies there dark. Can be switched off in the settings.
- **People:** every figure of light is a program that is running right now, the 20 biggest by memory. They walk on the pavements to another district or to ELION. A narrow bridge of light carries them over the street and fades behind them. A figure appears when a program starts and dissolves into light when it ends. The prism floating between the shoulder blades shines brighter the more processor time the program needs. Its colours and bands come from the name, so every program keeps its own light. A click shows name, memory, processor load and since when it runs, and as far as Windows tells, the size and place of the program file with a button for Explorer. The camera follows the figure you clicked. Drag to look around it, move the city or press WASD to let it go. Datropolis only looks, it never ends or changes a program, and the names go nowhere, not into photos and videos either.
- **Which files a program works with:** when a file in the scanned folder is created or changed, Datropolis asks Windows which program has it open. The figure of that program then hurries to the district of the file, and a click says which file it was and when. This catches downloads and longer work, for example. Programs that save in an instant or only read stay unknown, their figures just stroll, and the card says so. Contents are not read for this. While the city is visible, Windows may refuse to rename the folder above it or to eject its drive.
- **Who brings what:** when a new file arrives in the scanned folder, its tower appears at once and shines for about 12 seconds, with a beam and a sign such as "msedge: file.zip". Everyone else turns pale meanwhile. If Windows does not tell which program it was, the sign says "New". A download keeps its program when it gets its final name. This works while the window is visible and people are switched on. Folders where something arrives all the time, such as AppData and the Recycle Bin, are left out. A new scan makes the tower permanent.
- **City life or Analysis:** in the settings. Analysis leaves out people, airship, fog, animals, tube mail, light trails and glow and spares the graphics card. Back in city life your own choices apply again.
- **Signs:** only the six biggest districts carry their name at first, the others show it when you come closer, under the mouse or as a search match. The settings also offer all or none.
- **Settings:** a colour for every file type or a whole colour world, one of them for colour blind people, the number of people (0 to 50, 0 switches them off) and whether ELION and the towers are shown. Everything takes effect at once and is kept.
- **Growth:** after the second scan of the same folder this button shows what is new, what has grown and what is no longer there, compared with the scan before. Cranes stand where a district grew most, and what is gone stands there once more as an outline and sinks into the ground.
- **Helpers:** five figures and vehicles that only show up when they have something to report. The button "Helpers" has the same lists without any figure, also in Analysis. The figures can be switched off in the settings.
- **District tram:** go into a folder you need often and make it a stop. A click on a stop takes you there, "Ride along" drives you through the streets. A stop in another scan is scanned when you click it.
- **Scan master:** appears when something could not be read. Her log says what and why. Such a folder stands there as a dashed outline and is called "not checked", because its size is unknown and it need not be empty.
- **Register pilot:** appears when there are file extensions that the older scan did not have. A click searches for them.
- **Edge mapper:** waits at the biggest collective building. Click the car, or choose a building under "Helpers", and it goes round once. The ground plan folds open section by section, one for each of the twelve biggest entries.
- **Chronicle ferry:** Datropolis keeps the last six scans of every folder (24 altogether) as small packed files on your computer. "Compare scans" lets you choose one, and the ferry crosses between that day and today. These are names, sizes and dates, not versions of your files, so nothing can be restored from them.
- **Time travel:** a slider lets the city grow by the date of the last change. It only shows what still exists today, so it is no real look into the past.
- **Suggestions:** in the cleanup list. Old installers, caches and archives that are already unpacked, chosen by name and date only, so please check each one.
- **Duplicates:** in the cleanup list. Finds files from 1 MB on with the same content and links their buildings with arcs of light. Nothing is compared before you click "Compare contents", and cloud and system files are left out. If all copies are marked, the list warns you. From three copies on, "All places" shows in which folders they lie and which folder they have in common.
- **Alleys:** if a folder has no subfolders, alleys divide its only district into blocks from 12 buildings on, so you can drive through there too.
- **Cloud and free space:** files that are in the cloud only stand there as an outline with their true size. If you scan a whole drive, a sign in front of the city shows how much space is still free.
- **What else lives here:** a digger stands at everything on the cleanup list, pigeons land on what changed last, dust mice gather at buildings nobody touched for five years, and the night watchman shines at the biggest space hogs. The light trails prefer districts in which a lot changed within a week. Tube mail between the biggest districts is only for the looks. Pigeons, mice, watchman, tubes and outlines can be switched off in the settings.
- **Airship:** circles above the city and shows how big the scanned folder is and how many files it has.
- **Fog:** lies over districts in which nothing has changed for two years, thickest from five years on.
- **Scan again every day:** switch it on in the settings. When Datropolis is open on a new day and nobody has touched it for a minute, it scans the folder again.
- **Music and driving sound:** our own piece, more than three minutes long, and a hum that rises with the speed. Both are off until you switch them on.
- **Manual:** the button at the bottom of the side panel opens it, with pictures and all keys.
- **Taskbar:** choose "Add to Start menu", then right click Datropolis in the Start menu and pin it. Pinning the open window directly may pin Edge instead.
- English and German.

Heights are compressed, so a tower twice as high is not twice as big. The list on the left has the exact numbers.

## What it does not do

- It never moves or changes your files. It deletes only if you switch that on, only what is on your cleanup list, only after you confirm, and only into the Recycle Bin.
- It reads names, sizes and dates. It only reads contents for "Duplicates", and only when you click "Compare contents". They stay on your computer.
- It sends nothing anywhere. The window talks to a small server on your own computer (127.0.0.1) that other web sites and other devices cannot use.
- It does not start programs or scripts. A double click shows those in Explorer.
- It does not download cloud files. OneDrive files that are only online count as 0 bytes.
- Links and junctions are not followed. In folders with more than 300 files, the smaller ones are grouped by type ("... smaller files"). The search still finds each one.

Settings, the last scans, the cleanup list and the window profile of Microsoft Edge are in `%LOCALAPPDATA%\Datropolis`. Delete that folder and the unpacked one to remove everything. If you added it, also delete the Start menu entry.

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
