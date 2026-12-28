# Datropolis

**Deine Ordner als Neonstadt.** Sieh, was deine Platte füllt, flieg hindurch oder ras auf Höhe der Lichtspuren durch die Straßen. [English](README.md)

Viertel sind Ordner, Türme sind die Ordner und Dateien darin. Die Höhe zeigt die Größe, die Farbe den Dateityp und das Licht das Alter: Frisches leuchtet, seit fünf Jahren Unberührtes steht im Dunkeln.

![Das ganze Fenster](docs/window.jpg)

| ![Stadt von oben](docs/city.jpg) | ![Selbst lenken im Papierflieger](docs/plane.jpg) | ![Vorschau ohne vorgemerkte Ordner](docs/preview.jpg) |
|---|---|---|
| Stadt von oben | Selbst lenken im Papierflieger | Vorschau ohne vorgemerkte Ordner |

## Starten

[ZIP herunterladen](https://github.com/noekk-werft/datropolis/releases/latest), entpacken, `Datropolis.cmd` doppelklicken und einen Ordner wählen. Windows 10 oder 11, ohne Installation, Konto oder Internet. Du kannst auch einen Ordner auf `Datropolis.cmd` ziehen.

Im Ordner `python` liegen unveränderte, signierte Dateien von Python. Alles andere ist lesbarer Text, eine eigene Exe gibt es nicht. Beim ersten Start warnt Windows vielleicht trotzdem, weil die ZIP aus dem Internet kommt.

## Was es kann

- **Sofort loslegen:** Die Stadt wächst, während noch eingelesen wird, und du kannst schon darin herumfliegen.
- **Hineinfliegen:** Ordner anklicken. Herauszoomen, Esc oder der Pfad führen eine Ebene höher. „Übersicht“ zeigt wieder die ganze Stadt.
- **Lose Dateien:** So heißt das Viertel mit den Dateien, die direkt im geöffneten Ordner liegen. Leere Ordner und alle Ordner nach den 28 größten stehen auch dort, dann heißt es „Kleinere Ordner und Dateien“.
- **„… weitere“:** Ein Viertel zeigt seine 48 größten Gebäude. Der Rest steckt in diesem Sammelgebäude, ein Klick fliegt hinein.
- **Rundflug und Lichtrenner:** Die Stadt fährt dich herum. Leertaste hält an, W und S ändern das Tempo.
- **Selbst lenken:** Drück während der Fahrt A oder D, dann fliegst du einen Papierflieger, gefaltet aus einer Datei. „Autopilot“ gibt das Steuer wieder ab. Enter bringt dich in das Gebäude vor dir, die Rücktaste eine Ebene höher, direkt neben das, aus dem du kommst.
- **Frisch, Vergessen, Speicherfresser:** beleuchtet, was sich in den letzten 30 Tagen geändert hat, was seit fünf Jahren keiner angefasst hat, und die zehn größten Gebäude.
- **Öffnen:** Doppelklick auf eine Datei in der Stadt oder in der Liste, oder im Explorer zeigen. Der Knopf „Im Explorer“ öffnet den Ordner, in dem du gerade bist.
- **Neu einlesen:** liest denselben Ordner noch einmal, damit die Stadt wieder stimmt.
- **Sortieren:** Liste nach Größe oder nach Name.
- **Merkliste:** per Rechtsklick, Taste M oder Kästchen vormerken. Pfade kopieren oder als CSV speichern. Was du gelöscht hast, steht nach dem nächsten Einlesen als „Schon weg“ da. „Anderer Scan“ heißt, dass es nicht im eingelesenen Ordner liegt. Die Vorschau zeigt die Stadt ohne die vorgemerkten Sachen. Bei Systemdateien wie `pagefile.sys` und dem Windows-Ordner warnt die Liste, und beim Kopieren der Pfade bleiben sie außen vor.
- **Foto und Video:** Stadt als PNG oder MP4 speichern. Ordnernamen kommen darin nie vor. H blendet die Bedienung aus.
- **Leuchten:** der Neonschein um die Lichter. Ruckelt es, schaltet er sich selbst ab.
- **Suche** im ganzen Bestand, auch mit Platzhaltern wie `*.pdf`. Filter nach Dateityp.
- **Musik:** ein eigenes Stück als Schleife, aus, bis du sie einschaltest.
- **Taskleiste:** „Ins Startmenü“ wählen, dann Datropolis im Startmenü mit der rechten Maustaste anheften. Heftest du das offene Fenster direkt an, landet dort vielleicht Edge.
- Deutsch und Englisch.

Die Höhen sind gestaucht: Ein doppelt so hoher Turm ist nicht doppelt so groß. Genaue Zahlen stehen in der Liste links.

## Was es nicht tut

- Es löscht, verschiebt und ändert keine deiner Dateien.
- Es liest Namen, Größen und Daten, keine Inhalte.
- Es sendet nichts. Das Fenster spricht mit einem kleinen Server auf deinem Rechner (127.0.0.1), den andere Webseiten und Geräte nicht nutzen können.
- Es startet keine Programme oder Skripte. Ein Doppelklick zeigt sie im Explorer.
- Es lädt keine Cloud-Dateien herunter. OneDrive-Dateien, die nur online liegen, zählen mit 0 Byte.
- Verknüpfungen und Junctions werden nicht verfolgt. In Ordnern mit mehr als 300 Dateien sind die kleineren je Dateityp zusammengefasst („… kleinere Dateien“), die Suche findet sie nicht einzeln.

Einstellungen, letzter Scan, Merkliste und das Fensterprofil von Microsoft Edge liegen in `%LOCALAPPDATA%\Datropolis`. Diesen und den entpackten Ordner löschen, dann ist alles weg. Falls angelegt, auch den Eintrag im Startmenü löschen.

## Aus dem Quelltext starten oder bauen

Braucht Python ab 3.12, keine Zusatzpakete:

```
python datropolis.py [Ordner]
python -m unittest discover tests
python tools\make_zip.py
```

`make_zip.py` packt die ZIP nach `release` und nennt ihre Prüfsumme. Die Dateien nimmt es aus dem installierten Python (python.org, 64 Bit).

## Dank

[three.js](https://threejs.org) 0.160.0 (MIT) und die Schrift Chakra Petch (SIL Open Font License) sind enthalten, die Lizenzen liegen daneben. Vorbilder waren fsn von SGI und TreeSize. Gebaut mit Hilfe von Claude (Anthropic).

[MIT-Lizenz](LICENSE)
