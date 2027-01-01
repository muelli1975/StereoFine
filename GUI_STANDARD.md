# StereoFine 1.6 · Entwicklungsstand

[Programmordner, Dokumentation und Prüfablauf](docs/standards/Gestaltungs-und-Bedienstandard_0.10.md#programmordner-und-projektstruktur)

Maßgeblich ist der [gemeinsame Gestaltungs- und Bedienstandard 0.10](docs/standards/Gestaltungs-und-Bedienstandard_0.10.md). Fassung 0.10 ergänzt gemeinsame Feldmaße, Checkboxen mit 2 px Radius, den neutralen Tooltip-Rahmen sowie Prüfungen für Abbruch, Menüs und Skalierungswechsel. Die Norm beschreibt das Ziel. Die folgenden lokalen Angaben dokumentieren den jeweiligen Umsetzungsstand. Die Kopfregel ordnet den Untertitel im breiten Kopf rechts neben dem Namen an, in schmalen Seitenleisten darunter. Die Regeln für Farben und Mausrad aus Fassung 0.8 gelten weiter. Vorhandene Scrollleistenpfeile sind hellgold, gesperrte Pfeile und Griffe bleiben grau. Schieberegler und Trennlinien bleiben unverändert. Die Version steht im Hauptfenster nur in der Systemtitelleiste im Format „Programmname – Version“.

## Ergänzung zu 0.10 · Abstände, Menüs und Ausgabeoptionen

Diese Regeln beschreiben die angestrebte Bedienung. Der Nachweis erfolgt je Programm und Paket.

### Verbindliche Reihenfolge der Ausgabeoptionen

Für alle elf Programme gilt die folgende Reihenfolge innerhalb der jeweiligen Auswahl. Funktionen ohne Unterstützung im aktuellen Programm oder Modus entfallen. Die Reihenfolge gilt auch für Zusammenfassungen, Dateinamenzusätze und die Tastaturnavigation. Eine Änderung der Listenposition darf weder Voreinstellungen noch gespeicherte Werte oder die Zuordnung zum Encoder ändern.

1. SBS, Anaglyph, Kreuzblick, Tiefenkarte, Wiggle, anschließend Dateinamen. In der Tricia-Reihe bietet ausschließlich SplatTricia Wiggle an. Bei Anaglyph stehen Farbe und Graustufen vor der Formatwahl. SBS beginnt mit JPEG 95, Anaglyph ist in Farbe mit JPEG 90 aktiviert. Kreuzblick ist ausgeschaltet und verwendet zunächst JPEG 90.
2. Fotos in der Reihenfolge JPEG 90 · 4:4:4, JPEG 95 · 4:4:4, PNG · 8 Bit, PNG · 16 Bit, TIFF · 8 Bit, TIFF · 16 Bit, AVIF, WebP Standard, WebP verlustfrei. In einem getrennten Qualitätsfeld folgt 95 auf 90. Eine 16-Bit-Farbausgabe setzt einen geprüften hochpräzisen Verarbeitungsweg voraus. Die 16-Bit-Graustufen einer Tiefenkarte sind davon unabhängig.
3. Animationen in der Reihenfolge MP4, GIF, AVIF, PNG-Bildfolge.
4. Im Hauptfenster folgen auf Eingabe und Ordnerwahl die Verarbeitung und Modellwahl, Bildgestaltung und Korrekturen, Ausgabe, Presets und Programmeinstellungen, Start und Fortschritt. Bereits zusammengehörige Bediengruppen und geschützte Statusbereiche erhalten. Eine einzelne Formatwahl bleibt direkt erreichbar. Mehrere zusammengehörige Ausgaben unter „Ausgabeoptionen …“ bündeln.
5. Unten links „Standardeinstellungen“, rechts „Abbrechen“ und „Übernehmen“. Die Rückkehr zum Standard wird erst nach Übernahme wirksam. Für das Verwerfen im Dialog gilt der neutrale Dialogstil. Einen laufenden Vorgang abzubrechen ist eine rote Aktion.

Beim Prüfen Laden und Speichern alter Presets, Standardwerte, die echte Reihenfolge in beiden Sprachen und die kodierten Dateien berücksichtigen. Keine zweite Fokuslinie zeichnen. Beim Tastaturfokus auf einem Button ersetzt eine gestrichelte 1-px-Linie den normalen Rand. Bei einem geöffneten Auswahlmenü ist das Tastaturziel die Zeile in der Liste.

### Abstände und Dialogposition

| Abstand bei 100 % | Verwendung | Konstante |
| --- | --- | --- |
| 4 px | Beschriftung über dem Feld oder eng verbundene Elemente | `GAP_LABEL` |
| 8 px | Benachbarte Aktionen und Zeilen derselben Gruppe | `GAP_CONTROL` |
| 12 px | Innenrand eines Bereichs oder Abstand zwischen Titel und Beschreibung | `INSET` |
| 16 px | Getrennte Funktionsgruppen | `GAP_SECTION` |

Den freien Raum zwischen sichtbaren Kanten genau einmal ansetzen. Bei beidseitigem Abstand entsprechend aufteilen. Feste Tk-Maße einmal skalieren. CustomTkinter erhält logische Maße. Die 6 px zwischen Feld und Tooltip gelten nur dort.

Bei programmeigenen Auswahlfeldern bleiben Feld, aufgeklappte Liste und hervorgehobene Zeile eckig. Die leichte Überlappung zwischen Hauptmenü und Untermenü erhalten. Die Übergänge mit Maus und Tastatur bis zum letzten Eintrag prüfen, einschließlich Öffnen nach links und nahe der Taskleiste. Die Checkbox behält ihren Radius von 2 px.

Für programmeigene „Ausgabeoptionen …“ gilt pro Dialog und Programmlauf die folgende Platzierung.

1. Vor dem ersten Einblenden die endgültige Größe bestimmen und den Dialog über dem aufrufenden Fenster zentrieren. Die nutzbare Arbeitsfläche beachten.
2. Nach dem Verschieben bei erneutem Öffnen die letzte gültige Position verwenden. Dies gilt auch nach Abbrechen oder Escape. Geänderte Optionen werden erst mit „Übernehmen“ wirksam.
3. Fehlt der Bildschirm oder passt das Fenster bei geänderter Skalierung nicht mehr, über dem aufrufenden Fenster neu zentrieren. Bildschirme mit negativem Ursprung gelten als gültig. Titelleiste und Aktionen müssen erreichbar bleiben.
4. Beim Programmende die Position verwerfen. Nach dem Neustart wieder zentrieren. Native Dateidialoge folgen weiterhin dem Betriebssystem.

Bei der Abnahme beide Sprachen, 100, 125 und 150 %, erneutes Öffnen, Neustart sowie zwei unterschiedlich skalierte Bildschirme prüfen. Automatische Prüfungen und noch ausstehende Praxisprüfungen getrennt ausweisen.

### F1-Bedienhilfen und Namensfelder

StereoFine ist die Referenz für den Zeilenabstand. Alle Maße gelten bei 100 % und werden einmal skaliert.

- Ein einzeiliger Eintrag belegt mindestens 30 px von Zeile zu Zeile (28 px reguläre Höhe und je 1 px Reserve). Bei 125 und 150 % sind das rund 38 und 45 px. Die tatsächliche Schrift darf mehr Platz beanspruchen. Mehrzeilige Einträge wachsen gemeinsam, die erste Textzeile bleibt dem Kürzel zugeordnet.
- Helle Abschnittstitel in Fettschrift, rechtsbündige hellgoldene Kürzel und linksbündige helle Erklärungen in der regulären Schrift (13 px bzw. vergleichbare Systemschrift). 4 px unter dem Abschnittstitel, 8 px zwischen benachbarten Bereichen, 12 px Innenrand links und rechts, 16 px zwischen Kürzel und Erklärung sowie für den Gruppenwechsel einschließlich Trennlinie.
- Die Breite nach den angezeigten Texten bemessen. Kurze Hilfen bleiben kompakt. Zusammengehörige Tasten und Bezeichnungen wie „Bild ab“ möglichst ganz lassen. Erst zwischen Alternativen umbrechen. Bei Platzmangel ganze Gruppen untereinander anordnen und vertikales Scrollen ermöglichen.
- Für Prompt- und Presetnamen in Dreamhild und RestoRenate 400 px nutzbare Feldbreite anstreben und mindestens 28 px Höhe vorsehen. Auf schmalen Bildschirmen die Breite begrenzen. Die Breite begrenzt die Zeichenanzahl nicht.
- In Deutsch und Englisch bei 100, 125 und 150 % die tatsächliche Geometrie, Umbrüche, Sichtbarkeit der letzten Zeile und die Bedienung mit Tastatur prüfen.

## Geltungsbereich und Nachweise

- Die [lokale Normfassung 0.10](docs/standards/Gestaltungs-und-Bedienstandard_0.10.md) entspricht dem [festen Stand in StereoFine](https://github.com/muelli1975/StereoFine/blob/ba56867b165527c1e185a07ed65174cffac12595/docs/standards/Gestaltungs-und-Bedienstandard_0.10.md). Die Git-Dateikennung lautet `d1de875d018e0906c4fb5c2b213971f645fbaa64`. Der Abgleich funktioniert ohne Netzwerk.
- Die Konstante `STANDARD` in [`ui_standard.py`](src/stereofine/ui_standard.py) nennt die Fassung des gemeinsamen Tk-Bausteins. Für Kopfzeilen und das Anwendungsfenster ist der jeweilige Aufrufer zuständig.
- Der lokale CustomTkinter-Adapter in [`stereofine/ui_ctk.py`](src/stereofine/ui_ctk.py) setzt die Interaktion für zusammengesetzte Felder um. Die lokale Prüfsumme in `tests/test_ui_standard.py` erfasst seine programmspezifische Fassung.
- Die Windows-Messung 0.5 prüft in der Messfassung zusätzliche interne Zustände. Die reguläre Fassung wird von außen auf Fensterstart, Bedienung und Schließen geprüft. Maßgeblich sind die tatsächlich ausgeführten Fälle mit Archivprüfsumme. Eine bestandene Quellprüfung lässt noch keine Aussage über den Paketstart zu.
- `python tests/test_ui_actions.py` prüft Normkopie, Baustein, Pflichtaktionen und Gegenproben. Bei einer neuen Fassung Referenz, lokale Kopie und Prüfwerte gemeinsam aktualisieren. Vor dem Austausch die unten aufgeführten Besonderheiten am Programm nachprüfen.

## Besonderheiten und Prüffälle

Die zusätzliche Höhe kommt dem mittleren Bereich der Seitenleiste zugute. Beim Wechsel von Start zu Abbrechen bleibt die Schaltfläche an derselben Stelle. LUT-Vorschau und bestätigte Auswahl müssen unabhängig voneinander funktionieren.

Unter Linux kann Tk für das Warnzeichen eine Emoji-Schrift einsetzen und die Breite falsch messen. Nur in diesem Fall verwendet die Warnzeile nach Möglichkeit DejaVu Sans. Die Schrift bleibt 12 px fett und beide Zeilen zusammen bleiben 36 px hoch. Der Test `tests/gui_status_compact.py` prüft auch die Breite des Warnzeichens.

## Zuständigkeiten bei der Bedienung

Die Anwendung steuert die Verfügbarkeit und Beschriftung. Der Adapter in `ui_ctk.py` zeichnet die Zustände aus `ui_standard.colors`. Die Maße sind logische Pixel. `Standard04Keys` behandelt Leertaste, Eingabe und Eingabe am Nummernblock vor den Klassenbindungen. Gedrückthalten darf die Aktion nur einmal auslösen.

| Element | Aufruf und Maße | Sperren und Ausnahmen |
| --- | --- | --- |
| Start oder Abbrechen | `_on_primary_action`, Höhe 42 | Ohne Quelle gesperrt. Bei Verarbeitung wechselt dieselbe Taste zur Rolle Gefahr. Während des Abbruchs bleibt sie gesperrt |
| Speichern | `save_current_result`, Höhe 36 | Neutral. Nur für ein geladenes Einzelbild ohne laufenden Auftrag |
| Bedienhilfe | F1 oder Taste mit 112 × 28 | Escape schließt die Hilfe und gibt den Fokus zurück |
| Auswahlkästchen | 24 × 24 und anklickbare Beschriftung | Bei reiner Analyse entfällt die Favoritenoption. Graustufen benötigen die Anaglyphenausgabe |

Status und Aktionszeile müssen auch bei geringer Höhe stehen bleiben. Nach Tab und Umschalt+Tab das Ziel in der scrollbaren Seitenleiste neu orten. Das Mausrad unter X11 darf nur den vorgesehenen Bereich bewegen.

Die Prüfung `tests/startup_profile.py` verwendet ein separates Diagnosepaket. Sie prüft die Zahl der Startbildberechnungen und Zustandswechsel sowie die Pixel vor und nach dem Verkleinern. Die Startzeit der normalen EXE separat messen.

## Gemeinsamer Windows-Paketvergleich

`tests/desktop_costs.py` prüft ausgewählte Anwendungen ohne eigenen Vergleich der Dialogkosten. `tests/package_sources.py` ermittelt die zugehörigen Archive. Nur beide verifizierten Pakete desselben Auftrags bei 96 DPI auf demselben Desktop vergleichen. Jeder Dialog benötigt einen sichtbaren Hover, den erwarteten Titel, Escape und die Rückkehr zum Hauptfenster. Die Zeiten schließen den Messaufwand ein. Die Messung der Prozesslast und des Arbeitsspeichers bezieht sich auf den Hauptprozess. Für den Kaltstart und für die Verarbeitung gelten die eigenen Pakettests.

Mit `[identity-test]` und der Nummer des ursprünglichen Paketlaufs lassen sich die drei nativen Inventare im Entwicklungszweig erneut prüfen. Die Prüfung verknüpft Archiv, Startdatei und Quellstand mit dem jeweiligen erfolgreichen Paketauftrag. Separate Bedienprüfungen behalten ihr eigenes Ergebnis.

## Prüfung der Dialoge und Pakete

Vor dem Einblenden müssen Dialogtasten dieselben Maße anfordern wie im sichtbaren Fenster. Die Tasten der Hauptanwendung verwenden die gemeinsame Tastatursteuerung. Eigenständig geöffnete Dialoge behalten die lokale Steuerung.

Mit `[startup-test] LAUFNUMMER SHA256` lassen sich die ersten sichtbaren Bilder und die sofortige Tab-Reaktion getrennt mit wechselnder Skalierungsreihenfolge am selben regulären ZIP-Archiv prüfen.

Beim erneuten Öffnen eines Dialogs darf eine weitere Taste den bereits eingerichteten Stil im selben Tk-Thema nicht neu konfigurieren. Die Maße, die Schriften und die sichtbaren Zustände müssen sich mit denen der ersten Taste decken.

## Wartung

Die lokalen Module [ui_standard.py](src/stereofine/ui_standard.py), [ui_ctk.py](src/stereofine/ui_ctk.py), [ui_sidebar.py](src/stereofine/ui_sidebar.py) ermöglichen den Offline-Betrieb. [Die gemeinsamen Tests](tests/test_ui_standard.py) prüfen den festgelegten Quellstand und die Interaktion mit Tk. Für die grafischen Tests wird eine aktive Anzeige benötigt.

Änderungen an den gemeinsamen Regeln zuerst in der zentralen Referenz dokumentieren. Bei einer Übernahme die Module mit dem gemeinsamen Stand vergleichen, Prüfsummen abgleichen und die Bedienung am jeweiligen Programm prüfen.

## Abnahme vor einer Veröffentlichung

Abschnitt 9 der Referenz gilt auch für diese Fassung. Am fertigen Paket den ersten sichtbaren Fensteraufbau und wiederholt geöffnete Dialoge prüfen. Auf Deutsch und Englisch die längste mitgelieferte Auswahl geöffnet und geschlossen messen. Mit Full HD bei 100 %, 125 % und 150 % beginnen. Maus, Tab in beiden Richtungen, Eingabetasten, laufende Aufträge und Abbruch prüfen. Die automatisierten Quelltests decken nur einen Teil dieser Abnahme ab.

### Offener Befund zur Windows-Startposition

Windows kann ein Hauptfenster trotz passender Größe beim gestaffelten Öffnen teilweise über den Arbeitsbereich hinaus platzieren. Die Position bleibt vollständig dem Betriebssystem überlassen. Die Startprüfung protokolliert den unveränderten Rahmen und meldet Überstände. Übergröße, nicht erreichbare Titelleisten, instabile Abmessungen oder überstehende Dialoge bleiben Fehler. Nur der getrennte Bedienungstest darf sein eigenes Fenster vor den Mausklicks ohne Größenänderung in die Arbeitsfläche verschieben.
