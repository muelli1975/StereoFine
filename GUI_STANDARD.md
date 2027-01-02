# StereoFine 1.6 · Entwicklungsstand

[Programmordner, Dokumentation und Prüfablauf](docs/standards/Gestaltungs-und-Bedienstandard_0.18.md#programmordner-und-projektstruktur)

Maßgeblich ist der [gemeinsame Gestaltungs- und Bedienstandard 0.18](docs/standards/Gestaltungs-und-Bedienstandard_0.18.md). Er enthält die Regeln für Ausgabeprofile, Abstände, Bedienhilfen, Vorschau und Fensterstart. Die folgenden Nachweise sind versionsgebunden.

## Geltungsbereich und Nachweise

- [Startgeschwindigkeit und Bedienbarkeit](docs/standards/Gestaltungs-und-Bedienstandard_0.18.md#startgeschwindigkeit-und-bedienbarkeit) gelten für die Paketprüfung. Für alle geöffneten Menüs gilt [Variante A](docs/standards/Gestaltungs-und-Bedienstandard_0.18.md#native-menüs-variante-a). Die Regeln für die getrennte [Eingabe und Ausgabe](docs/standards/Gestaltungs-und-Bedienstandard_0.18.md#eingabe-und-ausgabe) und [ExifTool und Bildmetadaten](docs/standards/Gestaltungs-und-Bedienstandard_0.18.md#exiftool-und-bildmetadaten) bleiben bestehen. Fassung 0.16 legt die beiden Varianten für [Status und Fortschritt](docs/standards/Gestaltungs-und-Bedienstandard_0.18.md#status-und-fortschritt) fest. Fassung 0.15 ergänzt die [Rückmeldung direkt am Auslöser](docs/standards/Gestaltungs-und-Bedienstandard_0.18.md#rückmeldung-direkt-am-auslöser). Weiterhin gelten die Regeln für den [sichtbaren Tastaturfokus](docs/standards/Gestaltungs-und-Bedienstandard_0.18.md#sichtbarer-tastaturfokus) und die [Sicherheitsabfrage beim Zurücksetzen](docs/standards/Gestaltungs-und-Bedienstandard_0.18.md#sicherheitsabfrage-beim-zurücksetzen). Der Tk-Baustein 0.18 bündelt Menüfarben und Auswahlzeichen.

- Die [lokale Normfassung 0.18](docs/standards/Gestaltungs-und-Bedienstandard_0.18.md) entspricht dem festen Stand in StereoFine (Commit `78209c7eee2a6316dc1345de2f730cd257e7cc18`). Die Git-Dateikennung lautet `7f51aba5e1a486b8cf0d0396dcc9bd83e749d094`. Der Abgleich funktioniert ohne Netzwerk.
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
