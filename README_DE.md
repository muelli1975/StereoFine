# StereoFine 1.6

[Bedienungsanleitung](docs/portable/README_DE.md) · [Änderungen in 1.6](docs/releases/1.6.md) · [English](README.md)

**Entwicklungsstand 1.6.** Die Ausgabeoptionen erlauben getrennte Formate für SBS, Anaglyphen und Kreuzblick. Beim Blättern kann StereoFine die nächsten Bilder vorladen. Die Gegenprobe der Justage verwendet das gewählte Verfahren AKAZE oder SIFT.

StereoFine ist ein lokales Desktop-Werkzeug zum automatischen Ausrichten, Prüfen, Rahmen und Ausgeben stereoskopischer Bildpaare. Es soll möglichst viel zuverlässig automatisch erledigen, ohne die manuelle Kontrolle aus der Hand zu nehmen. Die Oberfläche bleibt deshalb bewusst schlank und tastaturfreundlich.

StereoFine arbeitet vollständig lokal: kein Konto, keine Cloud, kein Tracking und kein automatischer Download während der Nutzung.

<p align="center">
  <a href="docs/screenshots/StereoFine01.png"><img src="docs/screenshots/StereoFine01.png" alt="StereoFine 1.0 – Hauptansicht" width="900"></a>
</p>

## Download der veröffentlichten Version 1.5

[Pakete und SHA-256-Prüfsummen für 1.5](https://github.com/muelli1975/StereoFine/releases/tag/v1.5). Diese Anleitung beschreibt den Entwicklungsstand 1.6.

Das Archiv vollständig in einen eigenen beschreibbaren Ordner entpacken. Unter Windows `StereoFine.exe`, unter Linux `StereoFine` und unter macOS `StereoFine.app` starten. Den gesamten Programmordner zusammenlassen. Eine separate Python-Installation ist nicht erforderlich.

Unter Linux und macOS benötigt das mitgelieferte ExifTool einen Perl-Interpreter. Kann StereoFine die Metadaten nicht kopieren, bleibt das ausgegebene Bild erhalten und es erscheint ein Hinweis.

## Schnellstart

1. Über **Links/Rechts** ein Bild aus einem Stereo-Paar wählen oder über **Full-SBS/MPO** eine Stereo-Datei öffnen.
2. **Justage starten**. StereoFine analysiert die Geometrie, bestimmt Nahpunkt, Fernpunkt und Gesamtdeviation und rahmt den erkannten Nahpunkt standardmäßig knapp hinter das Scheinfenster.
3. Ergebnis in der Anaglyphenvorschau prüfen und bei Bedarf per Tastatur feinjustieren.
4. Unter **Ausgabeoptionen** das SBS-Format wählen. Anaglyphen und Kreuzblick können unabhängig von der Vorschau zusätzlich gespeichert werden. Mit **Übernehmen** bestätigen und **Speichern** wählen.

Ein erneuter Klick auf **Justage starten** berechnet Geometrie und Nahpunktrahmung neu und setzt manuelle horizontale/vertikale Verschiebungen zurück. Ausschnitt, Seitenverhältnis und Ausschnittposition bleiben erhalten. Speichern und Stapelverarbeitung erhalten gespeicherte Feinjustagen.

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
- Für den Vergleich zweier Punktfilter sucht StereoFine mit dem gewählten Verfahren erneut Bildpunkte bei höchstens 1.200 Pixeln Breite je Halbbild. Diese Gegenprobe kann die Wahl der Korrektur ändern.
- Eine symmetrische affine Korrektur behandelt Höhenverschiebung, Rotation und relative Größenabweichung.
- Eine kontrollierte **Vergence-/Trapezkorrektur** wird nur zugelassen, wenn sie auf unabhängigen Prüfpunkten tatsächlich besser ist als das einfachere Modell.
- **Y-Polish** kann verbleibende vertikale Restfehler korrigieren, wird aber ebenfalls nur eingesetzt, wenn er einen messbaren zusätzlichen Nutzen bringt.

Die Geometrieanalyse arbeitet mit maximal 3000 px Breite. Alle ausgewählten geometrischen Korrekturen – affine Justage, Vergenz-/Trapezkorrektur und Y-Polish – werden zu einer einzigen Abbildung zusammengesetzt. Jedes Halbbild wird anschließend nur einmal mit hochwertiger Lanczos-Interpolation neu abgetastet; so werden kumulative Interpolationsverluste durch mehrere aufeinanderfolgende Verformungen vermieden.

## Deviation, Nahpunkt und Fernpunkt

Nach der Justage misst StereoFine die horizontale Disparität mit StereoSGBM im Modus SGBM bei bis zu 1.500 Pixeln Breite je Halbbild. Ausgangspunkt sind das 1. und 99. Perzentil (P1/P99). Bei unsicheren Werten kann StereoFine Nahpunkt und Fernpunkt getrennt an Bildausschnitten in Originalauflösung prüfen. Ein bestätigter Fernpunkt kann übernommen werden, auch wenn der Nahpunkt unsicher bleibt. Vor einer Verkleinerung der Spanne wird der Fernpunkt zusätzlich bei reduzierter Analysebreite geprüft. Die kleinere Spanne bleibt als unsicher gekennzeichnet, weil weitere Tiefenbereiche fehlen können.

Ein Fragezeichen an N oder F kennzeichnet den unsicheren Messpunkt. Eine Abweichung unter 1 ‰ zwischen zwei Messungen löst für sich allein keinen Prüfhinweis aus, auch wenn sie eine Ampelgrenze überschreitet. Fehlen verlässliche Bildpunkte oder ist die gemessene Tiefe möglicherweise unvollständig, bleibt der Hinweis erhalten.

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

Bei belastbarer Messung richtet StereoFine den erkannten Nahpunkt auf einen Zielwert von **3 ‰ hinter dem Scheinfenster** aus. Die Messung im endgültigen Ausschnitt kann davon abweichen. Bei regelmäßig wiederkehrenden Mustern die Lage der Markierungen prüfen.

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

StereoFine analysiert den gesamten Ordner, erzeugt beziehungsweise aktualisiert die Sidecars und schreibt `stereofine_analysis.txt`. Es werden keine Bilder ausgegeben.

Der Bericht ist als kompakte, ausgerichtete Texttabelle aufgebaut und enthält nur Datei, Ampel, Gesamtdeviation, Nahpunkt, Fernpunkt, mittleren Höhenfehler, Vergenz und Rotation. Nur bei einer unsicheren Einschätzung erscheint zusätzlich der Hinweis „Einschätzung unsicher – bitte prüfen!“.

### Nur Favoriten ausgeben

Ein praktischer Sichtungsworkflow ist:

1. Ordner in StereoFine durchsehen.
2. Einzelne Paare bei Bedarf feinjustieren und als Favorit markieren.
3. Später den gesamten Ordner starten und **Nur Favoriten ausgeben** wählen.

Die gespeicherten `.sfin`-Zustände werden wiederverwendet. Nicht favorisierte Bilder können analysiert werden, erzeugen aber keine Bildausgabe.

## Ausgabe und Ordner

Die Einstellungen gelten für Einzelbilder und Stapel. Jede Ausgabeart hat einen eigenen Unterordner im Ausgabeordner.

| Ausgabe | Ordner | Formate | Voreinstellung |
| --- | --- | --- | --- |
| SBS | `sbs/` | JPEG 90 oder 95 (4:4:4), PNG und TIFF mit 8 oder 16 Bit je Kanal, AVIF, WebP Standard oder verlustfrei | JPEG 95 |
| Anaglyph, farbig oder in Graustufen | `anaglyph/` | JPEG 90 oder 95, PNG oder TIFF mit 16 Bit je Kanal | JPEG 90 |
| Kreuzblick | `cross/` | Wie SBS, getrennt wählbar | JPEG 90 |

Für eine Ausgabe mit 16 Bit je Kanal ausdrücklich die 16-Bit-Variante wählen. Bei 8-Bit-Originalen entstehen dadurch keine zusätzlichen Bilddetails. Unter **Dateinamen** lassen sich die Zusätze `_sbs`, `_anaglyph` und `_cross` einzeln ändern.

Anaglyphen werden bei Bedarf auf maximal 2160 px Höhe verkleinert. Die Farbanaglyphe verwendet eine korrekte sRGB-Linearisation.

Standardmäßig legt StereoFine den Ordner `output` im Eingabeordner an. Alternativ kann ein eigener persistenter Ausgabeordner gewählt werden. Fertige Bilder und Analyseberichte werden vollständig temporär geschrieben und erst danach atomar an ihren endgültigen Namen gesetzt.

Vorhandene Bildausgaben gleichen Namens werden bewusst ersetzt.

**Ausgabeoptionen → Dateinamen** enthält die SBS-Endung und die Option „Deviation im Dateinamen“. Zur Auswahl stehen der Standard `_sbs`, `_s` (m.objects), `_cs` (COSIMA), `-lr` (Bino), „Ohne Zusatz“ und eigener Text. Die Deviation steht vor der Endung, beispielsweise `bild_030_s.jpg`. „Übernehmen“ speichert die Auswahl für Einzelbilder und Stapel. Vorhandene Dateien bleiben unverändert.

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

Beim Überfahren eines Looks erscheint die Vorschau. Ein Klick übernimmt den Look, Esc behält die vorherige Auswahl bei. Zum Beurteilen der Farben eignet sich der Kreuzblick. „LUT anwenden“ aktiviert den Look.

**Für Ordner übernehmen…** zeigt den Eingabeordner und die Anzahl erkannter Stereobilder. Seitenverhältnis, LUT samt Stärke, symmetrische Farbangleichung und Belichtung lassen sich unabhängig auswählen. StereoFine schreibt die gewählten Einstellungen in die Bilddateien mit Endung `.sfin`. Der Dialog zeigt den Fortschritt. Bei Abbruch bleiben bereits gespeicherte Änderungen erhalten. Gespeicherte Bildwerte haben Vorrang vor den Programmvorgaben. Fehlende Einstellungen folgen den aktuellen Vorgaben.

Unter **Ausrichtung** legt **Als Ordnerausrichtung speichern** Drehung, Spiegelung und L/R-Tausch des aktuellen Bildes als Ordnervorgabe in `_stereofine/orientation.json` ab. Ein Bild mit eigener Ausrichtung behält seine Einstellung.

Ohne gespeicherte Ordnervorgabe übernimmt ein Bild beim Blättern die Ausrichtung des zuletzt angezeigten Bildes im selben Ordner, sofern es keine eigene Ausrichtung hat. Bei der Stapelverarbeitung dient dafür die Ausrichtung des aktuell angezeigten Bildes als Vorgabe.

Beim Blättern hat das nächste Bildpaar Vorrang, gefolgt vom zuletzt angezeigten Paar, dem übernächsten Paar und älteren Bildern. Für Verlauf und Vorausladen zusammen nutzt StereoFine bis zu 10 % des beim Bildwechsel verfügbaren Arbeitsspeichers, höchstens 1 GiB. Ist der verfügbare Speicher unbekannt, gilt eine gemeinsame Grenze von 320 MiB. Bei **Start** verwendet StereoFine bereits geladene Originale weiter, sofern die Dateiprüfung keine Änderung feststellt.

Für das geometrisch korrigierte Bildpaar gilt eine eigene Speichergrenze nach derselben Regel. StereoFine prüft vor dem Zwischenspeichern, ob beide Halbbilder in voller Qualität hineinpassen. Beim Stapelexport teilt sich die Grenze auf die parallelen Aufträge auf. Reicht der Platz nicht aus, berechnet StereoFine die Korrektur bei Bedarf erneut. Die Originaldaten und die laufende Berechnung benötigen zusätzlichen Arbeitsspeicher.

Der Ansichtszoom verändert ausschließlich die Vorschau. Der Beschnittzoom bestimmt den ausgegebenen Bildausschnitt. Bei N/F stehen dieselben Werte wie im Status. Die Kreuze markieren die zugehörigen Bildstellen. Ein Fragezeichen kennzeichnet eine unsichere Punktposition. Ansichts- und Messmarkierungen bleiben in der Vorschau.

Quellen und Lizenzen der Looks: [CREDITS](assets/luts/CREDITS.md).

## Einstellungen und Sprache

**Standardeinstellungen** unter den Vorschauoptionen setzt die Programmeinstellungen zurück. Sprache, gewählter Ausgabeordner samt Ausgabemodus und Dialogpfade bleiben erhalten. Manuelle Bildkorrekturen werden mit `Strg+R` zurückgesetzt.

Globale Präferenzen werden in `settings.json` direkt bei der portablen Anwendung gespeichert. Bildbezogene Einstellungen gehören ausschließlich in `.sfin`.

Diagnosemeldungen stehen in `logs/stereofine.log`. StereoFine hält zwei ältere Kopien mit höchstens 2 MiB je Datei vor. Eigene Diagnoselogs, die seit mehr als 24 Stunden unverändert sind, werden beim Start entfernt.

**Nur Analyse** und **Nur Favoriten ausgeben** sind Job-Modi und werden nicht als Dauerzustand gespeichert.

Die Oberfläche kann zwischen Deutsch und Englisch umgeschaltet werden. StereoFine-Begriffe wie Affine, Vergence, Y-Polish und Deviation bleiben fachlich konsistent.

## Source und Build

Unter `Source/` liegen der Quellcode, die mitgelieferten Ressourcen und die Build-Dateien. `Source/SOURCE_COMMIT.txt` nennt den zugehörigen Git-Stand.

Build-Hinweise stehen in [BUILD_WINDOWS.md](BUILD_WINDOWS.md). Die dokumentierten historischen Analysebaselines stehen in [docs/VALIDATION.md](docs/VALIDATION.md).

## Lizenz

Der von Christoph Müller erstellte StereoFine-Sourcecode und die eigene Dokumentation stehen unter der **MIT-Lizenz**. Drittkomponenten bleiben ausdrücklich unter ihren jeweiligen eigenen Lizenzen.

Siehe `LICENSE.txt`, `THIRD_PARTY_NOTICES.md` und `licenses/`.
