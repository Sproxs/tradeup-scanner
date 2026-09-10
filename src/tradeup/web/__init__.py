"""Schritt 14c1/14c2 - `web/`: die Weboberflaeche, nach Bausteinen, Seite und Bildschirm.

Spezifikation: `docs/TASKS.md` Zeilen 14c1 (verhaltensneutraler Umbau von `webapp.py`, Befund
des 14b-Reviewers) und 14c2 (Kandidatenliste und Detail). Der Schnitt:

    html.py        HTML-Bausteine und die Inline-Stile des Entwurfs; kennt weder `viewmodel`
                   noch einen Bildschirm noch einen Pfad.
    layout.py      Das Geruest der Seite, die Kopfzeile mit den Reitern und die Pfade der
                   Bildschirme - das, was allen Bildschirmen gemeinsam ist.
    overview.py    Bildschirm 1 "Uebersicht" (Nutzerfluss 5).
    candidates.py  Bildschirm 2 "Kandidatenliste" samt ihrer Sortierung (Nutzerfluss 5).
    detail.py      Bildschirm 3 "Kandidaten-Detail" (Nutzerfluss 5, §1 bis §4).

Die Bildschirme kennen einander nicht; sie kennen `html.py`, `layout.py` und `viewmodel`.
Ueber Modulgrenzen wird nichts Privates importiert.

Die oeffentliche Flaeche der App bleibt `tradeup.webapp`: Transport, Routing und die
Konstanten, unter denen die Tests sie suchen. Dieses Paket exportiert nichts weiter; wer einen
Baustein braucht, importiert das Modul, in dem er steht.

Beruehrte Annahmen aus Anhang A: keine.
"""
