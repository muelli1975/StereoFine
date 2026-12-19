# StereoFine 1.4

[Downloads und SHA-256](https://github.com/muelli1975/StereoFine/releases/tag/v1.4) · [English](README.md) · [Änderungen](docs/releases/1.4.md)

**Version 1.4.** Horizont und stürzende Linien mit `H` korrigieren. StereoFine behält den Ansichtszoom nach der Neujustage bei, bereitet benachbarte Vorschauen im Hintergrund vor und kann im Stapel mehrere Paare parallel analysieren. Die Belichtung lässt sich von −2 bis +2 EV einstellen.

**Version 1.3:** Ansichtszoom per Maus und Tastatur, Nah-/Fernpunkte, ein Disparitätsmesser mit zwei Klicks, 50 LUT-Looks in sechs Gruppen und Import eigener .cube-/HaldCLUT-.png-Dateien mit Stärke-Regler.

**Version 1.2:** Optionaler verlustfreier TIFF-SBS-Export mit automatisch erhaltener Farbtiefe von 8 oder 16 Bit pro Kanal. **Z** halten zeigt die native 100-%-Ansicht; mit den Pfeiltasten wird sie fein und beim Halten zunehmend schneller verschoben. Beim Loslassen erscheint wieder die vorherige Ansicht. Vorschau und Export verwenden dieselbe Farbangleichung auf Basis des endgültigen Ausschnitts. Fehlgeschlagenes Speichern erhält die Änderungen und verhindert den Export mit alten Einstellungen.

**Ausgabe und Vorschau:** „Graustufen-Anaglyphen“ und „Kreuzblick speichern“ stehen unter „Bild und Ausgabe“ und werden unabhängig von der Vorschau gespeichert. Kreuzblick wird farbig als R/L im Ordner `cross` als JPEG mit Qualität 90 und 4:4:4 exportiert. Mit **A** durchlaufen Farbig, Graustufen und Kreuzblick die Vorschau. **M** zeigt im Kreuzblick vorübergehend die zuletzt verwendete Anaglyphenansicht. Nach Beschnitt, Ausschnitt-Zoom oder Ausschnittverschiebung wird die Deviation automatisch neu gemessen; Justage und Scheinfensterrahmung bleiben erhalten. Während der Nachberechnung steht im Status „Berechne …“. Bei jedem Programmstart erscheint die farbige Anaglyphenansicht.

Version 1.1 verbessert die automatische Modellwahl, die vertikale Randkorrektur und die Nah-/Fernpunktmessung. Neu sind JPS/PNS, statisches WebP/BMP und unterstützte SDR-HEIC/HEIF-Dateien einschließlich geeigneter Stereo- und Spatial-Photo-Container. Ungeklärte Tiefenmessungen bleiben ausdrücklich als unsicher markiert. Siehe [Messvalidierung](docs/OBSERVED_RANGE_1.1.md) und [Formatumfang](docs/IMAGE_FORMATS_1.1.md) (Englisch).

StereoFine ist ein lokales Desktop-Werkzeug zum automatischen Ausrichten, Prüfen, Rahmen und Ausgeben stereoskopischer Bildpaare. Es soll möglichst viel zuverlässig automatisch erledigen, ohne die manuelle Kontrolle aus der Hand zu nehmen. Die Oberfläche bleibt deshalb bewusst schlank und tastaturfreundlich.

StereoFine arbeitet vollständig lokal: kein Konto, keine Cloud, kein Tracking und kein automatischer Download während der Nutzung.

<p align="center">
  <a href="docs/screenshots/StereoFine01.png"><img src="docs/screenshots/StereoFine01.png" alt="StereoFine 1.0 – Hauptansicht" width="900"></a>
</p>

## Downloads

| Plattform | Archiv |
| --- | --- |
| Windows x64 | [StereoFine_1.4_Windows_x64.zip](https://github.com/muelli1975/StereoFine/releases/download/v1.4/StereoFine_1.4_Windows_x64.zip) |
| Linux x64 | [StereoFine_1.4_Linux_x64.tar.gz](https://github.com/muelli1975/StereoFine/releases/download/v1.4/StereoFine_1.4_Linux_x64.tar.gz) |
| macOS Apple Silicon | [StereoFine_1.4_macOS_AppleSilicon.zip](https://github.com/muelli1975/StereoFine/releases/download/v1.4/StereoFine_1.4_macOS_AppleSilicon.zip) |
| macOS Intel | [StereoFine_1.4_macOS_Intel.zip](https://github.com/muelli1975/StereoFine/releases/download/v1.4/StereoFine_1.4_macOS_Intel.zip) |

[SHA-256-Prüfsummen](https://github.com/muelli1975/StereoFine/releases/download/v1.4/SHA256SUMS.txt). Vor dem Start das gesamte Archiv entpacken. Unter macOS `StereoFine.app`, unter Linux `StereoFine` starten.

Das Windows-Paket ist portabel:

1. [StereoFine_1.4_Windows_x64.zip](https://github.com/muelli1975/StereoFine/releases/download/v1.4/StereoFine_1.4_Windows_x64.zip) herunterladen und das Archiv vollständig in einen normalen beschreibbaren Ordner entpacken.
2. Den entpackten Ordner `StereoFine` öffnen und `StereoFine.exe` starten.
3. Den Programmordner zusammenlassen; `tools`, `_internal` und die übrigen mitgelieferten Dateien gehören zur Anwendung.

Version und Architektur stehen im ZIP-Dateinamen. Der Programmordner heißt `StereoFine`, die Programmdatei `StereoFine.exe`, jeweils ohne Versions- oder Architekturzusatz.

Die [vorherige Version 1.0](https://github.com/muelli1975/StereoFine/releases/tag/v1.0) bleibt verfügbar. Updates in einen eigenen Ordner entpacken und Einstellungen sowie gespeicherte Bildanpassungen übernehmen.

Eine Python-Installation ist für die portable Version nicht erforderlich. Globale Einstellungen werden als `settings.json` direkt neben `StereoFine.exe` gespeichert.

## macOS- und Linux-Builds

Derselbe Quellcode kann zusätzlich für macOS (Apple Silicon und Intel) sowie Linux x64 paketiert werden. GitHub Actions erzeugt diese Varianten aus demselben getaggten Quellstand. Windows bleibt die Referenzplattform; die macOS-/Linux-Binärdateien gelten bis zu einem realen Desktop-Sichttest auf diesen Systemen als Plattform-Builds. Stereo-, Geometrie- und Farbverarbeitung sind plattformübergreifend identisch. Die Plattformpakete enthalten ExifTool für die Metadatenübernahme; unter macOS/Linux basiert die offizielle ExifTool-Distribution auf Perl und setzt daher einen funktionierenden Perl-Interpreter auf dem Zielsystem voraus. Ist die Metadatenübernahme nicht verfügbar, bleibt das erfolgreich geschriebene Bild erhalten und StereoFine meldet lediglich eine nicht fatale Warnung.

Die native Detailansicht wird mit 100 bis 200 % GUI-Skalierung geprüft. Die Zuordnung zu physischen Retina-Bildschirmpixeln unter macOS benötigt noch eine Prüfung an einem echten Display.

## Schnellstart

1. Über **Links/Rechts** ein Bild aus einem Stereo-Paar wählen oder über **Full-SBS/MPO** eine Stereo-Datei öffnen.
2. **Justage starten**. StereoFine analysiert die Geometrie, bestimmt Nahpunkt, Fernpunkt und Gesamtdeviation und rahmt den erkannten Nahpunkt standardmäßig knapp hinter das Scheinfenster.
3. Ergebnis in der Anaglyphenvorschau prüfen und bei Bedarf per Tastatur feinjustieren.
4. **Speichern**. StereoFine schreibt ein SBS-JPEG oder bei aktivierter Option **SBS als TIFF (verlustfrei)** ein SBS-TIFF. **Anaglyphen speichern** erzeugt zusätzlich eine Anaglyphe und ist standardmäßig eingeschaltet. Die eingerückte Checkbox **Graustufen-Anaglyphen** bestimmt deren Darstellung unabhängig von der Vorschau. Ihre Auswahl bleibt auch bei ausgeschaltetem Anaglyphenexport erhalten.

Ein erneuter Klick auf **Justage starten** berechnet Geometrie und Nahpunktrahmung neu und setzt manuelle horizontale/vertikale Verschiebungen zurück. Ausschnitt, Seitenverhältnis und Ausschnittposition bleiben erhalten. Bei verfügbarer Messung wird der erkannte Nahpunkt mindestens 3‰ hinter das Scheinfenster gesetzt. Speichern und Stapelverarbeitung erhalten gespeicherte Feinjustagen.

Für ganze Ordner steht derselbe Rechenkern als Stapelverarbeitung zur Verfügung.

## Screenshots

<p align="center">
  <a href="docs/screenshots/StereoFine02.png"><img src="docs/screenshots/StereoFine02.png" alt="StereoFine 1.0 – Beispiel 2" width="32%"></a>
  <a href="docs/screenshots/StereoFine03.png"><img src="docs/screenshots/StereoFine03.png" alt="StereoFine 1.0 – Beispiel 3" width="32%"></a>
  <a href="docs/screenshots/StereoFine04.png"><img src="docs/screenshots/StereoFine04.png" alt="StereoFine 1.0 – Beispiel 4" width="32%"></a>
</p>

## Unterstützte Eingaben

Offiziell unterstützt werden:

- JPEG/JPG, einschließlich JPS
- PNG, einschließlich PNS
- TIFF/TIF
- statisches WebP und BMP
- SDR-HEIC/HEIF, einschließlich gekennzeichneter Stereopaare und Spatial Photos
- MPO
- Full-SBS in den unterstützten Standbild-Containern
- getrennte Links/Rechts-Paare als `*_l` / `*_r`
- getrennte Paare in den Unterordnern `l` und `r`

JPS/PNS verwenden die vorhandenen JPEG-/PNG-Ladewege. Gepackte Bilder über **Full-SBS/MPO** öffnen und die Zuordnung der Halbbilder prüfen; nötigenfalls **L/R tauschen** verwenden. Die Dateiendung wählt weder automatisch ein Layout noch die Reihenfolge der Halbbilder. Andere Packungen wie Over/Under werden dadurch nicht zusätzlich unterstützt.

Gekennzeichnetes Stereo-HEIF über **Full-SBS/MPO** öffnen; die Stereo-Gruppe im Container legt fest, welches Halbbild links und welches rechts ist. Bei unmarkierten Dateien wird ausschließlich das Hauptbild verwendet: über diesen Eingang als Full-SBS oder als einzelnes Halbbild eines getrennten Links/Rechts-Paars. HDR, mehrdeutige Stereo-Gruppen, unterschiedlich große HEIF-Halbbilder und nicht unterstützte SDR-Farbbeschreibungen werden abgewiesen. HEIF mit ICC-Profil wird nach sRGB konvertiert; sRGB beziehungsweise nicht näher bezeichnetes SDR wird ohne Zusatzkonverter angenommen. Die neuen HEIF-/WebP-/BMP-Ladewege verwenden 8-Bit-RGB und verwerfen Alpha wie der bisherige PNG-Ladeweg; animiertes WebP wird abgewiesen. RAW vorher in JPEG, PNG oder TIFF konvertieren.

16-Bit-PNG und 16-Bit-TIFF werden nicht bereits beim Laden auf 8 Bit reduziert. Für Feature-/Disparitätsanalyse und Vorschau erzeugt StereoFine getrennte 8-Bit-Proxys. Die fertigen JPEG-Ausgaben sind bewusst 8 Bit.

## Automatische Justage

StereoFine verwendet eine konservative Modellhierarchie:

- **AKAZE** ist die schnelle Standardmethode für Merkmalspunkte.
- **SIFT** steht als langsamere manuelle Alternative zur Verfügung.
- Eine symmetrische affine Korrektur behandelt Höhenverschiebung, Rotation und relative Größenabweichung.
- Eine kontrollierte **Vergence-/Trapezkorrektur** wird nur zugelassen, wenn sie auf unabhängigen Prüfpunkten tatsächlich besser ist als das einfachere Modell.
- **Y-Polish** kann verbleibende vertikale Restfehler korrigieren, wird aber ebenfalls nur eingesetzt, wenn er einen messbaren zusätzlichen Nutzen bringt.

Die Geometrieanalyse arbeitet mit maximal 3000 px Breite. Alle ausgewählten geometrischen Korrekturen – affine Justage, Vergenz-/Trapezkorrektur und Y-Polish – werden zu einer einzigen Abbildung zusammengesetzt. Jedes Halbbild wird anschließend nur einmal mit hochwertiger Lanczos-Interpolation neu abgetastet; so werden kumulative Interpolationsverluste durch mehrere aufeinanderfolgende Verformungen vermieden.

## Deviation, Nahpunkt und Fernpunkt

Nach der geometrischen Korrektur erfolgt eine separate halb-dichte horizontale Disparitätsanalyse mit maximal 1500 px Breite. Die Basis bilden robuste P1/P99-Grenzen mit zusätzlichen Unsicherheitsprüfungen. Bei dafür geeigneten unsicheren Fernpunktwerten werden beide Tiefenenden in Originalauflösung sowie bei 1500 und 1000 px Analysebreite bestätigt. Ein kleinerer beobachteter Bereich bleibt als unsicher markiert, weil die vollständige Szenentiefe damit nicht bewiesen ist. Siehe [Annahmeregel und Validierung](docs/OBSERVED_RANGE_1.1.md) (Englisch).

Neue automatische Justagen beziehen den Rückversatz von 3 ‰ auf die endgültige Halbbildbreite nach Überlappung, Seitenformat und Ausschnitt-Zoom. Durch ganze Pixel und die unabhängige Nachmessung kann der angezeigte Nahpunkt von −3 ‰ abweichen. Gespeicherte Rahmung und Feinjustagen bleiben erhalten; Start berechnet die automatische Rahmung neu.

Nach der automatischen Scheinfensterrahmung wird der endgültige gewählte Bildausschnitt gemessen. Die angezeigte Deviation und Unsicherheit beziehen sich auf diesen Ausschnitt. Ältere gespeicherte Messungen vor der Rahmung werden nachgeholt; gespeicherte Rahmung und Feinjustagen bleiben erhalten. Manuelle Justageschritte behalten die gemessene Gesamtdeviation bei und verschieben deren Endpunkte; Seitenformat, Ausschnitt-Zoom und Ausschnittverschiebung lösen eine neue Messung aus.

Die Breitenbegrenzungen gelten pro Halbbild. Zusätzliche Punktprüfungen vergleichen lokale Helligkeitsmuster von 17×17 Pixeln im Analysebild; die Nahpunkt-Nachprüfung und die bedingte Bestätigung beider Tiefenenden verwenden 41×41 Pixel in Originalauflösung. Das sind Messumgebungen, keine unabhängig verformten Bildkacheln oder Ausgabeausschnitte. Die [Erklärung der Messfenster](docs/MEASUREMENT_WINDOWS_1.1.md) erklärt diese Prüfungen und grenzt den Forschungsversuch mit größeren Messfenstern ab.

Die Ampel ist eine praktische Orientierung:

- **grün:** bis 33‰ Gesamtdeviation
- **orange:** über 33‰ bis 40‰
- **rot:** über 40‰
- **grau:** Messung nicht verfügbar oder als unsicher bewertet

Die Farben sind eine Arbeitshilfe und keine harte physiologische Grenze.

### Automatische Nahpunktrahmung

Bei belastbarer Analyse verschiebt StereoFine das Paar horizontal so, dass der erkannte Nahpunkt standardmäßig mindestens **3‰ hinter dem Scheinfenster** liegt. Wegen ganzer Pixel kann der tatsächliche Wert geringfügig weiter hinten liegen.

`Strg+R` stellt genau diesen Autozustand wieder her: Auto-Justage einschließlich der 3‰-Nahpunktrahmung. Nachträgliche manuelle Korrekturen werden verworfen.

## Schwebendes Scheinfenster

Schwebende Scheinfenster dienen dazu, Scheinfensterverletzungen komfortabel zu korrigieren, ohne Tiefe oder Parallaxe der eigentlichen Szene zu verändern. Seitliche Vorhänge sowie kippende Maskierungen oben oder unten können die wahrgenommene Scheinfensterkante dort nach vorne holen, wo es nötig ist — besonders wenn nahe Bildinhalte einen Bildrand schneiden. StereoFine lässt diese Maskierungen direkt in der Vorschau einstellen und wendet sie anschließend konsistent auf die finale Stereoausgabe an.

Die Werte für links, rechts, oben und unten werden bildbezogen in der `.sfin`-Datei gespeichert.

## Symmetrische Farbangleichung

Neue Installationen starten mit dem Seitenverhältnis Original und eingeschalteter symmetrischer Farbangleichung. Gespeicherte Benutzereinstellungen und Bildjustagen behalten ihre gewählten Werte. Die Farbangleichung kann jederzeit ausgeschaltet werden. Sie führt beide Halbbilder über robuste Perzentilkurven auf einen gemeinsamen Zielzustand. Sie liegt vollständig außerhalb der Geometrie- und Deviation-Analyse.

Bereits farblich gut übereinstimmende Paare sollen dadurch praktisch unverändert bleiben. Die Funktion kann jederzeit ein- oder ausgeschaltet werden.

## `.sfin`-Sidecars

StereoFine speichert den reproduzierbaren Zustand eines Bildpaares in einer kleinen `.sfin`-Datei im Unterordner `_stereofine` des Eingabeordners. Darin stehen nur technisch sinnvolle Zustände und Parameter, unter anderem:

- Quelle und Gültigkeitsfingerprint
- automatische Korrektur und Analysebasis
- Deviation, Nahpunkt und Fernpunkt
- automatische Nahpunktrahmung
- manuelle X/Y-Korrektur
- Ausschnitt und Seitenverhältnis
- Floating Window
- Farbangleichung
- Favoritenstatus

Der Analysebericht zeigt die für die stereoskopische Qualitätskontrolle relevanten Werte. Zusätzliche Analyse- und Unsicherheitsangaben werden im Sidecar gespeichert. Ein gültiges Sidecar kann in späteren Stapelläufen wiederverwendet werden. Geänderte Quellen oder relevante Pipeline-Versionen führen gezielt zu einer Neuberechnung der betroffenen Analyse.

## Stapelverarbeitung

StereoFine kann getrennte Paare oder Full-SBS/MPO-Ordner automatisch verarbeiten. Einzelbild und Stapel verwenden denselben Rechenkern.

### Nur Analyse · Textbericht

StereoFine analysiert den gesamten Ordner, erzeugt beziehungsweise aktualisiert die Sidecars und schreibt `stereofine_analysis.txt`. Es werden keine SBS- oder Anaglyphenbilder ausgegeben.

Der Bericht ist als kompakte, ausgerichtete Texttabelle aufgebaut und enthält nur Datei, Ampel, Gesamtdeviation, Nahpunkt, Fernpunkt, mittleren Höhenfehler, Vergenz und Rotation. Nur bei einer unsicheren Einschätzung erscheint zusätzlich der Hinweis „Einschätzung unsicher – bitte prüfen!“.

### Nur Favoriten ausgeben

Ein praktischer Sichtungsworkflow ist:

1. Ordner in StereoFine durchsehen.
2. Einzelne Paare bei Bedarf feinjustieren und als Favorit markieren.
3. Später den gesamten Ordner starten und **Nur Favoriten ausgeben** wählen.

Die gespeicherten `.sfin`-Zustände werden wiederverwendet. Nicht favorisierte Bilder können analysiert werden, erzeugen aber keine Bildausgabe.

## Ausgabe und Ordner

Der Bildexport erzeugt:

- ein SBS-JPEG, Qualität 95, oder bei gewählter Option ein verlustfrei komprimiertes SBS-TIFF
- eine Farb- oder Grauanaglyphe als JPEG, Qualität 90, wenn **Anaglyphen speichern** eingeschaltet ist

TIFF erhält 8-Bit-Eingaben mit 8 Bit und 16-Bit-Eingaben mit 16 Bit pro Kanal. Gemischte Paare werden vor der Verarbeitung auf 16 Bit vereinheitlicht. TIFF behält das gemeinsame ICC-Arbeitsprofil; JPEG-Ausgaben und Vorschau verwenden sRGB. Unmarkiertes RGB wird als sRGB behandelt. Die TIFF-Einstellung wird gespeichert und gilt für Einzelbilder und Stapel. Bereits vorhandene Ausgaben eines anderen Formats bleiben erhalten. Kreuzblick bleibt JPEG mit Qualität 90 und 4:4:4.

Anaglyphen werden bei Bedarf auf maximal 2160 px Höhe verkleinert. Die Farbanaglyphe verwendet eine korrekte sRGB-Linearisation.

Standardmäßig legt StereoFine den Ordner `output` im Eingabeordner an. Alternativ kann ein eigener persistenter Ausgabeordner gewählt werden. Fertige Bilder und Analyseberichte werden vollständig temporär geschrieben und erst danach atomar an ihren endgültigen Namen gesetzt.

Vorhandene Bildausgaben gleichen Namens werden bewusst ersetzt.

**Eigene SBS-Endung** aktiviert eine frei editierbare Auswahlliste: `_s` (m.objects), `_cs` (COSIMA), `-lr` (Bino), ohne Zusatz oder eigener Text. Im Feld ist COSIMA (`_cs`) vorausgewählt. Bei ausgeschalteter Checkbox gilt die Standardkennung `_sbs`. Die Auswahl ersetzt `_sbs` direkt vor `.jpg` beziehungsweise `.tif`; die Programmnamen erscheinen nur in der Liste. Eine Deviation steht davor, beispielsweise `bild_030_s.jpg`. Diese Einstellungen gelten für Einzelbilder und Stapel und werden gespeichert. Vorhandene Dateien werden beim Ändern der Ausgabeoptionen weder umbenannt noch gelöscht.

**Deviation im Dateinamen** ergänzt auf Wunsch die gemessene Gesamtdeviation in
ganzen Promille: beispielsweise `bild_057_sbs.jpg` und `bild_057_anaglyph.jpg`.
Der Wert wird gerundet und mindestens dreistellig geschrieben. Die Option ist
standardmäßig aus und wird für den nächsten Programmstart gespeichert. Ohne
gültigen aktuellen Messwert entfällt der Zahlenzusatz. Der Dateiname enthält auch
bei unsicheren Einschätzungen nur den Zahlenwert. Die Unsicherheit bleibt im
Programm und im Analysebericht gekennzeichnet.

## Metadaten

Soweit möglich kopiert StereoFine Metadaten mit dem gebündelten ExifTool. Preview-, Orientation- und MPF/MPO-Containerdaten werden nicht in normale SBS-/Anaglyph-JPEGs übernommen. Scheitert nur die Metadatenkopie, bleibt ein erfolgreich geschriebenes Bild gültig und StereoFine zeigt einen Hinweis.

## Bedienhilfe

### Navigation

- `Page Up` / `Page Down` – vorheriges / nächstes Bild
- `Leertaste` – Justage beziehungsweise Stapel starten
- `Enter` – aktuelles Bild speichern
- `F` – Favorit setzen/entfernen

### Manuelle Justage

- Pfeiltasten – horizontal/vertikal um 1 px verschieben
- `Shift` + Pfeiltaste – 5 px
- `Strg` + Pfeiltaste – 10 px
- `Strg+R` – manuelle Bearbeitungen zurücksetzen. Wird eine Horizont- oder Perspektivkorrektur entfernt, justiert StereoFine das Paar neu.
- `H` – Horizont mit `←/→` und Perspektive mit `↑/↓` korrigieren. `Enter` übernimmt die Korrektur und startet die Neujustage. `Esc` oder ein erneutes `H` verwirft die Vorschaukorrektur.

### Ausschnitt

- `Alt` + Pfeiltaste – Ausschnitt verschieben
- `Strg+Shift+↑/↓` – Beschnittzoom

### Schwebendes Scheinfenster

- `S` – Links/Rechts gekoppelt oder separat
- `L`, `R`, `T` oder `B` halten + `←/→` – gewählte Kante um 1‰ ändern

### Vorschau

- `A` – Farbig, Graustufen und Kreuzblick in der Vorschau durchschalten
- `X` – zwischen Kreuzblick und der letzten Anaglyphenansicht wechseln
- `G` – Gitter durchschalten
- `Shift+G` – Gitter aus
- `Z` halten – native 100-%-Ansicht; `Z` + Pfeiltasten verschiebt sie bei kurzem Antippen fein und beim Halten flüssig mit Beschleunigung wie beim Messkreuz
- `M` halten – Messkreuz anzeigen
- `M` + Pfeiltasten – Messkreuz bewegen
- `F11` – Vollbild
- `D` – Nah-/Fernpunkte ein-/ausblenden (auch unter Vorschau)
- `Strg` + Mausrad – Ansichtszoom um den Mauszeiger
- `Strg+Plus/Minus` – Ansichtszoom über die Tastatur
- Mitteltaste + Ziehen – vergrößerte Ansicht verschieben
- `Strg+0` oder Doppelklick auf die vergrößerte Ansicht - Ansicht einpassen
- Rechtsklick - Kontextmenü mit Disparitätsmesser, nur in Anaglyphenansichten
- Zwei Linksklicks im Messmodus – Start und Ende festlegen
- `F1` – Bedienhilfe
- `Esc` - zuerst Menü, Hilfe oder Messmodus schließen, danach Ansicht einpassen, danach Vollbild verlassen

## Belichtung und LUT-Looks

**Belichtung** korrigiert beide Halbbilder des aktuellen Paars um −2 bis +2 EV. **Umschalt** halten und mit dem Mausrad über dem jeweiligen Regler die Belichtung oder LUT-Stärke ändern. Mit gehaltenem **C** wechselt **Links/Rechts** reihum durch die LUTs und **Oben/Unten** ändert die Stärke in Schritten von fünf Prozentpunkten.

Unter der symmetrischen Farbangleichung aktiviert **LUT anwenden** den gewählten Look. Der Stärke-Regler reicht von 0 bis 100 %. **Import (.cube, .png)** lädt eine eigene 3D-Cube-Datei oder quadratische HaldCLUT-PNG mit 8/16 Bit. Auswahl, Stärke und eigener Dateipfad werden in der bildbezogenen `.sfin` gespeichert; eigene LUT-Dateien müssen an diesem Pfad verfügbar bleiben. Beide Halbbilder erhalten denselben Look. Die Farbverarbeitung erfolgt vor Scheinfenstermasken und Anaglyphenbildung.

Beim Überfahren eines Looks erscheint die Vorschau. Ein Klick übernimmt den Look, Esc behält die vorherige Auswahl bei. Zum Beurteilen der Farben eignet sich der Kreuzblick. Für einen LUT-Look oder eine eigene SBS-Endung das jeweilige Häkchen setzen.

**Für Ordner übernehmen…** zeigt den Eingabeordner und die Anzahl erkannter Stereobilder. Seitenverhältnis, LUT samt Stärke, symmetrische Farbangleichung und Belichtung lassen sich unabhängig auswählen. StereoFine schreibt die gewählten Einstellungen in die Bilddateien mit Endung `.sfin`. Der Dialog zeigt den Fortschritt. Bei Abbruch bleiben bereits gespeicherte Änderungen erhalten. Gespeicherte Bildwerte haben Vorrang vor den Programmvorgaben. Fehlende Einstellungen folgen den aktuellen Vorgaben.

Unter **Ausrichtung** legt **Als Ordnerausrichtung speichern** Drehung, Spiegelung und L/R-Tausch des aktuellen Bildes als Ordnervorgabe in `_stereofine/orientation.json` ab. Ein Bild mit eigener Ausrichtung behält seine Einstellung.

Ohne gespeicherte Ordnervorgabe übernimmt ein Bild beim Blättern die Ausrichtung des zuletzt angezeigten Bildes im selben Ordner, sofern es keine eigene Ausrichtung hat. Bei der Stapelverarbeitung dient dafür die Ausrichtung des aktuell angezeigten Bildes als Vorgabe.

Der Ansichtszoom verändert ausschließlich die Vorschau. Der Beschnittzoom bestimmt den ausgegebenen Bildausschnitt. Bei N/F stehen dieselben Werte wie im Status. Die Kreuze markieren die zugehörigen Bildstellen. Ein Fragezeichen kennzeichnet eine unsichere Punktposition. Ansichts- und Messmarkierungen bleiben in der Vorschau.

Quellen und Lizenzen der Looks: [CREDITS](assets/luts/CREDITS.md).

## Einstellungen und Sprache

**Standardeinstellungen** unter den Vorschauoptionen setzt die Programmeinstellungen zurück. Sprache, gewählter Ausgabeordner samt Ausgabemodus und Dialogpfade bleiben erhalten. Manuelle Bildkorrekturen werden mit `Strg+R` zurückgesetzt.

Globale Präferenzen werden in `settings.json` direkt bei der portablen Anwendung gespeichert. Bildbezogene Einstellungen gehören ausschließlich in `.sfin`.

Diagnosemeldungen stehen in `logs/stereofine.log`. StereoFine hält zwei ältere Kopien mit höchstens 2 MiB je Datei vor. Eigene Diagnoselogs, die älter als 30 Tage sind, werden beim Start entfernt.

**Nur Analyse** und **Nur Favoriten ausgeben** sind Job-Modi und werden nicht als Dauerzustand gespeichert.

Die Oberfläche kann zwischen Deutsch und Englisch umgeschaltet werden. StereoFine-Begriffe wie Affine, Vergence, Y-Polish und Deviation bleiben fachlich konsistent.

## Source und Build

Der veröffentlichte portable Ordner enthält unter `Source/` den exakten Source-Stand, aus dem `StereoFine.exe` gebaut wurde. Der gleiche Source ist für das öffentliche GitHub-Repository vorgesehen.

Build-Hinweise stehen in [BUILD_WINDOWS.md](BUILD_WINDOWS.md). Die dokumentierten historischen Analysebaselines stehen in [docs/VALIDATION.md](docs/VALIDATION.md).

## Lizenz

Der von Christoph Müller erstellte StereoFine-Sourcecode und die eigene Dokumentation stehen unter der **MIT-Lizenz**. Drittkomponenten bleiben ausdrücklich unter ihren jeweiligen eigenen Lizenzen.

Siehe `LICENSE.txt`, `THIRD_PARTY_NOTICES.md` und `licenses/`.
