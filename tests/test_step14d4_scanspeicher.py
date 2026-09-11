"""Schritt 14d4 - Gate-Test: das Ergebnis des letzten Scans ueberlebt den Neustart.

Spezifikation: docs/PLAN.md 1.2 (Datenbank; "Trade-Log (SQLite, ab Tag 1)", die Tabellen der
Aenderungsprotokolle v7.1 #20/#21/#23 stehen dort daneben) und "Nutzerfluss" Schritt 5 (die
Anzeigeliste - das, was nach einem Neustart wieder dastehen muss).

Gate aus docs/TASKS.md Zeile 14d4: "Das Ergebnis des letzten Scans ueberlebt den Neustart des
Servers: persistiert und beim Start geladen, mit seinem Zeitpunkt, damit 'Letzter Scan' auch
nach dem Neustart stimmt."

Die drei Hinweise des 14d3-Reviewers, die in derselben TASKS-Zeile stehen (`_empty_page`,
`_progress_text`, H2 aus 14d2), gehoeren nicht zu diesem Schritt und werden hier nicht
geprueft - sie sind dort nur notiert.

Entscheidungen des Teamleiters (verbindlich fuer Schritt 14d4)
=============================================================

E1. Gespeichert wird die `ScanView`, nicht das `ScanResult`: das Ergebnis traegt das ganze
    Universum und waere um Groessenordnungen groesser; die Oberflaeche braucht das
    Anzeigemodell. Geladen wird es exakt zurueck.
E2. Exaktheit ist das Gate, nicht die Bequemlichkeit. `load(save(v))` gleicht `v` Feld fuer
    Feld, **mit den Typen**: `Fraction` bleibt `Fraction` (nicht `float`, nicht `str`), `int`
    bleibt `int`, `str` bleibt `str`, `None` bleibt `None`, `tuple` bleibt `tuple`, `datetime`
    behaelt seine Zeitzone. `viewmodel.json_payload` ist ausdruecklich **kein** Vorbild: es ist
    die Serialisierungsgrenze nach aussen und darf runden (Festlegung H des Modells) - hier
    darf nichts verlorengehen. Darum traegt das Muster einen `Fraction`, dessen
    float64-Darstellung nicht zurueckfuehrt (`Fraction(1, 3)`), und einen Geldbetrag, der als
    float64 falsch wuerde (`2**53 + 1` Cent).
E3. Vollstaendigkeit, laut scheiternd. Die Serialisierung wird aus `dataclasses.fields`
    getrieben, nicht aus einer handgepflegten Liste. Ein Feldtyp, den sie nicht kennt,
    **wirft** - er wird nicht stillschweigend uebersprungen und nicht geraten. Zwei Tests:
    (a) jedes Feld aller fuenf Dataclasses ist im Muster belegt und wird verglichen; (b) ein
    unbekannter Feldtyp fuehrt zu einem Fehler mit dem Namen des Feldes in der Meldung. Ein
    stillschweigend verlorenes Feld waere genau die Drift, die CLAUDE.md verbietet.
E4. Format-Version. Die gespeicherte Zeile traegt eine Version des Formats. Eine Zeile mit
    fremder Version wird **nicht** gelesen, sondern wie "kein Scan" behandelt - pessimistisch,
    denn ein halb verstandener Stand ist schlimmer als keiner. Dasselbe gilt fuer eine kaputte
    Zeile: kein Absturz, kein halbes Modell, sondern "kein Scan". Verschluckt wird der
    Fehlschlag dabei nicht - er geht nach stderr, wie in 14d3.
E5. Ein echter Neustart: geschrieben wird ueber die eine Verbindung in eine **Datei**
    (`tmp_path`), gelesen mit einer **frischen** Verbindung auf dieselbe Datei. `:memory:`
    bewiese hier nichts. `generated_at` ist danach zeitzonenrichtig dasselbe - davon haengt
    "Letzter Scan" ab.
E6. Nur der letzte Scan. "Letzter Scan" ist Einzahl: ein neuer Stand ersetzt den alten, es
    sammelt sich nichts an.
E7. Die Schichtung bleibt heil. `viewmodel` importiert `db`; `db` darf darum `viewmodel` nicht
    importieren, sonst gibt es einen Ringschluss. `db.py` bekommt nur die Tabelle im
    Schema-Skript (wie `api_cache`), die Serialisierung wohnt im neuen Modul
    `src/tradeup/scanstore.py`, das beide importiert.
E8. Nicht in 14d4: kein Laden beim Serverstart, kein Verdrahten mit dem Halter aus 14d2, kein
    Befehl - das ist 14d5. Dieser Schritt liefert Speichern und Laden und beweist den Neustart.
E9. Keine Nebenlaeufigkeit, kein Netzwerk, kein `sleep`.

Festgelegte oeffentliche API von `src/tradeup/scanstore.py`
===========================================================

    FORMAT_VERSION: str
        Version des gespeicherten Formats, nicht leer. Sie steht in der Zeile (Spalte
        `version`), damit eine fremde Zeile erkannt wird, **ohne** ihren Rumpf zu lesen (E4).

    save(conn, view: viewmodel.ScanView) -> None
        Ersetzt den gespeicherten Stand (E6) und schreibt ihn fest (`commit`), damit eine
        frische Verbindung ihn sieht (E5). Ein Feld, dessen Wert die Serialisierung nicht
        kennt, ist ein `TypeError`/`ValueError` mit dem Feldnamen in der Meldung (E3) - und der
        vorige Stand bleibt dabei unangetastet.

    load(conn) -> viewmodel.ScanView | None
        Der gespeicherte Stand oder `None`. `None` heisst "kein Scan": keine Zeile, fremde
        Formatversion (E4) oder eine Zeile, die sich nicht lesen laesst. Geworfen wird nicht;
        der Fehlschlag geht nach stderr.

Tabelle (im Schema-Skript von `db.py`, E7)
==========================================

    last_scan: id (genau eine Zeile), version, body

Zahlen in dieser Datei sind Testdaten (Preise, Cent-Betraege, Brueche, Zeitpunkte), keine
App-Parameter: `scanstore` speichert und liest, es rechnet nichts und liest deshalb auch nichts
aus `params.yaml`. Die Texte des Musters entstehen aus den oeffentlichen Formatierern des
Anzeigemodells (`viewmodel.euro`, `percent`, `fraction_text`, `budget_text`), damit im Muster
keine zweite Schreibweise derselben Zahl steht.

Beruehrte Annahmen aus Anhang A: keine.
"""
from __future__ import annotations

import ast
import dataclasses
import inspect
from datetime import datetime, timedelta, timezone
from fractions import Fraction
from pathlib import Path

import pytest

from tradeup import db, scanstore, search, viewmodel

# --- Die Tabelle (E7) ---------------------------------------------------------------------------

TABLE = "last_scan"
"""Der Tisch, auf dem der letzte Scan liegt; im Schema-Skript von `db.py` (E7)."""

VERSION_COLUMN = "version"
"""Die Formatversion steht als eigene Spalte da - lesbar, ohne den Rumpf zu parsen (E4)."""

BODY_COLUMN = "body"
"""Der serialisierte Stand; sein Format gehoert `scanstore` und wird hier nicht gepinnt."""

FOREIGN_VERSION = "tradeup-scan-aus-einer-anderen-zukunft"
"""Eine Version, die dieses Programm nicht kennt (E4)."""

BROKEN_BODY = "{ das ist kein gespeichertes Modell"
"""Eine Zeile, die sich nicht lesen laesst (E4)."""


class _Alien:
    """Ein Wert, den kein Feld des Anzeigemodells je traegt (E3b)."""


ALIEN = _Alien()
"""Der unbekannte Feldwert: weder Zahl noch Text noch Bruch noch Modell."""

VIEW_CLASSES = (
    viewmodel.ScanView,
    viewmodel.CandidateView,
    viewmodel.InputView,
    viewmodel.OutcomeView,
    viewmodel.SkippedView,
)
"""Die fuenf Dataclasses des Anzeigemodells - zusammen sind sie der Stand eines Scans."""

# --- Werte, die als float64 verlorengingen (E2) -------------------------------------------------

THIRD = Fraction(1, 3)
"""Ein Bruch, der als float64 nicht zurueckfuehrt: `Fraction(float(THIRD)) != THIRD`."""

HUGE_CENT = 2 ** 53 + 1
"""Ein Betrag, den float64 nicht mehr unterscheiden kann (`float(HUGE_CENT)` ist gerade)."""

FANCY_NAME = '★ StatTrak™ Karambit | Fade & <Doppler> "Ruby"'
"""Ein Name mit `|`, `&`, `<`, `"` und `★` - der Text geht unveraendert durch."""

MULTILINE_REASON = 'nicht im Universum\nkein Preis \\ kein Volumen ("V_30d" fehlt)'
"""Ein Grund mit Zeilenumbruch und Backslash; auch er geht unveraendert durch."""

FLOAT_TEXT = "0.069999009370803833"
"""2.2: der Originaltext eines Skin-Floats (CLAUDE.md) - im Modell ein `str`."""

NORM_TEXT = "0.013533"
"""`norm_i` als Text (Entscheidung 3 des Anzeigemodells: kein `float` im Modell)."""

OUT_FLOAT_TEXT = "0.1425366789922118"
"""`outFloat_o` als Text."""

BUDGET_TEXT = "0.021"
"""Float-Budget je offenem Slot, als Text - nur der geplante Kandidat hat eines."""

GENERATED_AT = datetime(2026, 9, 11, 12, 30, 45, 123456, tzinfo=timezone(timedelta(hours=2)))
"""Der Zeitpunkt des Scans mit Zone und Mikrosekunden (E5): "Letzter Scan" haengt daran."""

GENERATED_AT_NAIVE = GENERATED_AT.replace(tzinfo=None)
"""Derselbe Zeitpunkt ohne Zone: naiv bleibt naiv - eine ergaenzte Zone waere geraten.

Die Zone wird hier abgestreift, statt eine zweite Uhr hinzuschreiben: so ist bewiesen, dass
sich die beiden Faelle nur in der Zone unterscheiden, und der Fall bleibt als Absicht kenntlich
(eine naiv geschriebene `datetime(...)` waere von einem Versehen nicht zu unterscheiden).
"""

# --- Das Muster: ein Scan mit allen interessanten Faellen ---------------------------------------

INPUT_EXACT = {
    "slot": 1,
    "skin_id": "ak47_safari_mesh",
    "skin_name": FANCY_NAME,
    "skin_name_text": FANCY_NAME,
    "marketplace": "steam",
    "listing_id": "4567890123456789012",
    "listing_text": "4567890123456789012",
    "float_value": FLOAT_TEXT,
    "float_text": FLOAT_TEXT,
    "norm": NORM_TEXT,
    "norm_text": NORM_TEXT,
    "price_cent": 19,
    "price_text": viewmodel.euro(19),
    "planned": False,
}
"""Ein exakter Slot (Nutzerfluss 5: "Status: exakt"): Float, Listing und Name bekannt."""

INPUT_PLANNED = {
    "slot": 2,
    "skin_id": "ak47_safari_mesh",
    "skin_name": None,
    "skin_name_text": viewmodel.EM_DASH,
    "marketplace": "steam",
    "listing_id": None,
    "listing_text": viewmodel.EM_DASH,
    "float_value": None,
    "float_text": viewmodel.EM_DASH,
    "norm": None,
    "norm_text": viewmodel.EM_DASH,
    "price_cent": HUGE_CENT,
    "price_text": viewmodel.euro(HUGE_CENT),
    "planned": True,
}
"""Ein geplanter Slot: alles Unbekannte ist `None` und im Text der Geviertstrich (E2)."""

OUTCOME_PLAIN = {
    "skin_id": "ak47_redline",
    "market_hash_name": "AK-47 | Redline (Field-Tested)",
    "market_hash_name_text": "AK-47 | Redline (Field-Tested)",
    "out_float": OUT_FLOAT_TEXT,
    "out_float_text": OUT_FLOAT_TEXT,
    "wear": "FT",
    "wear_text": "FT",
    "prob": Fraction(2, 3),
    "prob_text": viewmodel.fraction_text(Fraction(2, 3)),
    "prob_percent_text": viewmodel.percent(Fraction(2, 3)),
    "sell_cent": 3000,
    "sell_text": viewmodel.euro(3000),
    "discount": Fraction(0),
    "discount_text": viewmodel.fraction_text(Fraction(0)),
    "discount_percent_text": viewmodel.percent(Fraction(0)),
    "effective_sell_cent": 3000,
    "effective_sell_text": viewmodel.euro(3000),
    "profit_cent": 960,
    "profit_text": viewmodel.signed_euro(960),
    "is_gold": False,
}
"""Eine gewoehnliche Outcome-Zeile - der Fall, gegen den die Sonderfaelle stehen."""

OUTCOME_NO_PRICE = {
    **OUTCOME_PLAIN,
    "skin_id": "ak47_blue_laminate",
    "market_hash_name": None,
    "market_hash_name_text": viewmodel.EM_DASH,
    "prob": THIRD,
    "prob_text": viewmodel.fraction_text(THIRD),
    "prob_percent_text": viewmodel.percent(THIRD),
    "sell_cent": 0,
    "sell_text": viewmodel.euro(0),
    "effective_sell_cent": 0,
    "effective_sell_text": viewmodel.euro(0),
    "profit_cent": -2040,
    "profit_text": viewmodel.signed_euro(-2040),
}
"""Ein Outcome ohne Preis (CLAUDE.md: fehlender Preis -> `sell = 0`), mit `Fraction(1, 3)`."""

OUTCOME_NO_FLOAT = {
    **OUTCOME_PLAIN,
    "skin_id": "karambit_vanilla",
    "market_hash_name": FANCY_NAME,
    "market_hash_name_text": FANCY_NAME,
    "out_float": None,
    "out_float_text": viewmodel.FLOAT_UNKNOWN,
    "wear": None,
    "wear_text": viewmodel.EM_DASH,
    "prob": Fraction(1),
    "prob_text": viewmodel.fraction_text(Fraction(1)),
    "prob_percent_text": viewmodel.percent(Fraction(1)),
    "sell_cent": HUGE_CENT,
    "sell_text": viewmodel.euro(HUGE_CENT),
    "discount": Fraction(1, 5),
    "discount_text": viewmodel.fraction_text(Fraction(1, 5)),
    "discount_percent_text": viewmodel.percent(Fraction(1, 5)),
    "effective_sell_cent": HUGE_CENT,
    "effective_sell_text": viewmodel.euro(HUGE_CENT),
    "profit_cent": HUGE_CENT,
    "profit_text": viewmodel.signed_euro(HUGE_CENT),
    "is_gold": True,
}
"""Ein Gold-Outcome ohne Float (2.3 v7.1 #19: "`outFloat_o` entfaellt") und ohne Wear."""

CANDIDATE_STANDARD = {
    "index": 1,
    "collection": "set_bravo_ii",
    "target_wear": "FT",
    "target_skin_id": "ak47_redline",
    "target_market_hash_name": "AK-47 | Redline (Field-Tested)",
    "target_market_hash_name_text": "AK-47 | Redline (Field-Tested)",
    "way": "B1",
    "status": search.STATUS_PLANNED,
    "contract_type": search.CONTRACT_STANDARD,
    "paper_trading_only": False,
    "paper_trading_text": viewmodel.EM_DASH,
    "inputs": (
        viewmodel.InputView(**INPUT_EXACT),
        viewmodel.InputView(**INPUT_PLANNED),
    ),
    "outcomes": (
        viewmodel.OutcomeView(**OUTCOME_PLAIN),
        viewmodel.OutcomeView(**OUTCOME_NO_PRICE),
    ),
    "float_budget_per_slot": BUDGET_TEXT,
    "float_budget_text": BUDGET_TEXT,
    "prob_sum": Fraction(1),
    "prob_sum_text": viewmodel.fraction_text(Fraction(1)),
    "c_in_cent": 1900,
    "c_in_text": viewmodel.euro(1900),
    "churn_cost_cent": 140,
    "churn_cost_text": viewmodel.euro(140),
    "c_total_cent": 2040,
    "c_total_text": viewmodel.euro(2040),
    "ev_cent": 260,
    "ev_text": viewmodel.euro(260),
    "ev_exact": Fraction(781, 3),
    "ev_exact_text": viewmodel.fraction_text(Fraction(781, 3)),
    "roi": THIRD,
    "roi_text": viewmodel.percent(THIRD),
    "roi_exact_text": viewmodel.fraction_text(THIRD),
    "hitrate": Fraction(2, 3),
    "hitrate_text": viewmodel.percent(Fraction(2, 3)),
    "hitrate_exact_text": viewmodel.fraction_text(Fraction(2, 3)),
    "t_days": Fraction(7, 2),
    "t_days_text": viewmodel.fraction_text(Fraction(7, 2)),
    "max_repeats": THIRD,
    "max_repeats_text": viewmodel.fraction_text(THIRD),
    "price_age_min": 1440,
    "price_age_text": f"{viewmodel.age_text(1440)} alt",
    "price_age_level": viewmodel.PRICE_AGE_NOTICE,
    "shared_listing_ids": ("4567890123456789012", "4567890123456789013"),
    "shared_text": "4567890123456789012, 4567890123456789013",
}
"""Standard-Kandidat: geplante und exakte Inputs, geteilte Listings (3.5), Stufe "Hinweis"."""

CANDIDATE_GOLD = {
    **CANDIDATE_STANDARD,
    "index": 2,
    "collection": "set_gamma",
    "target_wear": viewmodel.EM_DASH,
    "target_skin_id": "karambit_vanilla",
    "target_market_hash_name": None,
    "target_market_hash_name_text": viewmodel.EM_DASH,
    "way": "A",
    "status": search.STATUS_EXACT,
    "contract_type": search.CONTRACT_GOLD,
    "paper_trading_only": True,
    "paper_trading_text": viewmodel.PAPER_TRADING_NOTE,
    "inputs": (viewmodel.InputView(**INPUT_EXACT),),
    "outcomes": (viewmodel.OutcomeView(**OUTCOME_NO_FLOAT),),
    "float_budget_per_slot": None,
    "float_budget_text": viewmodel.EM_DASH,
    "max_repeats": None,
    "max_repeats_text": viewmodel.EM_DASH,
    "price_age_min": 10080,
    "price_age_text": f"{viewmodel.age_text(10080)} alt",
    "price_age_level": viewmodel.PRICE_AGE_WARN,
    "shared_listing_ids": (),
    "shared_text": viewmodel.EM_DASH,
}
"""Gold-Kandidat (A1: nur Paper-Trading): ohne Float-Budget, ohne max_repeats, Stufe "Warnung"."""

CANDIDATE_NO_AGE = {
    **CANDIDATE_STANDARD,
    "index": 3,
    "status": search.STATUS_EXACT,
    "inputs": (viewmodel.InputView(**INPUT_EXACT),),
    "outcomes": (viewmodel.OutcomeView(**OUTCOME_PLAIN),),
    "prob_sum": Fraction(2, 3),
    "prob_sum_text": viewmodel.fraction_text(Fraction(2, 3)),
    "float_budget_per_slot": None,
    "float_budget_text": viewmodel.EM_DASH,
    "price_age_min": None,
    "price_age_text": viewmodel.EM_DASH,
    "price_age_level": None,
}
"""Ein Kandidat ohne Cache-Eintrag: kein Alter, keine Stufe (Nachtrag N2 des Modells)."""

SCAN = {
    "generated_at": GENERATED_AT,
    "c_max_cent": 5000,
    "c_max_text": viewmodel.euro(5000),
    "hitrate_min": Fraction(1, 2),
    "hitrate_min_text": viewmodel.percent(Fraction(1, 2)),
    "target_wears": ("FN", "MW"),
    "include_gold": True,
    "candidates": (
        viewmodel.CandidateView(**CANDIDATE_STANDARD),
        viewmodel.CandidateView(**CANDIDATE_GOLD),
        viewmodel.CandidateView(**CANDIDATE_NO_AGE),
    ),
    "count": 3,
    "count_text": "3",
    "best": viewmodel.CandidateView(**CANDIDATE_STANDARD),
    "collection_ids": ("set_bravo_ii", "set_gamma"),
    "collection_count": 2,
    "collection_count_text": "2 Collections",
    "inputs_in_universe": ("ak47_safari_mesh",),
    "input_count": 1,
    "input_count_text": "1 Input-Skins",
    "outcomes_in_universe": ("ak47_redline", "karambit_vanilla"),
    "outcome_count": 2,
    "outcome_count_text": "2 Outcome-Skins",
    "skipped": (
        viewmodel.SkippedView(market_hash_name=FANCY_NAME, reason=MULTILINE_REASON),
        viewmodel.SkippedView(market_hash_name="AK-47 | Redline (Minimal Wear)", reason=""),
    ),
    "budget_exhausted": False,
    "budget_exhausted_text": "nein",
    "budget_state_text": "nicht aufgebraucht",
    "requests_used": 11,
    "requests_used_text": "11",
    "requests_limit": 41,
    "requests_limit_text": "41",
    "requests_budget_text": viewmodel.budget_text(11, 41),
}
"""Der volle Scan: drei Kandidaten, beide Vertragsarten, alle drei Altersstufen, 3.4 und 3.5."""

EMPTY_SCAN = {
    **SCAN,
    "generated_at": GENERATED_AT_NAIVE,
    "include_gold": False,
    "target_wears": (),
    "candidates": (),
    "count": 0,
    "count_text": "0",
    "best": None,
    "collection_ids": (),
    "collection_count": 0,
    "collection_count_text": "0 Collections",
    "inputs_in_universe": (),
    "input_count": 0,
    "input_count_text": "0 Input-Skins",
    "outcomes_in_universe": (),
    "outcome_count": 0,
    "outcome_count_text": "0 Outcome-Skins",
    "skipped": (),
    "budget_exhausted": True,
    "budget_exhausted_text": "ja",
    "budget_state_text": "aufgebraucht",
    "requests_limit": None,
    "requests_limit_text": viewmodel.EM_DASH,
    "requests_budget_text": viewmodel.budget_text(11, None),
}
"""Ein Scan ohne Kandidaten: lauter leere Tupel, kein `best`, kein Nenner, naive Uhr.

Er ist etwas anderes als "kein Scan" (E4): ein Lauf, der nichts gefunden hat, ist ein Ergebnis -
und "0 Kandidaten" ist die Auskunft, die nach dem Neustart wieder dastehen muss.
"""

SAMPLES = {
    "leer": EMPTY_SCAN,
    "voll": SCAN,
}
"""Die zwei Muster, die jeder Roundtrip-Test durchlaeuft."""

FIELD_SAMPLES = (
    (viewmodel.ScanView, (SCAN, EMPTY_SCAN)),
    (viewmodel.CandidateView, (CANDIDATE_STANDARD, CANDIDATE_GOLD, CANDIDATE_NO_AGE)),
    (viewmodel.InputView, (INPUT_EXACT, INPUT_PLANNED)),
    (viewmodel.OutcomeView, (OUTCOME_PLAIN, OUTCOME_NO_PRICE, OUTCOME_NO_FLOAT)),
    (viewmodel.SkippedView, ({"market_hash_name": FANCY_NAME, "reason": MULTILINE_REASON},)),
)
"""Je Dataclass die Belegungen des Musters - die Grundlage der Vollstaendigkeitspruefung."""


# --- Werkzeug -----------------------------------------------------------------------------------

def _view(sample: dict) -> viewmodel.ScanView:
    """Ein Anzeigemodell aus einer Belegung; von Hand gebaut, nicht gerechnet (E1)."""
    return viewmodel.ScanView(**sample)


def _walk(original: object, restored: object, path: str = "view", name: str | None = None):
    """Beide Modelle im Gleichschritt abgehen: je Stelle `(Pfad, Feldname, links, rechts)`.

    Abgestiegen wird nur, solange beide Seiten dieselbe Gestalt haben; wo sie auseinanderlaufen,
    faellt schon der Vergleich an dieser Stelle auf.
    """
    yield path, name, original, restored
    if dataclasses.is_dataclass(original) and dataclasses.is_dataclass(restored):
        for field in dataclasses.fields(original):
            yield from _walk(
                getattr(original, field.name),
                getattr(restored, field.name),
                f"{path}.{field.name}",
                field.name,
            )
    elif (
        isinstance(original, tuple)
        and isinstance(restored, tuple)
        and len(original) == len(restored)
    ):
        for index, (left, right) in enumerate(zip(original, restored)):
            yield from _walk(left, right, f"{path}[{index}]", None)


def _assert_identical(original: object, restored: object) -> None:
    """Feld fuer Feld gleich - und mit demselben Typ (E2).

    Der Typvergleich ist der Kern: `True == 1`, `Fraction(2) == 2` und `2 == 2.0` sind in Python
    wahr. Ohne ihn ginge eine Serialisierung durch, die aus dem Bruch einen float und aus dem
    Cent-Betrag eine Kommazahl macht - genau das, was hier nicht passieren darf.
    """
    for path, _name, left, right in _walk(original, restored):
        assert type(left) is type(right), path
        assert left == right, path
        if isinstance(left, tuple):
            assert len(left) == len(right), path
        if isinstance(left, datetime):
            assert left.isoformat() == right.isoformat(), path
            assert left.utcoffset() == right.utcoffset(), path


def _saved_and_loaded(tmp_path: Path, sample: dict) -> viewmodel.ScanView | None:
    """E5: ueber die eine Verbindung in eine Datei schreiben, mit einer frischen lesen."""
    path = tmp_path / "tradeup.sqlite3"
    writer = db.connect(path)
    try:
        scanstore.save(writer, _view(sample))
    finally:
        writer.close()
    reader = db.connect(path)
    try:
        return scanstore.load(reader)
    finally:
        reader.close()


def _row(path: Path) -> tuple[str, str]:
    """Die gespeicherte Zeile roh: `(version, body)` - fuer die Pruefungen zu E4."""
    conn = db.connect(path)
    try:
        rows = conn.execute(
            f'SELECT "{VERSION_COLUMN}", "{BODY_COLUMN}" FROM {TABLE}'
        ).fetchall()
    finally:
        conn.close()
    assert len(rows) == 1, rows
    return str(rows[0][VERSION_COLUMN]), str(rows[0][BODY_COLUMN])


def _rewrite(path: Path, version: str | None = None, body: str | None = None) -> None:
    """Die gespeicherte Zeile von aussen veraendern - so entsteht der fremde/kaputte Stand."""
    conn = db.connect(path)
    try:
        if version is not None:
            conn.execute(f'UPDATE {TABLE} SET "{VERSION_COLUMN}" = ?', (version,))
        if body is not None:
            conn.execute(f'UPDATE {TABLE} SET "{BODY_COLUMN}" = ?', (body,))
        conn.commit()
    finally:
        conn.close()


def _count(path: Path) -> int:
    """Wie viele Staende in der Datenbank liegen (E6: hoechstens einer)."""
    conn = db.connect(path)
    try:
        return int(conn.execute(f"SELECT COUNT(*) FROM {TABLE}").fetchone()[0])
    finally:
        conn.close()


# --- E5/E1: der Neustart ------------------------------------------------------------------------

@pytest.mark.parametrize("label", sorted(SAMPLES))
def test_step14d4_a_saved_scan_survives_a_fresh_connection(tmp_path, label):
    """E1/E5: in eine Datei geschrieben, mit einer frischen Verbindung gelesen - Feld fuer Feld.

    Das ist das Gate: "Das Ergebnis des letzten Scans ueberlebt den Neustart des Servers."
    `:memory:` bewiese hier nichts, denn dort stirbt die Datenbank mit der Verbindung.
    """
    sample = SAMPLES[label]
    loaded = _saved_and_loaded(tmp_path, sample)
    assert loaded is not None
    assert type(loaded) is viewmodel.ScanView
    _assert_identical(_view(sample), loaded)


@pytest.mark.parametrize("label", sorted(SAMPLES))
def test_step14d4_the_moment_of_the_scan_keeps_its_time_zone(tmp_path, label):
    """E5: "mit seinem Zeitpunkt, damit 'Letzter Scan' auch nach dem Neustart stimmt".

    Geprueft wird mehr als Gleichheit: zwei `datetime` mit verschiedenen Zonen sind gleich, wenn
    sie denselben Augenblick meinen - angezeigt wird aber die Ortszeit. Darum muessen
    `isoformat()` und `utcoffset()` uebereinstimmen, und eine naive Uhr bleibt naiv (eine
    ergaenzte Zone waere geraten, CLAUDE.md).
    """
    sample = SAMPLES[label]
    original = _view(sample).generated_at
    loaded = _saved_and_loaded(tmp_path, sample)
    assert loaded is not None
    assert loaded.generated_at.isoformat() == original.isoformat()
    assert loaded.generated_at.utcoffset() == original.utcoffset()
    assert (loaded.generated_at.tzinfo is None) == (original.tzinfo is None)
    assert loaded.generated_at.microsecond == original.microsecond


def test_step14d4_a_scan_without_candidates_is_not_no_scan(tmp_path):
    """E1/E4: "0 Kandidaten" ist ein Ergebnis und wird als Ergebnis wiedergefunden.

    Ein Lauf, der nichts gefunden hat, darf nach dem Neustart nicht als "noch nie gescannt"
    dastehen - der Nutzer wuesste sonst nicht, ob der Scan lief. Die leeren Tupel bleiben dabei
    Tupel und werden nicht zu Listen oder zu `None`.
    """
    loaded = _saved_and_loaded(tmp_path, EMPTY_SCAN)
    assert loaded is not None
    assert loaded.best is None
    assert loaded.requests_limit is None
    for empty in (
        loaded.candidates,
        loaded.collection_ids,
        loaded.inputs_in_universe,
        loaded.outcomes_in_universe,
        loaded.skipped,
        loaded.target_wears,
    ):
        assert type(empty) is tuple
        assert empty == ()


def test_step14d4_the_best_candidate_stays_the_first_one(tmp_path):
    """E1: `best` ist der erste Kandidat (Festlegung E des Modells) - auch nach dem Laden.

    Gepruefte Aussage ist die Gleichheit, nicht die Objektidentitaet: eine Serialisierung ueber
    Text kann dieselbe Kachel nicht zweimal auf dasselbe Objekt zeigen lassen, und die Anzeige
    liest nur Werte.
    """
    loaded = _saved_and_loaded(tmp_path, SCAN)
    assert loaded is not None
    assert loaded.best is not None
    _assert_identical(loaded.candidates[0], loaded.best)
    _assert_identical(_view(SCAN).best, loaded.best)


# --- E2: Exaktheit ------------------------------------------------------------------------------

def test_step14d4_exact_values_survive_where_float64_would_not(tmp_path):
    """E2: der Bruch bleibt Bruch, der Cent-Betrag bleibt `int` - kein Umweg ueber float64.

    `Fraction(1, 3)` und `2**53 + 1` sind genau die Werte, an denen eine Serialisierung ueber
    JSON-Zahlen auffaellt: der Bruch kaeme als 0.3333333333333333 zurueck, der Betrag als gerade
    Zahl. `viewmodel.json_payload` darf so etwas (Festlegung H, Grenze nach aussen) - der
    gespeicherte Stand nicht (CLAUDE.md: Geld ist Cent als `int`, Wahrscheinlichkeiten sind
    `Fraction`).
    """
    assert Fraction(float(THIRD)) != THIRD
    assert int(float(HUGE_CENT)) != HUGE_CENT
    loaded = _saved_and_loaded(tmp_path, SCAN)
    assert loaded is not None
    candidate = loaded.candidates[0]
    assert type(candidate.roi) is Fraction
    assert candidate.roi == THIRD
    assert type(candidate.max_repeats) is Fraction
    assert candidate.max_repeats == THIRD
    assert type(candidate.outcomes[1].prob) is Fraction
    assert candidate.outcomes[1].prob == THIRD
    planned = candidate.inputs[1]
    assert type(planned.price_cent) is int
    assert planned.price_cent == HUGE_CENT
    gold_outcome = loaded.candidates[1].outcomes[0]
    assert type(gold_outcome.sell_cent) is int
    assert gold_outcome.sell_cent == HUGE_CENT


def test_step14d4_no_float64_text_lies_in_the_stored_row(tmp_path):
    """E2: schon im Ruhezustand steht keine gerundete Zahl in der Zeile.

    Ohne diese Pruefung koennte eine Serialisierung ueber float64 zufaellig durchkommen, weil
    der Vergleich nach dem Laden auf einem beidseitig gerundeten Wert gleich ausfiele. Das
    Format selbst wird hier nicht gepinnt - nur, dass die beiden verraeterischen Texte nicht
    darin vorkommen.
    """
    path = tmp_path / "tradeup.sqlite3"
    conn = db.connect(path)
    try:
        scanstore.save(conn, _view(SCAN))
    finally:
        conn.close()
    _version, body = _row(path)
    assert str(float(THIRD)) not in body
    assert repr(float(HUGE_CENT)) not in body


def test_step14d4_awkward_names_go_through_unchanged(tmp_path):
    """E2: `|`, `&`, `<`, `"`, `★`, Backslash und Zeilenumbruch bleiben, wie sie sind.

    Namen aus dem Markt tragen all das. Wer hier escaped und nicht wieder entkommt, zeigt dem
    Nutzer nach dem Neustart einen anderen Skin als vor ihm.
    """
    loaded = _saved_and_loaded(tmp_path, SCAN)
    assert loaded is not None
    assert loaded.candidates[0].inputs[0].skin_name == FANCY_NAME
    assert loaded.candidates[1].outcomes[0].market_hash_name == FANCY_NAME
    assert loaded.skipped[0].market_hash_name == FANCY_NAME
    assert loaded.skipped[0].reason == MULTILINE_REASON
    assert loaded.skipped[1].reason == ""


# --- E3: Vollstaendigkeit, laut scheiternd ------------------------------------------------------

def test_step14d4_the_sample_covers_every_field_of_the_five_views():
    """E3a: das Muster belegt jedes Feld der fuenf Dataclasses - und faellt auf, wenn eines fehlt.

    Wer spaeter ein Feld hinzufuegt, faellt hier auf, noch bevor er merkt, dass es nicht
    gespeichert wird. Die Feldliste wird dabei nicht doppelt gepflegt: sie kommt aus
    `dataclasses.fields`, das Muster ist die einzige Belegung.
    """
    for view_class, samples in FIELD_SAMPLES:
        expected = {field.name for field in dataclasses.fields(view_class)}
        for sample in samples:
            assert set(sample) == expected, (view_class.__name__, expected ^ set(sample))


def test_step14d4_the_comparison_visits_every_field_of_the_five_views():
    """E3a: der Vergleich aus `_assert_identical` beruehrt wirklich jedes Feld.

    Ein Muster, das alle Felder belegt, nuetzt nichts, wenn der Vergleich an einem davon
    vorbeilaeuft - dann waere die Exaktheitspruefung an dieser Stelle blind. Gezaehlt werden die
    Feldnamen, die der Gang durch das Modell tatsaechlich gesehen hat.
    """
    view = _view(SCAN)
    visited = {name for _path, name, _left, _right in _walk(view, view) if name is not None}
    for view_class in VIEW_CLASSES:
        for field in dataclasses.fields(view_class):
            assert field.name in visited, (view_class.__name__, field.name)


def test_step14d4_an_unknown_field_value_fails_loudly_with_the_field_name(tmp_path):
    """E3b: ein Feld, dessen Wert die Serialisierung nicht kennt, wirft - mit dem Feldnamen.

    Still uebersprungen werden darf nichts: ein verlorenes Feld ist Drift, die niemand sieht
    (CLAUDE.md). Der Name muss in der Meldung stehen, sonst sucht der Betreiber ihn unter 42
    Feldern. Geprueft wird beides, oben (`ScanView.count`) und tief drinnen
    (`InputView.price_cent`) - der Weg dorthin geht durch zwei Tupel.

    Der vorige Stand bleibt dabei stehen: ein Scan, der sich nicht schreiben laesst, darf den
    letzten brauchbaren nicht mitnehmen (CLAUDE.md: pessimistisch bei Unsicherheit).
    """
    path = tmp_path / "tradeup.sqlite3"
    good = _view(SCAN)
    conn = db.connect(path)
    try:
        scanstore.save(conn, good)
        broken_top = dataclasses.replace(good, count=ALIEN)
        with pytest.raises((TypeError, ValueError)) as top:
            scanstore.save(conn, broken_top)
        assert "count" in str(top.value)

        candidate = good.candidates[0]
        slot = dataclasses.replace(candidate.inputs[0], price_cent=ALIEN)
        deep = dataclasses.replace(candidate, inputs=(slot,) + candidate.inputs[1:])
        broken_deep = dataclasses.replace(good, candidates=(deep,) + good.candidates[1:])
        with pytest.raises((TypeError, ValueError)) as inner:
            scanstore.save(conn, broken_deep)
        assert "price_cent" in str(inner.value)
    finally:
        conn.close()
    assert _count(path) == 1
    reader = db.connect(path)
    try:
        _assert_identical(good, scanstore.load(reader))
    finally:
        reader.close()


# --- E4: Version, kaputte Zeile, "kein Scan" ----------------------------------------------------

def test_step14d4_without_a_saved_scan_there_is_no_scan_and_no_noise(tmp_path, capsys):
    """E4: eine frische Datenbank hat keinen Stand - das ist kein Fehlschlag, sondern `None`.

    Darum bleibt stderr hier leer: wer jede leere Datenbank meldet, macht die Meldung wertlos,
    die im naechsten Test wirklich etwas bedeutet.
    """
    conn = db.connect(tmp_path / "tradeup.sqlite3")
    try:
        assert scanstore.load(conn) is None
    finally:
        conn.close()
    captured = capsys.readouterr()
    assert captured.err == ""
    assert captured.out == ""


def test_step14d4_a_row_with_a_foreign_format_version_is_not_read(tmp_path, capsys):
    """E4: ein Stand aus einem fremden Format gilt als "kein Scan" - und wird gemeldet.

    Ein halb verstandener Stand ist schlimmer als keiner: die Anzeige zeigte dann Zahlen, die
    nicht mehr bedeuten, was sie bedeuten sollen. Verschluckt wird der Fund nicht (wie in 14d3)
    - er geht nach stderr, mit der fremden Version, damit der Betreiber weiss, was da lag.
    Geworfen wird nicht: ein alter Stand darf den Serverstart nicht verhindern.
    """
    path = tmp_path / "tradeup.sqlite3"
    writer = db.connect(path)
    try:
        scanstore.save(writer, _view(SCAN))
    finally:
        writer.close()
    assert _row(path)[0] == scanstore.FORMAT_VERSION
    _rewrite(path, version=FOREIGN_VERSION)
    capsys.readouterr()
    reader = db.connect(path)
    try:
        assert scanstore.load(reader) is None
    finally:
        reader.close()
    captured = capsys.readouterr()
    assert FOREIGN_VERSION in captured.err
    assert captured.out == ""


def test_step14d4_a_broken_row_is_not_read_and_the_failure_is_not_swallowed(tmp_path, capsys):
    """E4: eine unlesbare Zeile ergibt "kein Scan", keinen Absturz und kein halbes Modell.

    Die Zeile kann alt, abgeschnitten oder von Hand veraendert sein. Der Server startet
    trotzdem; die Oberflaeche sagt dann "noch kein Scan", und der Fehlschlag steht mit seinem
    Stapelverlauf auf stderr, wo der Betreiber ihn sucht (wie bei einem gescheiterten Scan in
    14d3). Auf keinen Fall entsteht ein teilweise gefuelltes Modell: halb geladen ist schlimmer
    als gar nicht (CLAUDE.md).
    """
    path = tmp_path / "tradeup.sqlite3"
    writer = db.connect(path)
    try:
        scanstore.save(writer, _view(SCAN))
    finally:
        writer.close()
    _rewrite(path, body=BROKEN_BODY)
    capsys.readouterr()
    reader = db.connect(path)
    try:
        assert scanstore.load(reader) is None
    finally:
        reader.close()
    captured = capsys.readouterr()
    assert captured.err != ""
    assert "Traceback" in captured.err
    assert captured.out == ""


# --- E6: nur der letzte Scan --------------------------------------------------------------------

def test_step14d4_only_the_last_scan_is_kept(tmp_path):
    """E6: "Letzter Scan" ist Einzahl - ein neuer Stand ersetzt den alten, es haeuft nichts an.

    Geprueft werden beide Richtungen: der volle Scan ersetzt den leeren und der leere den
    vollen. Waere es ein Verlauf, muesste jemand entscheiden, welcher Eintrag "der letzte" ist -
    und die Datei wuechse mit jedem Lauf.
    """
    path = tmp_path / "tradeup.sqlite3"
    conn = db.connect(path)
    try:
        scanstore.save(conn, _view(EMPTY_SCAN))
        scanstore.save(conn, _view(SCAN))
        assert _count(path) == 1
        _assert_identical(_view(SCAN), scanstore.load(conn))
        scanstore.save(conn, _view(EMPTY_SCAN))
        assert _count(path) == 1
        _assert_identical(_view(EMPTY_SCAN), scanstore.load(conn))
    finally:
        conn.close()


# --- E7: die Schichtung -------------------------------------------------------------------------

def test_step14d4_the_table_belongs_to_the_schema_of_db(tmp_path):
    """E7/1.2: die Tabelle steht im Schema-Skript von `db.py`, wie `api_cache` (v7.1 #21).

    So legt `db.connect` sie bei jedem Oeffnen idempotent an, und eine bestehende Datenbank
    bekommt sie beim naechsten Verbinden. Sonst muesste `scanstore` sein eigenes Schema
    mitbringen, und es gaebe zwei Orte, an denen das Datenmodell steht.
    """
    assert TABLE in db.SCHEMA_SQL
    conn = db.connect(tmp_path / "tradeup.sqlite3")
    try:
        tables = {
            str(row["name"])
            for row in conn.execute("SELECT name FROM sqlite_master WHERE type = 'table'")
        }
    finally:
        conn.close()
    assert TABLE in tables


def test_step14d4_db_does_not_import_the_view_model():
    """E7: `db.py` importiert kein Modul des Projekts - damit ist der Ringschluss unmoeglich.

    `viewmodel` importiert `db` (fuer `api_cache`). Wuerde `db` das Anzeigemodell importieren,
    haetten wir einen Ring, der je nach Einstiegspunkt anders bricht. Geprueft wird der
    Quelltext und nicht `sys.modules`: dort haengt das Ergebnis daran, wer vorher importiert
    hat. Dass `db` gar nichts aus `tradeup` importiert, ist zugleich der transitive Beweis -
    ueber ein drittes Modul kann der Ring dann auch nicht entstehen.
    """
    tree = ast.parse(Path(inspect.getfile(db)).read_text(encoding="utf-8"))
    imported: set[str] = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            imported.update(alias.name for alias in node.names)
        elif isinstance(node, ast.ImportFrom):
            imported.add(node.module or "")
            imported.update(f"{node.module or ''}.{alias.name}" for alias in node.names)
    for name in imported:
        assert not name.startswith("tradeup"), name
    for forbidden in ("viewmodel", "scanstore", "webapp", "runner"):
        assert not any(part.endswith(forbidden) for part in imported), (forbidden, imported)


def test_step14d4_scanstore_has_the_agreed_shape():
    """E1/E3/E4: zwei Funktionen und eine Formatversion - mehr ist dieser Schritt nicht.

    Kein Laden beim Serverstart, kein Verdrahten mit dem Halter, kein Befehl (E8): das ist
    14d5. Die Formatversion ist ein nicht leerer Text, damit die Zeile sie tragen kann.
    """
    assert list(inspect.signature(scanstore.save).parameters) == ["conn", "view"]
    assert list(inspect.signature(scanstore.load).parameters) == ["conn"]
    assert type(scanstore.FORMAT_VERSION) is str
    assert scanstore.FORMAT_VERSION != ""
