# StereoFine 1.6

[English](README_EN.md)

Stereopaare justieren, beschneiden und farblich abstimmen. Einzelbilder und Stapel verwenden dieselben Ausgabeeinstellungen.

## Voraussetzungen und Start

Das vollständige Paket in einen beschreibbaren Ordner entpacken. Unter Windows `StereoFine.exe` starten. Unter macOS die App im entpackten Ordner öffnen. Unter Linux `./StereoFine` starten.

## Erste Schritte

1. Über **Links/Rechts** ein Bild aus einem Stereo-Paar wählen oder über **Full-SBS/MPO** eine Stereo-Datei öffnen.
2. **Justage starten**. StereoFine analysiert die Geometrie, bestimmt Nahpunkt, Fernpunkt und Gesamtdeviation und rahmt den erkannten Nahpunkt standardmäßig knapp hinter das Scheinfenster.
3. Ergebnis in der Anaglyphenvorschau prüfen und bei Bedarf per Tastatur feinjustieren.
4. **Speichern**. StereoFine schreibt ein SBS-JPEG oder bei aktivierter Option **SBS als TIFF (verlustfrei)** ein SBS-TIFF. **Anaglyphen speichern** erzeugt zusätzlich eine Anaglyphe und ist standardmäßig eingeschaltet. Die eingerückte Checkbox **Graustufen-Anaglyphen** bestimmt deren Darstellung unabhängig von der Vorschau. Ihre Auswahl bleibt auch bei ausgeschaltetem Anaglyphenexport erhalten.

Ein erneuter Klick auf **Justage starten** berechnet Geometrie und Nahpunktrahmung neu und setzt manuelle horizontale/vertikale Verschiebungen zurück. Ausschnitt, Seitenverhältnis und Ausschnittposition bleiben erhalten. Bei verfügbarer Messung wird der erkannte Nahpunkt mindestens 3‰ hinter das Scheinfenster gesetzt. Speichern und Stapelverarbeitung erhalten gespeicherte Feinjustagen.

Für ganze Ordner steht derselbe Rechenkern als Stapelverarbeitung zur Verfügung.

## Bedienung

### Automatische Justage

StereoFine verwendet eine konservative Modellhierarchie:

- **AKAZE** ist die schnelle Standardmethode für Merkmalspunkte.
- **SIFT** steht als langsamere manuelle Alternative zur Verfügung.
- Eine symmetrische affine Korrektur behandelt Höhenverschiebung, Rotation und relative Größenabweichung.
- Eine kontrollierte **Vergence-/Trapezkorrektur** wird nur zugelassen, wenn sie auf unabhängigen Prüfpunkten tatsächlich besser ist als das einfachere Modell.
- **Y-Polish** kann verbleibende vertikale Restfehler korrigieren, wird aber ebenfalls nur eingesetzt, wenn er einen messbaren zusätzlichen Nutzen bringt.

Die Geometrieanalyse arbeitet mit maximal 3000 px Breite. Alle ausgewählten geometrischen Korrekturen – affine Justage, Vergenz-/Trapezkorrektur und Y-Polish – werden zu einer einzigen Abbildung zusammengesetzt. Jedes Halbbild wird anschließend nur einmal mit hochwertiger Lanczos-Interpolation neu abgetastet; so werden kumulative Interpolationsverluste durch mehrere aufeinanderfolgende Verformungen vermieden.

### Deviation, Nahpunkt und Fernpunkt

Nach der geometrischen Korrektur erfolgt eine separate halb-dichte horizontale Disparitätsanalyse mit maximal 1500 px Breite. Die Basis bilden robuste P1/P99-Grenzen mit zusätzlichen Unsicherheitsprüfungen. Bei dafür geeigneten unsicheren Fernpunktwerten werden beide Tiefenenden in Originalauflösung sowie bei 1500 und 1000 px Analysebreite bestätigt. Ein kleinerer beobachteter Bereich bleibt als unsicher markiert, weil die vollständige Szenentiefe damit nicht bewiesen ist. Siehe Annahmeregel und Validierung (Englisch).

Neue automatische Justagen beziehen den Rückversatz von 3 ‰ auf die endgültige Halbbildbreite nach Überlappung, Seitenformat und Ausschnitt-Zoom. Durch ganze Pixel und die unabhängige Nachmessung kann der angezeigte Nahpunkt von −3 ‰ abweichen. Gespeicherte Rahmung und Feinjustagen bleiben erhalten; Start berechnet die automatische Rahmung neu.

Nach der automatischen Scheinfensterrahmung wird der endgültige gewählte Bildausschnitt gemessen. Die angezeigte Deviation und Unsicherheit beziehen sich auf diesen Ausschnitt. Ältere gespeicherte Messungen vor der Rahmung werden nachgeholt; gespeicherte Rahmung und Feinjustagen bleiben erhalten. Manuelle Justageschritte behalten die gemessene Gesamtdeviation bei und verschieben deren Endpunkte; Seitenformat, Ausschnitt-Zoom und Ausschnittverschiebung lösen eine neue Messung aus.

Die Breitenbegrenzungen gelten pro Halbbild. Zusätzliche Punktprüfungen vergleichen lokale Helligkeitsmuster von 17×17 Pixeln im Analysebild; die Nahpunkt-Nachprüfung und die bedingte Bestätigung beider Tiefenenden verwenden 41×41 Pixel in Originalauflösung. Das sind Messumgebungen, keine unabhängig verformten Bildkacheln oder Ausgabeausschnitte. Die Erklärung der Messfenster erklärt diese Prüfungen und grenzt den Forschungsversuch mit größeren Messfenstern ab.

Die Ampel ist eine praktische Orientierung:

- **grün:** bis 33‰ Gesamtdeviation
- **orange:** über 33‰ bis 40‰
- **rot:** über 40‰
- **grau:** Messung nicht verfügbar oder als unsicher bewertet

Die Farben sind eine Arbeitshilfe und keine harte physiologische Grenze.

### Automatische Nahpunktrahmung

Bei belastbarer Analyse verschiebt StereoFine das Paar horizontal so, dass der erkannte Nahpunkt standardmäßig mindestens **3‰ hinter dem Scheinfenster** liegt. Wegen ganzer Pixel kann der tatsächliche Wert geringfügig weiter hinten liegen.

`Strg+R` stellt genau diesen Autozustand wieder her: Auto-Justage einschließlich der 3‰-Nahpunktrahmung. Nachträgliche manuelle Korrekturen werden verworfen.

### Schwebendes Scheinfenster

Schwebende Scheinfenster dienen dazu, Scheinfensterverletzungen komfortabel zu korrigieren, ohne Tiefe oder Parallaxe der eigentlichen Szene zu verändern. Seitliche Vorhänge sowie kippende Maskierungen oben oder unten können die wahrgenommene Scheinfensterkante dort nach vorne holen, wo es nötig ist — besonders wenn nahe Bildinhalte einen Bildrand schneiden. StereoFine lässt diese Maskierungen direkt in der Vorschau einstellen und wendet sie anschließend konsistent auf die finale Stereoausgabe an.

Die Werte für links, rechts, oben und unten werden bildbezogen in der `.sfin`-Datei gespeichert.

### Symmetrische Farbangleichung

Neue Installationen starten mit dem Seitenverhältnis Original und eingeschalteter symmetrischer Farbangleichung. Gespeicherte Benutzereinstellungen und Bildjustagen behalten ihre gewählten Werte. Die Farbangleichung kann jederzeit ausgeschaltet werden. Sie führt beide Halbbilder über robuste Perzentilkurven auf einen gemeinsamen Zielzustand. Sie liegt vollständig außerhalb der Geometrie- und Deviation-Analyse.

Bereits farblich gut übereinstimmende Paare sollen dadurch praktisch unverändert bleiben. Die Funktion kann jederzeit ein- oder ausgeschaltet werden.

### `.sfin`-Sidecars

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

### Stapelverarbeitung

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

### Belichtung und LUT-Looks

**Belichtung** korrigiert beide Halbbilder des aktuellen Paars um −2 bis +2 EV. **Umschalt** halten und mit dem Mausrad über dem jeweiligen Regler die Belichtung oder LUT-Stärke ändern. Mit gehaltenem **C** wechselt **Links/Rechts** reihum durch die LUTs und **Oben/Unten** ändert die Stärke in Schritten von fünf Prozentpunkten.

Unter der symmetrischen Farbangleichung aktiviert **LUT anwenden** den gewählten Look. Der Stärke-Regler reicht von 0 bis 100 %. **Import (.cube, .png)** lädt eine eigene 3D-Cube-Datei oder quadratische HaldCLUT-PNG mit 8/16 Bit. Auswahl, Stärke und eigener Dateipfad werden in der bildbezogenen `.sfin` gespeichert; eigene LUT-Dateien müssen an diesem Pfad verfügbar bleiben. Beide Halbbilder erhalten denselben Look. Die Farbverarbeitung erfolgt vor Scheinfenstermasken und Anaglyphenbildung.

Beim Überfahren eines Looks erscheint die Vorschau. Ein Klick übernimmt den Look, Esc behält die vorherige Auswahl bei. Zum Beurteilen der Farben eignet sich der Kreuzblick. Für einen LUT-Look oder eine eigene SBS-Endung das jeweilige Häkchen setzen.

**Für Ordner übernehmen…** zeigt den Eingabeordner und die Anzahl erkannter Stereobilder. Seitenverhältnis, LUT samt Stärke, symmetrische Farbangleichung und Belichtung lassen sich unabhängig auswählen. StereoFine schreibt die gewählten Einstellungen in die Bilddateien mit Endung `.sfin`. Der Dialog zeigt den Fortschritt. Bei Abbruch bleiben bereits gespeicherte Änderungen erhalten. Gespeicherte Bildwerte haben Vorrang vor den Programmvorgaben. Fehlende Einstellungen folgen den aktuellen Vorgaben.

Unter **Ausrichtung** legt **Als Ordnerausrichtung speichern** Drehung, Spiegelung und L/R-Tausch des aktuellen Bildes als Ordnervorgabe in `_stereofine/orientation.json` ab. Ein Bild mit eigener Ausrichtung behält seine Einstellung.

Ohne gespeicherte Ordnervorgabe übernimmt ein Bild beim Blättern die Ausrichtung des zuletzt angezeigten Bildes im selben Ordner, sofern es keine eigene Ausrichtung hat. Bei der Stapelverarbeitung dient dafür die Ausrichtung des aktuell angezeigten Bildes als Vorgabe.

Der Ansichtszoom verändert ausschließlich die Vorschau. Der Beschnittzoom bestimmt den ausgegebenen Bildausschnitt. Bei N/F stehen dieselben Werte wie im Status. Die Kreuze markieren die zugehörigen Bildstellen. Ein Fragezeichen kennzeichnet eine unsichere Punktposition. Ansichts- und Messmarkierungen bleiben in der Vorschau.

Quellen und Lizenzen der Looks: [CREDITS](Source/assets/luts/CREDITS.md).

## Eingabe und Ausgabe

SBS in `sbs/` und optionaler Kreuzblick in `cross/` unterstützen JPEG 90 oder 95 (4:4:4), PNG und TIFF mit 8 oder 16 Bit je Kanal, AVIF und WebP. Für optionale Anaglyphen in `anaglyph/` stehen JPEG 90 oder 95 sowie PNG und TIFF mit 16 Bit zur Wahl.

### Unterstützte Eingaben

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

### Metadaten

Soweit möglich kopiert StereoFine Metadaten mit dem gebündelten ExifTool. Preview-, Orientation- und MPF/MPO-Containerdaten werden nicht in normale SBS-/Anaglyph-JPEGs übernommen. Scheitert nur die Metadatenkopie, bleibt ein erfolgreich geschriebenes Bild gültig und StereoFine zeigt einen Hinweis.

## Einstellungen und Datenablage

Die persönlichen Einstellungen stehen in `settings.json`. Im Eingabeordner enthält `_stereofine/` die `.sfin`-Dateien und gegebenenfalls `orientation.json`. Diesen Ordner zusammen mit den Originalen sichern. Die Analyse legt den Bericht bei der Eingabe ab.

## Tastenkürzel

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

## Fehlerbehebung

Bei fehlender Ausgabe zuerst den Zielpfad und den freien Speicherplatz prüfen.

## Lizenzen und Quellen

Für den eigenen Programmcode und die eigene Dokumentation gilt die [MIT-Lizenz](LICENSE.txt). Für Komponenten und Modelle Dritter gelten deren jeweilige Bedingungen.

Lizenzhinweise im Ordner `licenses/`.

[Projektseite](https://github.com/muelli1975/StereoFine)
