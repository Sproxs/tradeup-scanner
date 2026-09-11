"""Schritt 14a - `viewmodel.py`: das gemeinsame Anzeigemodell (Nutzerfluss Schritt 5).

Spezifikation: docs/PLAN.md "Nutzerfluss" Schritt 5 (die Anzeigeliste ist die Spezifikation),
0.1 (`max_repeats`), 3.4 ("Was nicht im Universum ist, wird nicht gescannt - das steht
sichtbar in der App"), 3.5 (Markierung geteilter Listings), 2.3 v7.1 #19 (`float_unknown`),
Anhang A1 (5er-Pfad nur Paper-Trading) und `design/README.md` (Bildschirme 1-3).

Plan-Wortlaut, der hier umgesetzt wird
======================================

    5. Anzeige:   sortiert nach EV absteigend, je Kandidat:
                  - die n konkreten Inputs: Skin, exakter Float, norm_i, Preis,
                    Listing-Link, Weg
                  - Status: exakt (alle Floats bekannt) oder geplant (Float-Budget je
                    offenem Slot)
                  - Outcome-Tabelle: Skin, exakter outFloat_o, Wear, P(o), sell(o),
                    Gewinn/Verlust
                  - C_in, churn_cost, C_total, EV, ROI, HitRate, T_beschaffung,
                    max_repeats, Alter der Preisdaten
                  - Markierung, wenn ein Input-Listing auch in einem anderen angezeigten
                    Kandidaten steckt (siehe 3.5)

3.4: "Was nicht im Universum ist, wird nicht gescannt - das steht sichtbar in der App."

0.1: "`max_repeats = min(Beschaffbare Inputs / n, V_30d(Output) / repeat_divisor)` mit
`repeat_divisor` Default 3. Obergrenze, keine Zusage; wird angezeigt."

Umfang von Schritt 14a
======================

Uebersicht und Kandidaten - alles, was `cli.py` heute schon kennt: `max_repeats`, Alter der
Preisdaten, `skipped`, `budget_exhausted`, `requests_used`, Inputs und Outcome-Zeilen, dazu
das Universum aus 3.4 (`collection_ids`, `inputs_in_universe`, `outcomes_in_universe`).
NICHT dabei (Schritte 14c2/14e/14f): Beschaffungs-Zeitleiste, Rechenweg, Warnungen,
30-Tage-Preisverlauf, verworfene Kandidaten. Fuer diese vier gibt es auch keinen leeren
Platz im Modell: welche Felder sie brauchen, steht weder im Plan noch in `search`/`pipeline`
fest, und ein geratenes Feld waere eine Aussage (CLAUDE.md "nie schaetzen").
Kein HTML: das Modell ist reine Daten - es rechnet nichts nach, es zeigt an.

Zwei Zielformate
================

Terminal und Weboberflaeche sind zwei Zielformate. Die Textausgabe der CLI (Schritt 13b)
bleibt beim englischen Format ("13.67 %") und formatiert weiter selbst; das Modell liefert
die deutsche Anzeige ("13,67 %") fuer die Weboberflaeche. Dass es dadurch zwei
Prozent-Formatierer gibt, ist gewollt und kein Versehen: `tests/test_step13b_cli.py` ist
gepinnt und wird nicht geaendert (CLAUDE.md); aus `cli.py` wandern nur Werte und der
JSON-Weg hierher (Festlegung G).

Signaturen
==========

    build(scan, request, now, conn) -> ScanView
    json_payload(view) -> dict: das Dokument von `cli --json` (Entscheidung 4)
    euro(cent) -> str; signed_euro(cent) -> str; percent(value) -> str
    fraction_text(value) -> str; dash(value) -> str; age_text(minutes) -> str
    budget_text(used, limit) -> str: "<verbraucht> / <Nenner>" (3.4; oeffentlich seit 14d3)
    ScanView, CandidateView, InputView, OutcomeView, SkippedView (frozen dataclasses)
    EM_DASH, FLOAT_UNKNOWN, PAPER_TRADING_NOTE: str
    PRICE_AGE_NOTICE, PRICE_AGE_WARN: str - die zwei Stufen des Preisalters (N2)
    PRICE_AGE_MESSAGES: dict[str, str] - je Stufe der Wortlaut mit Platzhalter `{age}`
    PRICE_AGE_SHORT: dict[str, str] - je Stufe das kurze Wort fuer eine Zeile (N4)
    _params() -> dict: einziger Zugriff des Moduls auf params.yaml.

Entscheidungen des Teamleiters (verbindlich fuer Schritt 14a)
============================================================

1.  Zweistufig: Wert und Anzeige sind getrennt. Jedes Feld, das eine Zahl traegt, behaelt
    den exakten Wert (`int` Cent, `Fraction`) UND bekommt einen fertigen Text. Namensregel:
    `x` ist der Wert, `x_text` die Anzeige. Beispiel: `roi: Fraction`,
    `roi_text: "13,67 %"`, `roi_exact_text: "4706/34425"`.
2.  Formatierung deutsch wie im Entwurf: Geld `"114,75 €"`, Prozent mit Komma und zwei
    Stellen, Brueche als `"p/q"`. Fehlwerte als Geviertstrich U+2014, nie 0. Die
    Formatierer sind oeffentlich (`euro`, `signed_euro`, `percent`, `fraction_text`,
    `dash`), damit 14b-14f sie mitbenutzen.
3.  Kein `float` im Modell, nirgends - auch nicht fuer `norm`, `outFloat` und das
    Float-Budget. Die Engine-Floats stehen als `str` darin (CLAUDE.md: "Floats von Skins
    werden als `str` gespeichert ... nie runden, nie kuerzen"); `str(x)` eines float64 ist
    verlustfrei und laesst sich mit `float()` zurueckholen.
4.  `cli --json` baut auf dem Modell auf und bleibt feldgleich: `json_payload` liefert genau
    das Dokument, das `cli.py` in Schritt 13b schreibt. `tests/test_step13b_cli.py` wird
    nicht geaendert und bleibt gruen. Ein zweiter, stringbasierter Payload entsteht erst,
    wenn Schritt 14b ihn wirklich braucht - jetzt nicht vorbauen.
5.  `build(scan, request, now, conn) -> ScanView`; `conn` nur fuer das Alter der Preisdaten
    aus `api_cache`. `params.yaml` liest das Modul selbst (`repeat_divisor`).

Nachtrag (vom Teamleiter erst in der Implementierungsphase freigegeben)
======================================================================

N1. Das Modell nennt das Universum (3.4): `collection_ids` (sortierte Schluessel aus
    `universe.collections`), `inputs_in_universe` und `outcomes_in_universe` aus dem
    `BuildResult`, jeweils mit Anzahl und Anzeigetext. Die Statuszeile des Entwurfs zeigt
    davon "n Collections" (design/Tradeup Scanner.dc.html, `statusCells`). Das ist keine
    der fuenf urspruenglichen Entscheidungen, sondern eine spaetere Freigabe.
N2. Schritt 14c3 (v7.1 #24): das Alter der Preisdaten wird nicht nur angezeigt, sondern
    bewertet. `CandidateView.price_age_level` traegt die Stufe - `PRICE_AGE_NOTICE` ab
    `price_age_notice_min`, `PRICE_AGE_WARN` ab `price_age_warn_min` (Grenzen
    einschliesslich, die Warnstufe gewinnt), sonst `None`. Ohne Cache-Eintrag gibt es keine
    Stufe (`price_age_min is None` -> `price_age_level is None`); eine behauptete Stufe waere
    geschaetzt. Die Stufe ist reine Anzeige: `sell(o)`, EV, ROI, HitRate und die Reihenfolge
    bleiben unberuehrt, und `json_payload` bleibt feldgleich (Schritt 13b). Sie gehoert ins
    Modell, weil "der Preis ist alt" eine Aussage ueber das Scanergebnis ist und nicht ueber
    eine Oberflaeche: `web/` liest `params.yaml` nicht.
N3. Schritt 14c5: der Wortlaut zu den beiden Stufen (`PRICE_AGE_MESSAGES`) liegt seit dem
    Schritt hier statt privat in `web/detail.py` - die Kommandozeile nennt die Stufe seither
    auch, und derselbe Satz darf nicht zweimal geschrieben stehen. Der Wortlaut selbst hat
    sich beim Umzug nicht geaendert; er gehoert zum Modell wie `PAPER_TRADING_NOTE`.
N4. Schritt 14d1 (3.4): das Modell traegt den Nenner des Anfragebudgets
    (`requests_limit`, `requests_limit_text`) und den fertigen Text "<verbraucht> / <Nenner>"
    (`requests_budget_text`, Schreibweise des Entwurfs "184 / 600"). Die Zahl kommt aus
    `pipeline.BuildResult` - dem Budget, das der Scan wirklich benutzt hat - und wird hier
    nicht aus `params.yaml` nachgerechnet: sonst liefen Anzeige und Wirklichkeit auseinander,
    sobald jemand die Parameter zwischen Scan und Anzeige aendert. Ohne Nenner steht der
    Geviertstrich; `requests_used_text` bleibt die blosse Zahl, weil die Kommandozeile damit
    "Anfragen: <n>" schreibt (Schritt 13b).
    Dazu `budget_state_text` ("aufgebraucht"/"nicht aufgebraucht", Wortlaut des Entwurfs)
    neben `budget_exhausted_text` ("ja"/"nein", der Vertrag der Kommandozeile aus 13b und der
    Warnungszeile im Detail): zwei Woerter fuer zwei Leser. Beide Texte entstehen aus
    demselben `budget_exhausted` und koennen darum nie widersprechen - es sind zwei
    Schreibweisen einer Aussage, nicht zwei Quellen.
    Das kurze Wort je Altersstufe (`PRICE_AGE_SHORT`) steht aus demselben Grund hier wie der
    lange Satz: es ist ein Wortlaut des Modells, und der lange Satz wird aus ihm gebaut.
    `json_payload` waechst dabei um genau ein Feld (`requests_limit`, die Zahl): der Nenner
    ist eine Aussage des Scans und gehoert damit in den maschinellen Weg - Entscheidung 4
    ("feldgleich mit Schritt 13b") bleibt sonst unberuehrt, kein `*_text` wandert hinein.

Festlegungen dieses Moduls (aus dem Test heraus begruendet)
==========================================================

A.  `euro(cent)` nimmt nur `int` (Cent). Ein `float` ist ein Fehler (`TypeError`), kein
    gerundeter Betrag - Geld ist nie ein float (CLAUDE.md). Tausendertrennzeichen ist der
    Punkt wie bei `toLocaleString("de-DE")` im Entwurf: `1234567 -> "12.345,67 €"`.
B.  `percent` rundet den exakten Bruch kaufmaennisch (ROUND_HALF_UP ueber `Decimal`), nicht
    den float64 daraus: `Fraction(1, 32)` sind exakt 3,125 % und damit `"3,13 %"`; ueber
    `format(float(x), ".2%")` kaeme `"3.12%"` heraus (Rundung zur geraden Ziffer auf dem
    binaeren Naeherungswert). Der Prozentwert ist reine Anzeige; daneben steht immer der
    exakte Bruch.
C.  `fraction_text` ist der gekuerzte Quotient, ohne Nenner 1: `Fraction(2) -> "2"`,
    `Fraction(4706, 34425) -> "4706/34425"`. Das ist derselbe Text, den `str(Fraction)`
    liefert, und derselbe, den `cli --json` schreibt.
D.  `signed_euro` traegt bei positiven Betraegen ein "+", bei negativen das Minus aus
    `euro`, bei 0 kein Vorzeichen. Gewinn/Verlust je Outcome ist
    `effective_sell_cent - c_total_cent` (Definitionen: Break-even ist kein Treffer).
E.  Reihenfolge: das Modell sortiert nicht. `search` liefert nach EV absteigend
    (Nutzerfluss 5); ein zweites Sortieren waere eine zweite Meinung. `best` ist der erste
    Kandidat, ohne Kandidaten `None`.
F.  Das Modell haelt keine Objekte aus `search`/`pipeline`, sondern nur Zahlen, Text und
    eigene Dataclasses. Sonst haengen an ihm die Engine-Floats (`avg_norm`, `out_float`)
    und Entscheidung 3 waere durch die Hintertuer verletzt.
G.  Die Textausgabe der CLI bleibt, wo sie ist (siehe "Zwei Zielformate"). Aus `cli.py`
    wandern `_View`, `_max_repeats`, `_price_age_min`, `_target_market_hash_name` und die
    `_json_*` hierher; die Zeilenbauer `_input_line`/`_outcome_line` bleiben dort, weil sie
    das CLI-Textformat sind und die Weboberflaeche sie nicht benutzt.
H.  `json_payload` ist die Serialisierungsgrenze, nicht das Modell: dort stehen `norm`,
    `out_float` und `float_budget_per_slot` weiter als JSON-Zahl, weil Schritt 13b genau
    das festhaelt (Entscheidung 4). `float(str(x))` holt den Wert verlustfrei zurueck.
I.  Namen: `market_hash_name` je Outcome und `target_market_hash_name` je Kandidat stammen
    aus `universe.skins` bzw. `pipeline.gold_market_hash_name`. Ohne Stammdaten bleibt der
    Name `None` und der Text ein Geviertstrich, nie ein geratener Name. Dasselbe gilt fuer
    `skin_name` eines Inputs.
J.  (14c4) `age_text(minutes)` schreibt ein Alter in ganzen Minuten lesbar: exakte Zerlegung
    in Tage, Stunden und Minuten, gezeigt von der groessten vorkommenden Einheit bis zur
    kleinsten, die nicht 0 ist, Einheiten dazwischen bleiben stehen ("45 min", "1 h 30 min",
    "1 d 0 h 5 min", "2 d 16 h 30 min"). So wird nicht gerundet und der Text laesst sich
    zurueckrechnen; ein negatives Alter behaelt sein Vorzeichen. Er ist oeffentlich, weil
    `web/overview.py` dasselbe Alter fuer den Scan zeigt - zwei Schreibweisen auf einer
    Seite waeren schlimmer als eine unlesbare. Das Wort "alt" gehoert dem Aufrufer und
    steht nur an `price_age_text`.

Zahlen im Modul
===============

Jede Zahl kommt aus params.yaml (`repeat_divisor`, `target_wears` und seit N2 die beiden
Schwellen `price_age_notice_min`, `price_age_warn_min`); im Code stehen nur die strukturellen
0 und 1 (Vorzeichenvergleich, erster Slot, erster Kandidat, eine Minute) und die
Formatkonstanten der Anzeige: `_BASE` (Dezimalbasis), `_CENT_DECIMALS` (ein Euro hat
zwei Nachkommastellen) und `_PERCENT_DECIMALS` (Prozent mit zwei Nachkommastellen,
Entscheidung 2). Beides sind Anzeigeformate, keine Stellschrauben der Rechnung.

Dazu seit 14c4 die Einteilung der Uhr als `timedelta`: `_MINUTE`, `_HOUR` und `_DAY`
(Festlegung J). Die 60 und die 24 darin sind Einheiten und keine Stellschrauben - sie stehen
darum nicht in `params.yaml`, so wenig wie die eine Minute, in der das Alter schon bisher
gemessen wird.

Der Nenner des Anfragebudgets (N4) ist keine Zahl dieses Moduls: keiner der beiden Parameter,
aus denen 3.4 ihn bildet, wird hier gelesen. Er kommt fertig aus `BuildResult.requests_limit`
und wird nur geschrieben.

Beruehrte Annahmen aus Anhang A: A1 (Paper-Trading-Hinweis am 5er-Kandidaten). Sonst keine.
"""
from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass
from datetime import datetime, timedelta
from decimal import ROUND_HALF_UP, Decimal, localcontext
from fractions import Fraction
from typing import Any

from tradeup import db, params, pipeline, search, steam_client, wear

EM_DASH = "—"
"""Fehlwert in der Anzeige (Entscheidung 2); nie eine 0 - eine 0 waere eine Aussage."""

FLOAT_UNKNOWN = "float_unknown"
"""2.3 v7.1 #19: Outcome ohne Float-Range - "`outFloat_o` entfaellt"."""

PAPER_TRADING_NOTE = "nur Paper-Trading (A1)"
"""A1: "Bis verifiziert: 5er-Pfad nur im Paper-Trading" - steht an jedem 5er-Kandidaten."""

PRICE_AGE_NOTICE = "price_age_notice"
"""#24: ab `price_age_notice_min` - der Preis waere bei einem Scan jetzt neu geholt worden."""

PRICE_AGE_WARN = "price_age_warn"
"""#24: ab `price_age_warn_min` - aelter als die Haltefrist, die er bewerten soll."""

PRICE_AGE_SHORT = {
    PRICE_AGE_NOTICE: "Hinweis",
    PRICE_AGE_WARN: "Warnung",
}
"""Je Stufe ein kurzes Wort (v7.1 #24, Schritt 14d1): der Zusatz an einer Zeile oder Kachel.

Uebersicht und Liste zeigen die Stufe an vielen Zeilen; dort ist fuer den ganzen Satz aus
`PRICE_AGE_MESSAGES` kein Platz - er gehoert in den Warnungsblock des Details. Kurze und lange
Fassung duerfen darum nicht auseinanderlaufen: der lange Satz derselben Stufe beginnt mit
genau diesem Wort. Er wird nicht aus ihm zusammengesetzt, sondern steht als ein Literal da -
`tests/test_step14c5_cli_preisalter.py` misst den Wortlaut an den Zeichenkettenliteralen des
Syntaxbaums, damit keine Kopie des Satzes irgendwo sonst entsteht. Dass beide zusammenpassen,
sichert `tests/test_step14d1_budget.py` zu (`PRICE_AGE_MESSAGES[level].startswith(word)`).
"""

PRICE_AGE_MESSAGES = {
    PRICE_AGE_NOTICE: (
        "Hinweis: der Preis des Ziel-Outcomes ist {age} — Schwelle price_age_notice_min "
        "erreicht; ein Scan würde ihn jetzt neu holen (#24). sell(o) und EV bleiben "
        "unverändert."
    ),
    PRICE_AGE_WARN: (
        "Warnung: der Preis des Ziel-Outcomes ist {age} — Schwelle price_age_warn_min "
        "erreicht; er ist älter als die Haltefrist, die er bewerten soll (#24). sell(o) und "
        "EV bleiben unverändert."
    ),
}
"""Je Stufe des Modells ein Wortlaut (v7.1 #24); das Alter selbst kommt als `price_age_text`.

Ein Wortlaut, ein Ort (Schritt 14c5): `web/detail.py` und `cli.py` lesen beide von hier, sonst
liefen die zwei Wege beim naechsten Umbau auseinander. Der einzige Platzhalter `{age}` nimmt
`price_age_text`. Unterhalb der ersten Schwelle traegt der Kandidat keine Stufe und es gibt
keinen Satz; ohne Cache-Eintrag ebenso wenig, dort bleibt es beim Geviertstrich.
"""

_BASE = 10
"""Basis der Dezimalanzeige (Formatkonstante, siehe "Zahlen im Modul")."""

_CENT_DECIMALS = 2
"""Nachkommastellen des Euro: Betraege sind Cent als `int` (Festlegung A)."""

_PERCENT_DECIMALS = 2
"""Nachkommastellen der Prozentanzeige (Entscheidung 2, Festlegung B)."""

_CENT_PER_EURO = _BASE ** _CENT_DECIMALS
"""100 Cent sind ein Euro; geteilt wird nur fuer die Anzeige, nie fuer die Rechnung."""

_PERCENT_OF_ONE = _BASE ** _CENT_DECIMALS
"""100 % sind 1 ("per centum") - derselbe Faktor wie Cent je Euro, nicht die Stellenzahl."""

_PERCENT_EXPONENT = Decimal(1).scaleb(-_PERCENT_DECIMALS)
"""Zielstelle von `quantize`: 0,01 (Festlegung B)."""

_ZERO_DIGIT = "0"
"""Fuellzeichen der Cent-Stellen: "0,05 EUR" hat eine fuehrende Null (Festlegung A)."""

_GROUP_SEPARATOR = "."
"""Tausendertrennzeichen der deutschen Anzeige (Festlegung A)."""

_GROUP_FORMAT = ","
"""Trennzeichen, das Pythons Zahlenformat setzt; die Anzeige tauscht es aus."""

_DECIMAL_POINT = "."
"""Dezimaltrenner, den `Decimal` schreibt; die Anzeige tauscht ihn aus."""

_DECIMAL_SEPARATOR = ","
"""Dezimaltrenner der deutschen Anzeige (Entscheidung 2)."""

_EURO_SIGN = "€"
"""Waehrungszeichen, mit Abstand hinter dem Betrag - wie im Entwurf."""

_PERCENT_SIGN = "%"
"""Prozentzeichen, mit Abstand hinter der Zahl - wie im Plan geschrieben."""

_PLUS = "+"
"""Vorzeichen positiver Betraege in `signed_euro` (Festlegung D)."""

_MINUS = "-"
"""Vorzeichen negativer Betraege; die 0 bekommt keines (Festlegung D)."""

_FIXED_POINT = "f"
"""Festkommaformat des gerundeten `Decimal` - nie Exponentialschreibweise."""

_SHARED_SEPARATOR = ", "
"""Trennung der geteilten Listing-Ids (3.5)."""

_YES = "ja"
"""Anzeige von `budget_exhausted = True` (3.4)."""

_NO = "nein"
"""Anzeige von `budget_exhausted = False` (3.4)."""

_BUDGET_GONE = "aufgebraucht"
"""Zustand des Budgets im Wortlaut des Entwurfs (`statusCells`, Kachel "Budget")."""

_BUDGET_LEFT = "nicht aufgebraucht"
"""Der Entwurf woertlich: `{ label: "Budget", value: "nicht aufgebraucht" }` (N4)."""

_BUDGET_SEPARATOR = " / "
"""Schreibweise des Entwurfs fuer Verbrauch und Nenner: "184 / 600" (3.4, N4)."""

_AGE_NOTE = "alt"
"""Das Wort hinter dem Alter der Preisdaten (Nutzerfluss 5): "12 min alt".

Es ist die Aussage des Aufrufers und nicht Teil des Zahlenformats - der Scan sagt "3 min",
die Preisdaten sagen "3 min alt" (Festlegung J).
"""

_MINUTE = timedelta(minutes=1)
"""Die Einheit des Alters: ganze Minuten (Nutzerfluss 5, v7.1 #21)."""

_HOUR = timedelta(hours=1)
"""Die naechstgroebere Einheit der Uhr (Festlegung J); keine Stellschraube der Rechnung."""

_DAY = timedelta(days=1)
"""Die groebste Einheit des Alterstextes (Festlegung J); keine Stellschraube der Rechnung."""

_AGE_UNITS = ((_DAY, "d"), (_HOUR, "h"), (_MINUTE, "min"))
"""Die Einheiten des Alterstextes, von der groebsten zur feinsten (Festlegung J)."""

_AGE_SEPARATOR = " "
"""Trennung der Einheiten im Alterstext: "2 d 16 h 30 min"."""

_COLLECTION_SUFFIX = "Collections"
"""Statuszeile des Entwurfs: "<n> Collections" (Nachtrag N1)."""

_INPUT_SUFFIX = "Input-Skins"
"""Universum aus 3.4: die gescannten Vorstufen-Skins (Nachtrag N1)."""

_OUTCOME_SUFFIX = "Outcome-Skins"
"""Universum aus 3.4: die gescannten Outcome-Skins (Nachtrag N1)."""


def _params() -> dict[str, Any]:
    """Parameter bei jedem Aufruf frisch holen; nie beim Import einfrieren (CLAUDE.md)."""
    return params.load()


# --- Formatierer (Entscheidung 2, Festlegungen A-D) ---------------------------------------------

def euro(cent: int) -> str:
    """Betrag in Cent als deutsche Anzeige: `1234567 -> "12.345,67 €"` (Festlegung A).

    Nur `int` ist ein Betrag. Ein `float` oder ein `Fraction` ist ein Fehler, kein still
    gerundeter Wert: Geld ist Cent als `int` (CLAUDE.md).
    """
    if type(cent) is not int:
        raise TypeError(f"Betrag ist kein Cent-Betrag als int: {cent!r}")
    sign = _MINUS if cent < 0 else ""
    whole, rest = divmod(abs(cent), _CENT_PER_EURO)
    grouped = format(whole, _GROUP_FORMAT).replace(_GROUP_FORMAT, _GROUP_SEPARATOR)
    cents = str(rest).rjust(_CENT_DECIMALS, _ZERO_DIGIT)
    return f"{sign}{grouped}{_DECIMAL_SEPARATOR}{cents} {_EURO_SIGN}"


def signed_euro(cent: int) -> str:
    """Gewinn/Verlust mit Vorzeichen; die 0 bekommt keines (Festlegung D)."""
    text = euro(cent)
    return f"{_PLUS}{text}" if cent > 0 else text


def percent(value: Fraction) -> str:
    """Exakten Bruch als Prozentanzeige, kaufmaennisch gerundet (Festlegung B).

    Gerundet wird der Bruch selbst ueber `Decimal` mit `ROUND_HALF_UP`, nie der float64
    daraus. Die Rechenstellen sind Zaehler- plus Nennerstellen plus die Stellen des
    Prozentfaktors: mehr, als die Division je braucht, damit `quantize` nicht doppelt
    rundet. Terminiert die Division innerhalb dieser Stellen, ist der Quotient exakt und
    ein Gleichstand (`.xx5`) wird als solcher erkannt; terminiert sie nicht, liegt der Wert
    weiter von jedem Gleichstand entfernt, als diese Stellen aufloesen.
    """
    scaled = Fraction(value) * _PERCENT_OF_ONE
    with localcontext() as context:
        context.prec = (
            len(str(abs(scaled.numerator)))
            + len(str(scaled.denominator))
            + len(str(_PERCENT_OF_ONE))
        )
        context.rounding = ROUND_HALF_UP
        quotient = Decimal(scaled.numerator) / Decimal(scaled.denominator)
        rounded = quotient.quantize(_PERCENT_EXPONENT)
    shown = format(rounded, _FIXED_POINT).replace(_DECIMAL_POINT, _DECIMAL_SEPARATOR)
    return f"{shown} {_PERCENT_SIGN}"


def fraction_text(value: Fraction) -> str:
    """Gekuerzter Quotient "p/q", ohne Nenner 1 (Festlegung C)."""
    return str(Fraction(value))


def dash(value: Any) -> str:
    """Fehlwert als Geviertstrich; alles andere als sein Text (Entscheidung 2)."""
    return EM_DASH if value is None else str(value)


def age_text(minutes: int) -> str:
    """Ein Alter in ganzen Minuten als Text: "45 min", "1 h 30 min", "2 d 16 h 30 min" (J).

    Zerlegt wird exakt in Tage, Stunden und Minuten; gezeigt wird von der groessten
    vorkommenden Einheit bis zur kleinsten, die nicht 0 ist, und die Einheiten dazwischen
    bleiben stehen ("1 d 0 h 5 min"). Damit wird nirgends gerundet und der Text laesst sich
    Minute fuer Minute zurueckrechnen. Ein negatives Alter - die Uhr laeuft hinter dem
    Zeitpunkt - traegt das Vorzeichen vorn und wird nie auf 0 geschoben (Festlegung D aus
    14b): eine auf 0 geschobene Anzeige versteckte eine kaputte Uhr.
    """
    rest = _MINUTE * abs(minutes)
    counted: list[tuple[int, str]] = []
    for unit, unit_name in _AGE_UNITS:
        count = rest // unit
        rest -= unit * count
        counted.append((count, unit_name))
    shown = [index for index, (count, _name) in enumerate(counted) if count]
    part = counted[shown[0] : shown[-1] + 1] if shown else counted[len(counted) - 1 :]
    body = _AGE_SEPARATOR.join(f"{count}{_AGE_SEPARATOR}{name}" for count, name in part)
    return f"{_MINUS}{body}" if minutes < 0 else body


def _float_text(value: float | None) -> str | None:
    """Engine-Float als verlustfreier Text; ohne Wert bleibt es `None` (Entscheidung 3)."""
    return None if value is None else str(value)


def _price_age_text(minutes: int | None) -> str:
    """Alter der Preisdaten mit dem Wort des Aufrufers; ohne Cache-Eintrag ein Fehlwert."""
    return EM_DASH if minutes is None else f"{age_text(minutes)}{_AGE_SEPARATOR}{_AGE_NOTE}"


def budget_text(used: int, limit: int | None) -> str:
    """"<verbraucht> / <Nenner>" (3.4, Entwurf "184 / 600"); ohne Nenner der Geviertstrich.

    Der Zaehler bleibt auch dann sichtbar: verbraucht wurde, was verbraucht wurde - unbekannt
    ist allein, wogegen es zaehlt. Eine eingesetzte 600 waere geschaetzt (CLAUDE.md).

    Oeffentlich seit 14d3 (Festlegung F): waehrend eines Laufs zeigt die Uebersicht den
    Verbrauch des laufenden Scans, und sie soll ihn in derselben Schreibweise zeigen wie das
    fertige Modell in `requests_budget_text`. Zwei Schreibweisen fuer denselben Wert waeren
    eine Falle, und `web/` setzt keine Zahl selbst zusammen (Entscheidung 8 zu 14b).
    """
    return f"{used}{_BUDGET_SEPARATOR}{dash(limit)}"


def _shared_text(listing_ids: Sequence[str]) -> str:
    """3.5: Markierung geteilter Listings; die leere Menge ist ein Fehlwert."""
    return _SHARED_SEPARATOR.join(listing_ids) if listing_ids else EM_DASH


def _count_text(entries: Sequence[str], suffix: str) -> str:
    """"<n> <Sache>" wie in der Statuszeile des Entwurfs (Nachtrag N1).

    Der Numerus wird bewusst nicht gebeugt: "1 Collections" spiegelt den Entwurf
    (design/Tradeup Scanner.dc.html, `statusCells`), der genauso zaehlt. Das ist kein
    Versehen - wer daraus in 14b "1 Collection" macht, weicht vom Entwurf ab und trifft
    damit eine eigene Entscheidung, keine Korrektur.
    """
    return f"{len(entries)} {suffix}"


# --- Das Modell (Entscheidung 1, Festlegung F) --------------------------------------------------

@dataclass(frozen=True)
class InputView:
    """Ein Input-Slot: "Skin, exakter Float, norm_i, Preis, Listing-Link, Weg"."""

    slot: int
    skin_id: str
    skin_name: str | None
    skin_name_text: str
    marketplace: str
    listing_id: str | None
    listing_text: str
    float_value: str | None
    float_text: str
    norm: str | None
    norm_text: str
    price_cent: int
    price_text: str
    planned: bool


@dataclass(frozen=True)
class OutcomeView:
    """Eine Zeile der Outcome-Tabelle: "Skin, outFloat_o, Wear, P(o), sell(o), Gewinn"."""

    skin_id: str
    market_hash_name: str | None
    market_hash_name_text: str
    out_float: str | None
    out_float_text: str
    wear: str | None
    wear_text: str
    prob: Fraction
    prob_text: str
    prob_percent_text: str
    sell_cent: int
    sell_text: str
    discount: Fraction
    discount_text: str
    discount_percent_text: str
    effective_sell_cent: int
    effective_sell_text: str
    profit_cent: int
    profit_text: str
    is_gold: bool


@dataclass(frozen=True)
class SkippedView:
    """Eine Zeile aus 3.4: "Was nicht im Universum ist, wird nicht gescannt"."""

    market_hash_name: str
    reason: str


@dataclass(frozen=True)
class CandidateView:
    """Ein Kandidat der Anzeige (Nutzerfluss 5): Wert und Text nebeneinander."""

    index: int
    collection: str
    target_wear: str
    target_skin_id: str
    target_market_hash_name: str | None
    target_market_hash_name_text: str
    way: str
    status: str
    contract_type: str
    paper_trading_only: bool
    paper_trading_text: str
    inputs: tuple[InputView, ...]
    outcomes: tuple[OutcomeView, ...]
    float_budget_per_slot: str | None
    float_budget_text: str
    prob_sum: Fraction
    prob_sum_text: str
    c_in_cent: int
    c_in_text: str
    churn_cost_cent: int
    churn_cost_text: str
    c_total_cent: int
    c_total_text: str
    ev_cent: int
    ev_text: str
    ev_exact: Fraction
    ev_exact_text: str
    roi: Fraction
    roi_text: str
    roi_exact_text: str
    hitrate: Fraction
    hitrate_text: str
    hitrate_exact_text: str
    t_days: Fraction
    t_days_text: str
    max_repeats: Fraction | None
    max_repeats_text: str
    price_age_min: int | None
    price_age_text: str
    price_age_level: str | None
    shared_listing_ids: tuple[str, ...]
    shared_text: str


@dataclass(frozen=True)
class ScanView:
    """Ein Scan: Eingabe aus Schritt 1, Kandidaten aus Schritt 5, Universum aus 3.4."""

    generated_at: datetime
    c_max_cent: int
    c_max_text: str
    hitrate_min: Fraction
    hitrate_min_text: str
    target_wears: tuple[str, ...]
    include_gold: bool
    candidates: tuple[CandidateView, ...]
    count: int
    count_text: str
    best: CandidateView | None
    collection_ids: tuple[str, ...]
    collection_count: int
    collection_count_text: str
    inputs_in_universe: tuple[str, ...]
    input_count: int
    input_count_text: str
    outcomes_in_universe: tuple[str, ...]
    outcome_count: int
    outcome_count_text: str
    skipped: tuple[SkippedView, ...]
    budget_exhausted: bool
    budget_exhausted_text: str
    budget_state_text: str
    requests_used: int
    requests_used_text: str
    requests_limit: int | None
    requests_limit_text: str
    requests_budget_text: str


# --- Ableitungen, die erst die Anzeige braucht (Entscheidung 5) ---------------------------------

def _skin_market_hash_name(
    skin_id: str, wear_stage: str | None, universe: search.Universe
) -> str | None:
    """Market-Hash-Name eines Skins aus den Stammdaten; ohne Stammdaten `None` (I)."""
    skin = universe.skins.get(skin_id)
    if skin is None:
        return None
    stage = wear_stage if wear_stage in wear.ORDER else None
    return steam_client.market_hash_name(skin.name, stage, False, False)


def _target_market_hash_name(
    candidate: search.Candidate, universe: search.Universe
) -> str | None:
    """Market-Hash-Name des Ziel-Outcomes (Festlegung I); ohne Stammdaten unbekannt."""
    for outcome in candidate.outcomes:
        if outcome.skin_id == candidate.target_skin_id and outcome.gold_item is not None:
            return pipeline.gold_market_hash_name(outcome.gold_item, outcome.wear)
    return _skin_market_hash_name(candidate.target_skin_id, candidate.target_wear, universe)


def _outcome_market_hash_name(
    outcome: search.CandidateOutcome, universe: search.Universe
) -> str | None:
    """Name eines Outcomes (Festlegung I): Gold ueber `pipeline`, sonst aus `universe`."""
    if outcome.gold_item is not None:
        return pipeline.gold_market_hash_name(outcome.gold_item, outcome.wear)
    return _skin_market_hash_name(outcome.skin_id, outcome.wear, universe)


def _price_age_min(
    candidate: search.Candidate, universe: search.Universe, conn: Any, now: datetime
) -> int | None:
    """Alter der Preisdaten in ganzen Minuten aus `api_cache` (Nutzerfluss 5, v7.1 #21)."""
    name = _target_market_hash_name(candidate, universe)
    if name is None:
        return None
    cached = db.get_cached(conn, steam_client.ENDPOINT_PRICEHISTORY, name)
    if cached is None:
        return None
    fetched_at, _body = cached
    return (now - datetime.fromisoformat(fetched_at)) // _MINUTE


def _price_age_level(minutes: int | None, p: dict[str, Any]) -> str | None:
    """Die Stufe des Preisalters (#24, Nachtrag N2); die Grenzen sind einschliesslich.

    Ohne Cache-Eintrag gibt es keine Stufe: `None` heisst "unbekannt", nicht "frisch"
    (CLAUDE.md: nie schaetzen). Ein negatives Alter - die Uhr laeuft hinter dem Eintrag -
    liegt unterhalb der ersten Schwelle und bekommt darum ebenfalls keine Stufe; angezeigt
    wird es weiter so, wie es ist.
    """
    if minutes is None:
        return None
    if minutes >= int(p["price_age_warn_min"]):
        return PRICE_AGE_WARN
    if minutes >= int(p["price_age_notice_min"]):
        return PRICE_AGE_NOTICE
    return None


def _max_repeats(
    candidate: search.Candidate, universe: search.Universe, p: dict[str, Any]
) -> Fraction | None:
    """0.1: `min(beschaffbare Inputs / n, V_30d(Output) / repeat_divisor)`, sonst unbekannt."""
    if not candidate.inputs:
        return None
    skin_ids = {entry.skin_id for entry in candidate.inputs}
    usable = sum(
        1
        for listing in universe.steam_listings
        if listing.skin_id in skin_ids and listing.float_text is not None
    )
    price = universe.prices.get((candidate.target_skin_id, candidate.target_wear))
    if price is None:
        return None
    return min(
        Fraction(usable, len(candidate.inputs)),
        Fraction(int(price.volume_30d), int(p["repeat_divisor"])),
    )


def _target_wears(request: search.SearchRequest, p: dict[str, Any]) -> tuple[str, ...]:
    """Ziel-Wears der Anfrage; ohne Angabe die aus params, die `pipeline` gescannt hat."""
    if request.target_wears is not None:
        return tuple(str(stage) for stage in request.target_wears)
    return tuple(str(stage) for stage in p["target_wears"])


# --- Bau des Modells ----------------------------------------------------------------------------

def _input_view(slot: int, entry: search.CandidateInput, universe: search.Universe) -> InputView:
    """Ein Input-Slot als Anzeige; ohne exakten Float ist der Slot geplant (Nutzerfluss 5)."""
    skin = universe.skins.get(entry.skin_id)
    skin_name = None if skin is None else skin.name
    float_value = entry.float_text
    norm = _float_text(entry.norm)
    return InputView(
        slot=slot,
        skin_id=entry.skin_id,
        skin_name=skin_name,
        skin_name_text=dash(skin_name),
        marketplace=entry.marketplace,
        listing_id=entry.listing_id,
        listing_text=dash(entry.listing_id),
        float_value=float_value,
        float_text=dash(float_value),
        norm=norm,
        norm_text=dash(norm),
        price_cent=entry.price_cent,
        price_text=euro(entry.price_cent),
        planned=float_value is None,
    )


def _outcome_view(
    outcome: search.CandidateOutcome, c_total_cent: int, universe: search.Universe
) -> OutcomeView:
    """Eine Outcome-Zeile als Anzeige; Gewinn/Verlust nach Festlegung D."""
    name = _outcome_market_hash_name(outcome, universe)
    out_float = _float_text(outcome.out_float)
    profit_cent = outcome.effective_sell_cent - c_total_cent
    return OutcomeView(
        skin_id=outcome.skin_id,
        market_hash_name=name,
        market_hash_name_text=dash(name),
        out_float=out_float,
        out_float_text=FLOAT_UNKNOWN if out_float is None else out_float,
        wear=outcome.wear,
        wear_text=dash(outcome.wear),
        prob=outcome.prob,
        prob_text=fraction_text(outcome.prob),
        prob_percent_text=percent(outcome.prob),
        sell_cent=outcome.sell_cent,
        sell_text=euro(outcome.sell_cent),
        discount=outcome.discount,
        discount_text=fraction_text(outcome.discount),
        discount_percent_text=percent(outcome.discount),
        effective_sell_cent=outcome.effective_sell_cent,
        effective_sell_text=euro(outcome.effective_sell_cent),
        profit_cent=profit_cent,
        profit_text=signed_euro(profit_cent),
        is_gold=outcome.gold_item is not None,
    )


def _candidate_view(
    index: int,
    candidate: search.Candidate,
    universe: search.Universe,
    conn: Any,
    now: datetime,
    p: dict[str, Any],
) -> CandidateView:
    """Ein Kandidat als Anzeige: Kopf, Inputs, Outcomes, Kennzahlen, 3.5 (Nutzerfluss 5)."""
    value = candidate.valuation
    outcomes = tuple(
        _outcome_view(outcome, value.c_total_cent, universe) for outcome in candidate.outcomes
    )
    name = _target_market_hash_name(candidate, universe)
    budget = _float_text(candidate.float_budget_per_slot)
    repeats = _max_repeats(candidate, universe, p)
    age = _price_age_min(candidate, universe, conn, now)
    shared = tuple(sorted(candidate.shared_listing_ids))
    prob_sum = sum((outcome.prob for outcome in outcomes), Fraction(0))
    return CandidateView(
        index=index,
        collection=candidate.collection,
        target_wear=candidate.target_wear,
        target_skin_id=candidate.target_skin_id,
        target_market_hash_name=name,
        target_market_hash_name_text=dash(name),
        way=candidate.way,
        status=candidate.status,
        contract_type=candidate.contract_type,
        paper_trading_only=candidate.paper_trading_only,
        paper_trading_text=PAPER_TRADING_NOTE if candidate.paper_trading_only else EM_DASH,
        inputs=tuple(
            _input_view(slot, entry, universe)
            for slot, entry in enumerate(candidate.inputs, start=1)
        ),
        outcomes=outcomes,
        float_budget_per_slot=budget,
        float_budget_text=dash(budget),
        prob_sum=prob_sum,
        prob_sum_text=fraction_text(prob_sum),
        c_in_cent=value.c_in_cent,
        c_in_text=euro(value.c_in_cent),
        churn_cost_cent=value.churn_cost_cent,
        churn_cost_text=euro(value.churn_cost_cent),
        c_total_cent=value.c_total_cent,
        c_total_text=euro(value.c_total_cent),
        ev_cent=value.ev_cent,
        ev_text=euro(value.ev_cent),
        ev_exact=value.ev_exact,
        ev_exact_text=fraction_text(value.ev_exact),
        roi=value.roi,
        roi_text=percent(value.roi),
        roi_exact_text=fraction_text(value.roi),
        hitrate=value.hitrate,
        hitrate_text=percent(value.hitrate),
        hitrate_exact_text=fraction_text(value.hitrate),
        t_days=candidate.t_days,
        t_days_text=fraction_text(candidate.t_days),
        max_repeats=repeats,
        max_repeats_text=EM_DASH if repeats is None else fraction_text(repeats),
        price_age_min=age,
        price_age_text=_price_age_text(age),
        price_age_level=_price_age_level(age, p),
        shared_listing_ids=shared,
        shared_text=_shared_text(shared),
    )


def build(
    scan: pipeline.ScanResult, request: search.SearchRequest, now: datetime, conn: Any
) -> ScanView:
    """Das Anzeigemodell eines Scans (Entscheidung 5); sortiert wird nicht (Festlegung E)."""
    p = _params()
    universe = scan.build.universe
    candidates = tuple(
        _candidate_view(index, candidate, universe, conn, now, p)
        for index, candidate in enumerate(scan.result.candidates, start=1)
    )
    collection_ids = tuple(sorted(universe.collections))
    inputs_in_universe = tuple(scan.build.inputs_in_universe)
    outcomes_in_universe = tuple(scan.build.outcomes_in_universe)
    return ScanView(
        generated_at=now,
        c_max_cent=request.c_max_cent,
        c_max_text=euro(request.c_max_cent),
        hitrate_min=request.hitrate_min,
        hitrate_min_text=percent(request.hitrate_min),
        target_wears=_target_wears(request, p),
        include_gold=request.include_gold,
        candidates=candidates,
        count=len(candidates),
        count_text=str(len(candidates)),
        best=candidates[0] if candidates else None,
        collection_ids=collection_ids,
        collection_count=len(collection_ids),
        collection_count_text=_count_text(collection_ids, _COLLECTION_SUFFIX),
        inputs_in_universe=inputs_in_universe,
        input_count=len(inputs_in_universe),
        input_count_text=_count_text(inputs_in_universe, _INPUT_SUFFIX),
        outcomes_in_universe=outcomes_in_universe,
        outcome_count=len(outcomes_in_universe),
        outcome_count_text=_count_text(outcomes_in_universe, _OUTCOME_SUFFIX),
        skipped=tuple(
            SkippedView(market_hash_name=name, reason=reason)
            for name, reason in scan.build.skipped
        ),
        budget_exhausted=scan.build.budget_exhausted,
        budget_exhausted_text=_YES if scan.build.budget_exhausted else _NO,
        budget_state_text=_BUDGET_GONE if scan.build.budget_exhausted else _BUDGET_LEFT,
        requests_used=scan.build.requests_used,
        requests_used_text=str(scan.build.requests_used),
        requests_limit=scan.build.requests_limit,
        requests_limit_text=dash(scan.build.requests_limit),
        requests_budget_text=budget_text(
            scan.build.requests_used, scan.build.requests_limit
        ),
    )


# --- Serialisierung: `cli --json` bleibt feldgleich (Entscheidung 4, Festlegung H) --------------

def _json_number(text: str | None) -> float | None:
    """Engine-Float aus seinem Text zurueckholen - nur an der Serialisierungsgrenze (H)."""
    return None if text is None else float(text)


def _json_input(entry: InputView) -> dict[str, Any]:
    """Ein Input-Slot als JSON: Float bleibt Originaltext, Preis ist Cent (CLAUDE.md)."""
    return {
        "listing_id": entry.listing_id,
        "marketplace": entry.marketplace,
        "skin_id": entry.skin_id,
        "float": entry.float_value,
        "norm": _json_number(entry.norm),
        "price_cent": entry.price_cent,
    }


def _json_outcome(outcome: OutcomeView) -> dict[str, Any]:
    """Eine Outcome-Zeile als JSON; Brueche als "p/q" (CLAUDE.md)."""
    return {
        "skin_id": outcome.skin_id,
        "out_float": _json_number(outcome.out_float),
        "wear": outcome.wear,
        "prob": outcome.prob_text,
        "sell_cent": outcome.sell_cent,
        "discount": outcome.discount_text,
        "effective_sell_cent": outcome.effective_sell_cent,
        "profit_cent": outcome.profit_cent,
    }


def _json_candidate(view: CandidateView) -> dict[str, Any]:
    """Ein Kandidat als JSON - Feld fuer Feld das Dokument aus Schritt 13b."""
    return {
        "collection": view.collection,
        "target_wear": view.target_wear,
        "target_skin_id": view.target_skin_id,
        "way": view.way,
        "status": view.status,
        "contract_type": view.contract_type,
        "paper_trading_only": view.paper_trading_only,
        "inputs": [_json_input(entry) for entry in view.inputs],
        "outcomes": [_json_outcome(outcome) for outcome in view.outcomes],
        "float_budget_per_slot": _json_number(view.float_budget_per_slot),
        "c_in_cent": view.c_in_cent,
        "churn_cost_cent": view.churn_cost_cent,
        "c_total_cent": view.c_total_cent,
        "ev_cent": view.ev_cent,
        "ev_exact": view.ev_exact_text,
        "roi": view.roi_exact_text,
        "hitrate": view.hitrate_exact_text,
        "t_days": view.t_days_text,
        "max_repeats": None if view.max_repeats is None else view.max_repeats_text,
        "price_age_min": view.price_age_min,
        "shared_listing_ids": list(view.shared_listing_ids),
    }


def json_payload(view: ScanView) -> dict[str, Any]:
    """Das Dokument von `cli --json` (Entscheidung 4): die Felder aus Schritt 13b und der Nenner.

    Seit Schritt 14d1 steht `requests_limit` daneben - eine Aussage des Scans (das Budget, das
    er hatte), keine Anzeige: die Zahl selbst, kein Text. Ein `*_text` kommt hier nie hinein,
    Formatierung ist Anzeige (Entscheidung 4). Ohne bekannten Nenner steht `null`, nie eine
    geratene Zahl.
    """
    return {
        "candidates": [_json_candidate(entry) for entry in view.candidates],
        "skipped": [
            {"market_hash_name": entry.market_hash_name, "reason": entry.reason}
            for entry in view.skipped
        ],
        "budget_exhausted": view.budget_exhausted,
        "requests_used": view.requests_used,
        "requests_limit": view.requests_limit,
    }
