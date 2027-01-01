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
- **Ordner wählen:** Laufwerke und Ordner in der Seitenleiste aufklappen. Eingelesen wird erst, wenn du auf „Stadt bauen“ klickst. Den Windows-Dialog gibt es dort auch, etwa für Netzwerkpfade.
- **Hineinfliegen:** Ordner anklicken. Das Mausrad bringt dich zu der Stelle unter der Maus. Herauszoomen, Esc oder der Pfad führen eine Ebene höher. „Übersicht“ zeigt wieder die ganze Stadt.
- **Lose Dateien:** So heißt das Viertel mit den Dateien, die direkt im geöffneten Ordner liegen. Leere Ordner und alle Ordner nach den 28 größten stehen auch dort, dann heißt es „Kleinere Ordner und Dateien“.
- **„… weitere“:** Ein Viertel zeigt seine 48 größten Gebäude, einstellbar von 24 bis 200. Der Rest steckt in diesem Sammelgebäude, ein Klick fliegt hinein.
- **Rundflug und Lichtrenner:** Die Stadt fährt dich herum. Leertaste hält an, W und S ändern das Tempo.
- **Selbst lenken:** Drück während der Fahrt A oder D, dann fliegst du einen Papierflieger, gefaltet aus einer Datei, oder eine Rohrpostkapsel, wenn du sie in den Einstellungen wählst. Auf einem Touch-Bildschirm startet es der Knopf „Selbst lenken“, gelenkt wird mit der linken und rechten Bildhälfte. „Autopilot“ gibt das Steuer wieder ab. Enter bringt dich in das Gebäude vor dir, die Rücktaste eine Ebene höher, direkt neben das, aus dem du kommst.
- **Frisch, Vergessen, Speicherfresser:** beleuchtet, was sich in den letzten 30 Tagen geändert hat, was seit fünf Jahren keiner angefasst hat, und die zehn größten Gebäude.
- **Öffnen:** Doppelklick auf eine Datei in der Stadt oder in der Liste, oder im Explorer zeigen. Der Knopf „Im Explorer“ öffnet den Ordner, in dem du gerade bist.
- **Neu einlesen:** liest denselben Ordner noch einmal, damit die Stadt wieder stimmt.
- **Sortieren:** Liste nach Größe oder nach Name.
- **Merkliste:** per kurzem Rechtsklick, Taste M oder Kästchen vormerken. Ein Rechtsklick auf Straße, Bodenplatte oder Schild eines Viertels merkt den ganzen Ordner vor. Pfade kopieren oder als CSV speichern. Was du gelöscht hast, steht nach dem nächsten Einlesen als „Schon weg“ da. „Anderer Scan“ heißt, dass es nicht im eingelesenen Ordner liegt. Die Vorschau zeigt die Stadt ohne die vorgemerkten Sachen. Bei Systemdateien wie `pagefile.sys` und dem Windows-Ordner warnt die Liste, und beim Kopieren der Pfade bleiben sie außen vor.
- **In den Papierkorb:** ausgeschaltet, bis du es in den Einstellungen erlaubst. Dann hat die Merkliste einen Knopf „Papierkorb ...“. Er misst alles noch einmal nach, zeigt, was mit welcher Größe wegkäme, und fragt nach. Endgültig gelöscht wird nie: Auf Netzlaufwerken und USB-Sticks, bei abgeschaltetem Papierkorb oder wenn etwas nicht mehr hineinpasst, verweigert Datropolis und sagt, warum. Dasselbe gilt für alles, was Windows braucht, und für Dateien, die nur in der Cloud liegen. Der Platz wird erst frei, wenn du den Papierkorb leerst.
- **Foto und Video:** Stadt als PNG oder MP4 speichern, mit Musik und Fahrgeräusch, wenn sie an sind. Ordnernamen kommen darin nie vor. H blendet die Bedienung aus.
- **Leuchten:** der Neonschein um die Lichter. Ruckelt es, schaltet er sich selbst ab.
- **Suche** im ganzen Bestand, auch mit Platzhaltern wie `*.pdf`. Aus den Treffern steigen in der Stadt Lichtsäulen auf, aus einem ganzen Viertel, wenn sein Ordner der Treffer ist. Auch laufende Programme lassen sich finden: „edge“ findet `msedge`, und ein Klick fliegt zur Gestalt. Filter nach Dateityp.
- **ELION:** Windows in Person, eine Lichtgestalt auf einer Zitadelle hinter der Stadt. Das Licht im Turm zeigt, wie viel Arbeitsspeicher belegt ist, der Herzschlag folgt dem Prozessor. Kelch und Nadel daneben zeigen das Netzwerk: Ein Strahl kommt herein, wenn dein Rechner Daten empfängt, einer geht hinaus, wenn er sendet, heller bei mehr Verkehr. Gezählt werden nur Mengen, keine Inhalte oder Ziele. Ein Klick zeigt die echten Zahlen deines Rechners. Gesendet werden sie nirgendwohin.
- **ELION als Stadtberater:** Fällt ihm etwas auf, steht die Zahl der Hinweise auf seinem Schild: ein fast volles Laufwerk, ein Programm, das den Prozessor mindestens eine Minute lang stark beschäftigt, deutlich gewachsene Ordner oder viel zum Aufräumen. Ein Klick auf ELION zeigt sie, ein Klick auf den Hinweis führt an die Stelle. Von selbst geht nichts auf.
- **Ordnerwache:** Geh in einen Ordner, klick auf „Ordnerwache“ und setz ein Limit, zum Beispiel 60 GB. ELION prüft es nach jedem Einlesen und meldet sich einmal, wenn der Ordner darüber liegt. Ein Klick führt hin. Solange er darüber bleibt, steht es bei den Hinweisen. Ein Klick auf ELION zeigt alle Wachen.
- **Hafen:** Vor der Stadt liegt jedes Laufwerk und jeder USB-Stick als Schiff am Kai, beladen nach Füllstand. Orange Ladung heißt, dass weniger als 10 % frei sind. Das Schiff des Laufwerks, auf dem deine Stadt liegt, ist weiß und steht in einem Lichtstrahl. Ein Klick auf „Hafen“ fliegt hin, ein Klick auf ein Schiff liest das Laufwerk ein. Steckst du einen Stick an, läuft ein Schiff ein, ziehst du ihn ab, fährt es hinaus. Netzlaufwerke fragt Datropolis nur einmal je Start und nach dem Einlesen, damit sie schlafen können. Bis eines antwortet, liegt sein Schiff dunkel da. In den Einstellungen abschaltbar.
- **Bevölkerung:** Jede Lichtgestalt ist ein Programm, das gerade läuft, die 20 größten nach Arbeitsspeicher. Sie gehen auf den Gehwegen zu einem anderen Viertel oder zu ELION. Über die Straße trägt sie eine schmale Lichtbrücke, die hinter ihnen verblasst. Startet ein Programm, erscheint eine Gestalt, endet es, löst sie sich in Licht auf. Das Prisma zwischen den Schulterblättern leuchtet heller, je mehr Prozessorzeit das Programm braucht. Farben und Streifen kommen aus dem Namen, jedes Programm behält also sein eigenes Licht. Ein Klick zeigt Name, Arbeitsspeicher, Prozessorlast und seit wann es läuft, dazu Größe und Ort der Programmdatei mit Knopf für den Explorer, soweit Windows das verrät. Die Kamera folgt der angeklickten Gestalt. Ziehen dreht um sie herum, Schieben der Stadt oder WASD lässt sie los. Datropolis schaut nur zu, beendet und ändert kein Programm, und die Namen gehen nirgendwohin, auch nicht in Fotos und Videos.
- **Welche Dateien ein Programm benutzt:** Wird im eingelesenen Ordner eine Datei angelegt oder geändert, fragt Datropolis Windows, welches Programm sie offen hat. Dessen Gestalt eilt dann zum Viertel der Datei, und ein Klick sagt, welche Datei es war und wann. Das klappt zum Beispiel bei Downloads und längerer Arbeit. Programme, die im Nu speichern oder nur lesen, bleiben unerkannt. Ihre Gestalten gehen nur spazieren, und das steht dann auch da. Inhalte werden dabei nicht gelesen. Solange die Stadt zu sehen ist, lässt Windows den übergeordneten Ordner eventuell nicht umbenennen und das Laufwerk nicht auswerfen.
- **Wer bringt gerade was:** Kommt im eingelesenen Ordner eine neue Datei an, steht ihr Turm sofort da und leuchtet etwa 12 Sekunden lang, mit Lichtstrahl und einem Schild wie „msedge: Datei.zip“. Alle anderen Gestalten werden solange blasser. Verrät Windows das Programm nicht, steht dort „Neu“. Ein Download behält sein Programm, wenn er seinen endgültigen Namen bekommt. Das klappt, solange das Fenster zu sehen ist und Bewohner eingeschaltet sind. Ordner, in denen ständig etwas ankommt, etwa AppData und der Papierkorb, bleiben außen vor. Dauerhaft steht der Turm nach dem nächsten Einlesen.
- **Stadtleben oder Analyse:** in den Einstellungen. Analyse lässt Bewohner, Zeppelin, Nebel, Tiere, Rohrpost, Lichtspuren und Leuchten weg und schont die Grafikkarte. Zurück im Stadtleben gilt wieder deine eigene Auswahl.
- **Schilder:** Ab Werk tragen nur die sechs größten Viertel ihren Namen, die übrigen zeigen ihn beim Näherkommen, unter der Maus oder als Suchtreffer. In den Einstellungen gibt es auch alle oder keine.
- **Einstellungen:** Farbe je Dateityp oder gleich eine ganze Farbwelt, eine davon für Farbfehlsichtige, Zahl der Bewohner (0 bis 50, 0 schaltet sie aus) und ob ELION mit den Türmen zu sehen ist. Alles wirkt sofort und bleibt gespeichert.
- **Wachstum:** Ab dem zweiten Einlesen desselben Ordners zeigt dieser Knopf, was neu ist, was gewachsen und was nicht mehr da ist, verglichen mit dem Einlesen davor. Kräne stehen dort, wo ein Viertel am meisten gewachsen ist, und was weg ist, steht noch einmal als Umriss da und versinkt im Boden.
- **Helfer:** fünf Figuren und Fahrzeuge, die nur auftauchen, wenn sie etwas zu melden haben. Der Knopf „Helfer“ zeigt dieselben Listen ohne Figur, auch in der Analyse. Die Figuren lassen sich in den Einstellungen abschalten.
- **Vierteltram:** Geh in einen Ordner, den du oft brauchst, und mach ihn zur Haltestelle. Ein Klick auf eine Haltestelle bringt dich hin, „Mitfahren“ fährt dich durch die Straßen. Liegt sie in einem anderen Scan, liest ein Klick ihn ein.
- **Scanmeisterin:** kommt, wenn sich etwas nicht lesen ließ. Ihr Protokoll sagt, was und warum. So ein Ordner steht als gestrichelter Umriss da und heißt „nicht geprüft“, denn seine Größe ist unbekannt und er muss nicht leer sein.
- **Registerlotse:** kommt, wenn es Dateiendungen gibt, die der ältere Scan nicht hatte. Ein Klick sucht danach.
- **Randkartierer:** wartet am größten Sammelgebäude. Klick den Wagen an oder such unter „Helfer“ ein Gebäude aus, dann fährt er eine Runde. Dabei klappt der Grundriss Abschnitt für Abschnitt auf, einer für jeden der zwölf größten Einträge.
- **Chronikfähre:** Datropolis hebt die letzten sechs Scans jedes Ordners (zusammen höchstens 24) als kleine gepackte Dateien auf deinem Rechner auf. Unter „Scans vergleichen“ suchst du einen aus, und die Fähre setzt zwischen damals und heute über. Das sind Namen, Größen und Daten, keine Dateiversionen, wiederherstellen lässt sich daraus nichts.
- **Zeitreise:** Ein Regler lässt die Stadt nach dem Datum der letzten Änderung wachsen. Er zeigt nur, was heute noch da ist, ist also kein echter Blick in die Vergangenheit.
- **Vorschläge:** in der Merkliste. Alte Installationsdateien, Zwischenspeicher und schon entpackte Archive, nur nach Name und Datum ausgesucht, bitte jeden prüfen.
- **Doppelte:** in der Merkliste. Findet Dateien ab 1 MB mit gleichem Inhalt und verbindet ihre Gebäude mit Lichtbögen. Verglichen wird erst nach einem Klick auf „Inhalte vergleichen“, Cloud- und Systemdateien bleiben außen vor. Sind alle Kopien vorgemerkt, warnt die Liste. Ab drei Kopien zeigt „Alle Fundorte“, in welchen Ordnern sie liegen und welchen Ordner sie gemeinsam haben.
- **Gassen:** Hat ein Ordner keine Unterordner, teilen Gassen sein einziges Viertel ab 12 Gebäuden in Blöcke, damit du auch dort hindurchfahren kannst.
- **Cloud und freier Platz:** Dateien, die nur in der Cloud liegen, stehen als Umriss in ihrer wahren Größe da. Liest du ein ganzes Laufwerk ein, steht vor der Stadt auf einem Schild, wie viel noch frei ist.
- **Was hier sonst noch lebt:** Vor allem, was auf der Merkliste steht, wartet ein Bagger. Tauben landen auf dem, was sich zuletzt geändert hat, Staubmäuse sammeln sich an Gebäuden, die seit fünf Jahren niemand angefasst hat, und der Nachtwächter leuchtet die größten Speicherfresser an. Die Lichtspuren fahren bevorzugt dorthin, wo sich in einer Woche viel geändert hat. Die Rohrpost zwischen den größten Vierteln ist nur Zierde. Tauben, Mäuse, Nachtwächter, Rohrpost und Umrisse lassen sich in den Einstellungen abschalten.
- **Zeppelin:** kreist über der Stadt und zeigt, wie groß der eingelesene Ordner ist und wie viele Dateien er hat.
- **Nebel:** liegt über Vierteln, in denen sich seit zwei Jahren nichts geändert hat, am dichtesten ab fünf Jahren.
- **Jeden Tag neu einlesen:** in den Einstellungen einschaltbar. Ist Datropolis an einem neuen Tag offen und hat es eine Minute lang niemand angefasst, liest es den Ordner neu ein.
- **Musik und Fahrgeräusch:** ein eigenes Stück von über drei Minuten und ein Summen, das mit dem Tempo steigt. Beides ist aus, bis du es einschaltest.
- **Handbuch:** Der Knopf unten in der Seitenleiste öffnet es, mit Bildern und allen Tasten.
- **Taskleiste:** „Ins Startmenü“ wählen, dann Datropolis im Startmenü mit der rechten Maustaste anheften. Heftest du das offene Fenster direkt an, landet dort vielleicht Edge.
- Deutsch und Englisch.

Die Höhen sind gestaucht: Ein doppelt so hoher Turm ist nicht doppelt so groß. Genaue Zahlen stehen in der Liste links.

## Was es nicht tut

- Es verschiebt und ändert keine deiner Dateien. Es löscht nur, wenn du das einschaltest, nur von deiner Merkliste, nur nach Rückfrage und nur in den Papierkorb.
- Es liest Namen, Größen und Daten. Inhalte liest es nur für „Doppelte“ und nur, wenn du auf „Inhalte vergleichen“ klickst. Sie bleiben auf deinem Rechner.
- Es sendet nichts. Das Fenster spricht mit einem kleinen Server auf deinem Rechner (127.0.0.1), den andere Webseiten und Geräte nicht nutzen können.
- Es startet keine Programme oder Skripte. Ein Doppelklick zeigt sie im Explorer.
- Es lädt keine Cloud-Dateien herunter. OneDrive-Dateien, die nur online liegen, zählen mit 0 Byte.
- Verknüpfungen und Junctions werden nicht verfolgt. In Ordnern mit mehr als 300 Dateien sind die kleineren je Dateityp zusammengefasst („… kleinere Dateien“). Die Suche findet trotzdem jede einzelne.

Einstellungen, letzte Scans, Merkliste und das Fensterprofil von Microsoft Edge liegen in `%LOCALAPPDATA%\Datropolis`. Diesen und den entpackten Ordner löschen, dann ist alles weg. Falls angelegt, auch den Eintrag im Startmenü löschen.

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
