# StereoFine 1.6 · Entwicklungsstand

Maßgeblich ist der [gemeinsame Gestaltungs- und Bedienstandard 0.8](https://github.com/muelli1975/StereoFine/blob/3cc0e1319019cc9dc81a7248f369dadfadc6291d/docs/Gestaltungs-und-Bedienstandard_0.8.md). Fassung 0.8 ergänzt die Regeln für Pfeile, Scrollleisten, Symbolbuttons und das Mausrad an Zahlenfeldern. Vorhandene Scrollleistenpfeile sind hellgold, gesperrte Pfeile und Griffe bleiben grau. Schieberegler und Trennlinien bleiben unverändert. Die Version steht im Hauptfenster nur in der Systemtitelleiste im Format „Programmname – Version“.

## Besonderheiten und Prüffälle

Die zusätzliche Höhe kommt dem mittleren Bereich der Seitenleiste zugute. Beim Wechsel von Start zu Abbrechen bleibt die Schaltfläche an derselben Stelle. LUT-Vorschau und bestätigte Auswahl müssen unabhängig voneinander funktionieren.

Unter Linux kann Tk für das Warnzeichen eine Emoji-Schrift einsetzen und die Breite falsch messen. Nur in diesem Fall verwendet die Warnzeile nach Möglichkeit DejaVu Sans. Die Schrift bleibt 12 px fett und beide Zeilen zusammen bleiben 36 px hoch. Der Test `tests/gui_status_compact.py` prüft auch die Breite des Warnzeichens.

## Wartung

Die lokalen Module [ui_standard.py](stereofine/ui_standard.py), [ui_ctk.py](stereofine/ui_ctk.py), [ui_sidebar.py](stereofine/ui_sidebar.py) ermöglichen den Offline-Betrieb. [Die gemeinsamen Tests](tests/test_ui_standard.py) prüfen den festgelegten Quellstand und die Interaktion mit Tk. Für die grafischen Tests wird eine aktive Anzeige benötigt.

Änderungen an den gemeinsamen Regeln zuerst in der zentralen Referenz dokumentieren. Bei einer Übernahme die Module mit dem gemeinsamen Stand vergleichen, Prüfsummen abgleichen und die Bedienung am jeweiligen Programm prüfen.

## Abnahme vor einer Veröffentlichung

Abschnitt 9 der Referenz gilt auch für diese Fassung. Am fertigen Paket den ersten sichtbaren Fensteraufbau und wiederholt geöffnete Dialoge prüfen. Auf Deutsch und Englisch die längste mitgelieferte Auswahl geöffnet und geschlossen messen. Mit Full HD bei 100 %, 125 % und 150 % beginnen. Maus, Tab in beiden Richtungen, Eingabetasten, laufende Aufträge und Abbruch prüfen. Die automatisierten Quelltests decken nur einen Teil dieser Abnahme ab.
