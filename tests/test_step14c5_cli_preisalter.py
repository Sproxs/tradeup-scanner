"""Schritt 14c5 - die Textausgabe von `cli scan` nennt die Stufe des Preisalters (v7.1 #24).

Spezifikation: docs/PLAN.md, Aenderungsprotokoll v7.1 Eintrag #24 (Wortlaut unten),
"Nutzerfluss" Schritt 5 ("Alter der Preisdaten"), docs/TASKS.md Zeile 14c5, dazu die
Entscheidungen aus Schritt 13b (Ausgabeformat, JSON-Vertrag) und 14c3 (die Stufe kommt aus
`viewmodel.build`).

Plan-Wortlaut, der hier gesichert wird (#24)
============================================

    Nutzerfluss 5/3.1: Das Alter der Preisdaten je Kandidat ist das Alter des
    `pricehistory`-Eintrags im `api_cache` fuer das Ziel-Outcome. Es wird angezeigt
    (Geviertstrich, wenn kein Eintrag vorliegt - nie eine 0) und bewertet, zweistufig:
    `price_age_notice_min` ... und `price_age_warn_min` ... Unterhalb der ersten Schwelle
    erscheint nichts, dazwischen ein Hinweis, ab der zweiten eine Warnung. Die Stufe aendert
    nur die Anzeige: `sell(o)` und der EV bleiben unberuehrt - ein alter Preis wird nicht
    abgewertet, sondern kenntlich gemacht (nie schaetzen). Ohne Cache-Eintrag gibt es keine
    Stufe und keine Warnung, nur den Geviertstrich.

#24 beschraenkt die Bewertung auf keinen Bildschirm; 14c3 hat sie im Detail der
Weboberflaeche gezeigt, die Kommandozeile nennt bis heute nur das Alter (`cli.py:523`).

Entscheidungen des Teamleiters (verbindlich fuer Schritt 14c5)
=============================================================

E1. Ein Wortlaut, ein Ort. Der Text der beiden Stufen liegt heute als
    `_PRICE_AGE_MESSAGES` privat in `web/detail.py`. Sagt die Kommandozeile denselben Satz,
    darf er nicht zweimal existieren: er wandert als oeffentliche Zuordnung nach
    `viewmodel.py` (dort, wo `PAPER_TRADING_NOTE` schon liegt); `web/detail.py` und `cli.py`
    lesen beide von dort. Der Wortlaut selbst aendert sich nicht - die Zusicherungen aus
    14c3 gelten unveraendert weiter.
E2. Die Form folgt dem, was in `cli.py` schon steht: `paper_trading_only` haengt dort eine
    eigene Zeile an; die Stufe bekommt dieselbe Behandlung - eine eigene Zeile, angehaengt,
    wenn `price_age_level` gesetzt ist. Die vorhandene Zeile `Preisdaten: {price_age_text}`
    bleibt unveraendert stehen: das Alter wird angezeigt, die Stufe kommt dazu, sie ersetzt
    nichts.
E3. Ohne Stufe aendert sich kein Zeichen: ein Kandidat mit `price_age_level is None` erzeugt
    exakt dieselbe Textausgabe wie heute, byteweise.
E4. `json_payload` bleibt feldgleich und wertgleich (Vertrag aus 13b); die Stufe kommt nicht
    in die JSON-Ausgabe.
E5. Die Rechnung bleibt unberuehrt: `sell(o)`, EV, ROI, HitRate und die Reihenfolge aendern
    sich nicht (wie in 14c3).
E6. `tests/test_step13b_cli.py` bleibt unberuehrt und unveraendert. Nachgemessen (siehe
    unten): kein Kandidat jenes Testlaufs traegt eine Stufe.
E7. Beide Stufen, beide Grenzen: je auf der Schwelle und darueber; unterhalb der ersten
    Schwelle erscheint keine Zeile. Die Schwellen kommen aus `params.yaml`, nie als Literal.
E8. Web und Kommandozeile sagen denselben Satz, nachweislich aus derselben Quelle.

Nachtrag des Teamleiters (11.09.2026, auf drei Rueckfragen)
==========================================================

A1. Der Name aus Festlegung A bleibt: `viewmodel.PRICE_AGE_MESSAGES` als `dict[str, str]` mit
    dem Platzhalter `{age}`, ohne Funktion darum herum.
A2. Die Stelle der Zeile aus E2 ist nicht mehr offen: sie steht unmittelbar hinter
    `Preisdaten: {price_age_text}`, weil die Stufe genau dieses Alter bewertet - am Ende des
    Blocks muesste der Leser zwischen Aussage und Bewertung hin und her springen.
    `paper_trading_only` bleibt, wo es ist. `test_step14c5_the_line_follows_the_age_line_
    immediately` haelt das fest (eine Verschaerfung des Tests darunter, nach Freigabe
    nachgetragen).
A3. Die Textausgabe bekommt kein maschinelles Merkmal zur Stufe: sie hat keine Metadaten, und
    ein maschineller Leser nimmt `--json`. Dort steht `price_age_min`, die zwei Schwellen
    stehen in `params.yaml` - die Stufe ist daraus abzuleiten, ohne dass der 13b-Vertrag sich
    aendert.

Die Messung zu E6 (nicht angenommen, gemessen)
==============================================

`viewmodel.build` wurde fuer die Dauer eines Laufs von `pytest tests/test_step13b_cli.py`
umhuellt und jedes gebaute `CandidateView` mit `(price_age_min, price_age_level)`
protokolliert. Ergebnis: 26 Kandidaten, Alter 0 min (18x), ohne Cache-Eintrag (7x) und
12 min (1x); `price_age_level` ist in allen 26 Faellen `None`. Beide vorkommenden Alter
liegen unterhalb von `price_age_notice_min`, es entsteht also keine Stufe und keine Zeile.
`test_step14c5_the_price_ages_of_step13b_stay_below_the_first_threshold` haelt genau das
fest, damit der Grund im Code steht und nicht nur in einem Bericht.

Nacharbeit nach dem Gate (Teamleiter, 11.09.2026, zwei Befunde des Reviewers)
============================================================================

N1. Die Herkunft der Basis-Fixture aus Festlegung C lautete "HEAD 7765294". Das war falsch:
    bei 7765294 gibt es weder `viewmodel.py` noch `web/detail.py` in der hier benutzten
    Form, dieses Testmodul waere dort nicht einmal importierbar. Der reale Erzeugungsstand
    war 969006a ("step 14c4: die Anzeigefehler aus den Augenscheinen behoben"); die Datei
    selbst ist unveraendert und wurde gegen 969006a byteweise nachgeprueft.
N2. Ein Etikett, eine Bedeutung. Der Wortlaut der ersten Stufe beginnt mit "Hinweis:", und
    `cli.py` schreibt bei `paper_trading_only` schon eine Zeile "Hinweis: ...": ein
    Gold-Kandidat mit altem Preis truege zwei Zeilen mit demselben Etikett, gegen die
    Lesekonvention aus 13b (Festlegung A: `<Etikett>: <Wert>`). Entscheidung des
    Teamleiters: der gemeinsame Wortlaut bleibt unangetastet - er ist die Aussage, und
    14c3/14c4 sichern zu, dass "Hinweis" bzw. "Warnung" darin vorkommen. Stattdessen
    bekommt die Zeile in `cli.py` ein eigenes Etikett: `Preisalter: <Satz>`. Die Zeile
    steht weiter unmittelbar hinter `Preisdaten:` (A2), der Satz bleibt Zeichen fuer
    Zeichen derselbe wie im Detail der Weboberflaeche (E8), und der stille Fall bleibt
    byteweise der von heute (E3) - ohne Stufe gibt es die Zeile gar nicht.
    `test_step14c5_no_label_appears_twice_in_a_candidate_block` haelt die Sache fest, nicht
    die Schreibweise: im Block eines Kandidaten kommt kein Etikett zweimal vor. Gemessen
    vor der Nacharbeit: heute ist kein Etikett doppelt - der Fall entsteht erst mit
    `paper_trading_only` und der ersten Stufe zugleich, und genau dieses Szenario gab es
    in keinem Test.

Festlegungen dieses Tests (wo die Vorgabe offen war; hier gepinnt)
=================================================================

A.  Name der Zuordnung aus E1: `viewmodel.PRICE_AGE_MESSAGES`, eine Zuordnung von der Stufe
    (`viewmodel.PRICE_AGE_NOTICE`/`PRICE_AGE_WARN`) auf eine Formatvorlage mit genau einem
    Platzhalter `{age}` - so, wie `web/detail.py` den Text heute benutzt
    (`.format(age=candidate.price_age_text)`). E1 stellt den Namen frei; der Test trifft die
    Wahl, weil er zuerst geschrieben wird. Der Wortlaut selbst wird hier nirgends
    abgeschrieben, sondern nur aus der Zuordnung gelesen.
B.  "Aus derselben Quelle" (E8) wird zweifach geprueft: der Satz steht in genau einer Datei
    unter `src/tradeup/` als Zeichenkettenliteral (ueber die Konstanten des Syntaxbaums
    gemessen, weil implizit verkettete Literale beim Parsen zu einer Konstante werden), und
    derselbe Satz erscheint in der Textausgabe der Kommandozeile und im gerenderten Detail
    der Weboberflaeche.
C.  Der "heutige Stand" fuer E3 wird nicht im Test eingefroren, sondern einmal aus dem
    unveraenderten Code erzeugt und als Datei beigelegt:
    `tests/fixtures/step14c5_cli_text_ohne_stufe.json`. Erzeugt am 11.09.2026 aus dem Stand
    vor der Implementierung (HEAD 969006a, `cli.py` unveraendert) mit

        python -c "import json, pathlib, sys; sys.path.insert(0, 'tests');
        import test_step14c5_cli_preisalter as t;
        pathlib.Path(t.GOLDEN).write_bytes(json.dumps(
        {'text': t.scan_text(t.GOLDEN_AGES, count=t.GOLDEN_COUNT)},
        ensure_ascii=False).encode('utf-8'))"

    (in einer Zeile). Verglichen werden Bytes (`str.encode("utf-8")`), nicht Zeilenlisten.
    Die Datei traegt den Text als JSON-Zeichenkette in einer einzigen Zeile, weil
    `core.autocrlf` in diesem Repo auf `true` steht: echte Zeilenumbrueche in einer
    beigelegten Textdatei kaemen als CRLF aus dem Checkout zurueck und der Bytevergleich
    waere nicht mehr derselbe.
D.  Das Szenario ist von Hand gebaut und `pipeline.run_scan` gestellt (Festlegung I aus 13b:
    die Tests der Anzeige stellen den Scan und pruefen die Ausgabe eines von Hand gebauten
    Ergebnisses). Kein Kandidat traegt ein anderes Merkmal, das eine Zeile erzeugen koennte
    (kein Gold, kein geteiltes Listing) - so ist jede zusaetzliche Zeile die des Alters.
    Einzige Ausnahme ist der Test zu N2: dort ist `paper_trading_only` gesetzt, weil genau
    das Zusammentreffen beider Zeilen geprueft wird (`paper=True`, sonst ueberall aus).
E.  Das Alter wird gesetzt wie in 14c3: ein `api_cache`-Eintrag zum `pricehistory`-Endpunkt
    des Ziel-Outcomes mit `fetched_at = NOW - <Alter>` (v7.1 #21). Der Rumpf ist belanglos.
F.  `scan_text`/`scan_json` stellen `pipeline.run_scan` (und fuer die Gegenprobe
    `viewmodel.build`) ohne `monkeypatch`-Fixture, mit `try/finally`. Grund: dieselbe
    Funktion erzeugt die Datei aus Festlegung C ausserhalb von pytest; ein Test darf den
    heutigen Stand nicht anders herstellen als der Erzeuger.
G.  Die Gegenprobe zu E2/E3 laeuft ueber `dataclasses.replace(..., price_age_level=None)`:
    derselbe Lauf, dieselben Zahlen, nur ohne Stufe. Damit ist der Unterschied zwischen
    "mit Stufe" und "ohne Stufe" messbar, ohne eine zweite erwartete Ausgabe zu erfinden.

Was hier NICHT geprueft wird
============================

*   Der Wortlaut selbst (E1: er aendert sich nicht; 14c3 prueft ihn am gerenderten Detail).
*   Die Anzeige der Stufe auf Uebersicht und Kandidatenliste der Weboberflaeche - das steht
    in 14d.
*   Die Schwellenlogik selbst (14c3) und die Zerlegung des Alters in d/h/min (14c4); hier
    zaehlt nur, was die Kommandozeile daraus macht.

Beruehrte Annahmen aus Anhang A: keine.
"""
from __future__ import annotations

import ast
import dataclasses
import datetime
import io
import json
import string
import tempfile
from collections.abc import Iterable
from fractions import Fraction
from pathlib import Path

import pytest

from tradeup import (
    cli,
    db,
    params,
    pipeline,
    rules,
    search,
    steam_client,
    valuation,
    viewmodel,
    webapp,
)
from tradeup import web as web_package
from tradeup.schema.model import Skin
from tradeup.web import layout

FIXTURES = Path(__file__).parent / "fixtures"
GOLDEN = FIXTURES / "step14c5_cli_text_ohne_stufe.json"
"""Der heutige Stand der Textausgabe ohne Stufe (Festlegung C)."""

_P = params.load()
UTC = datetime.UTC
NOW = datetime.datetime(2026, 9, 10, 12, tzinfo=UTC)

_REAL_BUILD = viewmodel.build
"""Das echte `viewmodel.build`, gemerkt vor jeder Stellung (Festlegung G)."""

# --- Die zwei Schwellen (E7: aus params.yaml, nie hier hingeschrieben) --------------------------

NOTICE_MIN = int(_P["price_age_notice_min"])
WARN_MIN = int(_P["price_age_warn_min"])
_STEP = 1
"""Eine Minute: "auf der Schwelle" und "knapp darunter" liegen einen Schritt auseinander."""

STEP13B_AGES = (0, None, 12)
"""Die Alter, die im Lauf von `tests/test_step13b_cli.py` vorkommen (gemessen, siehe oben)."""

LEVEL_LABEL = "Preisalter"
"""Das eigene Etikett der Zeile zur Stufe (Nacharbeit N2); der Satz dahinter bleibt gleich."""

# --- Szenario (Festlegung D) --------------------------------------------------------------------

SNAPSHOT = FIXTURES / "skins_snapshot_dust2_mini.synthetic.json"
COLLECTION = "collection-set-dust-2"

SKINS = (
    ("skin-430436880a99", "AK-47 | Safari Mesh"),
    ("skin-2d90d1532701", "M4A1-S | VariCamo"),
    ("skin-473110a625aa", "SG 553 | Damascus Steel"),
)
"""Je Kandidat ein eigenes Ziel-Outcome: der Cache-Schluessel haengt am Ziel (#24)."""

INPUT_SKIN = SKINS[0][0]
TARGET_WEAR = "FN"
CACHE_BODY = "{}"

FLOAT_EXACT = "0.06519339233636856"
NORM_EXACT = 0.007018097751849409
OUT_FLOAT = 0.0038889681970750985
LISTING_BASE = "40386551"

C_MAX = 31000
HR_MIN = "1/2"
PRICE_CENT = 1000
C_IN_CENT = PRICE_CENT * int(_P["n_inputs_standard"])
SELL_CENT = 13334
DISCOUNT = Fraction(1, 10)
EFFECTIVE_CENT = 12000
EV_EXACT = Fraction(EFFECTIVE_CENT)
HITRATE = Fraction(1)

GOLDEN_COUNT = 3
GOLDEN_AGES = {1: None, 2: 0, 3: NOTICE_MIN - _STEP}
"""Der stille Fall dreifach: ohne Eintrag, eben geholt, knapp unter der ersten Schwelle.

`None` heisst "kein Cache-Eintrag"; der Kandidat bekommt dann keinen Eintrag geschrieben.
"""


def _target_name(index: int) -> str:
    """Market-Hash-Name des Ziel-Outcomes von Kandidat `index` - der Cache-Schluessel (E)."""
    return steam_client.market_hash_name(SKINS[index - 1][1], TARGET_WEAR, False, False)


def _skin(skin_id: str, name: str) -> Skin:
    """Ein Stammdatensatz, damit das Modell einen Market-Hash-Namen bilden kann (14a)."""
    return Skin(
        skin_id=skin_id,
        name=name,
        weapon=name.split(" | ")[0],
        collection=COLLECTION,
        rarity="milspec",
        min_float="0",
        max_float="1",
        has_stattrak=False,
        has_souvenir=False,
        phase_variant=str(_P["phase_variant_none"]),
    )


def _universe() -> search.Universe:
    """Die Skins des Szenarios; keine Preise - `max_repeats` bleibt unbekannt (0.1)."""
    return search.Universe(
        skins={skin_id: _skin(skin_id, name) for skin_id, name in SKINS},
        collections={COLLECTION: rules.CollectionInfo(collection_id=COLLECTION, gold_pool=())},
        prices={},
        steam_listings=(),
        csfloat_listings=(),
        buy_orders=(),
        r=Fraction(str(_P["fx_r_initial"])),
    )


def _valuation() -> valuation.Valuation:
    """Dieselbe Bewertung fuer jeden Kandidaten - Unterschied ist allein das Alter (E5)."""
    return valuation.Valuation(
        c_in_cent=C_IN_CENT,
        churn_cost_cent=0,
        c_total_cent=C_IN_CENT,
        ev_exact=EV_EXACT,
        ev_cent=int(EV_EXACT),
        roi=EV_EXACT / C_IN_CENT - 1,
        hitrate=HITRATE,
    )


def _candidate(target_skin_id: str, *, paper: bool = False) -> search.Candidate:
    """Ein Kandidat ohne jedes weitere Merkmal: exakt, ein Outcome mit `P(o) = 1` (D).

    `paper` schaltet allein die Zeile zu `paper_trading_only` hinzu (A1) - gebraucht wird
    das nur fuer N2, wo beide Zeilen zugleich im Block stehen muessen.
    """
    return search.Candidate(
        collection=COLLECTION,
        target_wear=TARGET_WEAR,
        target_skin_id=target_skin_id,
        way="B1",
        status=search.STATUS_EXACT,
        inputs=tuple(
            search.CandidateInput(
                listing_id=f"{LISTING_BASE}{slot:02d}",
                marketplace=search.MARKET_STEAM,
                skin_id=INPUT_SKIN,
                float_text=FLOAT_EXACT,
                norm=NORM_EXACT,
                price_cent=PRICE_CENT,
            )
            for slot in range(1, int(_P["n_inputs_standard"]) + 1)
        ),
        outcomes=(
            search.CandidateOutcome(
                skin_id=target_skin_id,
                out_float=OUT_FLOAT,
                wear=TARGET_WEAR,
                prob=Fraction(1),
                sell_cent=SELL_CENT,
                discount=DISCOUNT,
                effective_sell_cent=EFFECTIVE_CENT,
                gold_item=None,
            ),
        ),
        avg_norm=NORM_EXACT,
        avg_norm_max=0.07,
        float_budget_per_slot=None,
        valuation=_valuation(),
        t_days=Fraction(0),
        shared_listing_ids=frozenset(),
        contract_type=search.CONTRACT_STANDARD,
        paper_trading_only=paper,
    )


def _scan_result(count: int, *, paper: bool = False) -> pipeline.ScanResult:
    """Ein `ScanResult` von Hand - so, wie `pipeline.run_scan` ihn liefern wuerde (D)."""
    build = pipeline.BuildResult(
        universe=_universe(),
        outcomes_in_universe=tuple(skin_id for skin_id, _name in SKINS),
        inputs_in_universe=(INPUT_SKIN,),
        skipped=(),
        budget_exhausted=False,
        requests_used=2,
    )
    candidates = tuple(_candidate(SKINS[index][0], paper=paper) for index in range(count))
    return pipeline.ScanResult(
        build=build,
        result=search.SearchResult(candidates=candidates, way_a_throughput_by_skin={}),
    )


def _request() -> search.SearchRequest:
    """Die Eingabe aus Nutzerfluss Schritt 1: Ziel-Wear nur FN, kein Gold."""
    return search.SearchRequest(
        c_max_cent=C_MAX,
        hitrate_min=Fraction(HR_MIN),
        target_wears=(TARGET_WEAR,),
        include_gold=False,
    )


def _put_ages(conn, ages) -> None:
    """Je Kandidat einen `pricehistory`-Eintrag mit `fetched_at = NOW - <Alter>` (E)."""
    for index, minutes in ages.items():
        if minutes is None:
            continue
        db.put_cached(
            conn,
            steam_client.ENDPOINT_PRICEHISTORY,
            _target_name(index),
            (NOW - datetime.timedelta(minutes=minutes)).isoformat(),
            CACHE_BODY,
        )


def _view(ages, *, count: int = 1, paper: bool = False) -> viewmodel.ScanView:
    """Das Anzeigemodell zu diesen Altern - derselbe Weg, den `cli scan` intern geht."""
    conn = db.connect()
    try:
        _put_ages(conn, ages)
        return _REAL_BUILD(_scan_result(count, paper=paper), _request(), NOW, conn)
    finally:
        conn.close()


def _without_level(view: viewmodel.ScanView) -> viewmodel.ScanView:
    """Dieselbe Anzeige, nur ohne Stufe (Festlegung G): die Gegenprobe zu E2 und E3."""
    candidates = tuple(
        dataclasses.replace(candidate, price_age_level=None) for candidate in view.candidates
    )
    best = None
    if view.best is not None:
        best = next(entry for entry in candidates if entry.index == view.best.index)
    return dataclasses.replace(view, candidates=candidates, best=best)


def _no_transport(url):
    """Kein Netz: der Scan ist gestellt, ein Transport darf nie laufen (CLAUDE.md)."""
    raise AssertionError(f"Transport benutzt: {url}")


def _cli(ages, *, count: int, as_json: bool, strip_level: bool, paper: bool = False) -> str:
    """`cli scan` mit gestelltem `run_scan` gegen eine DB mit diesen Cache-Eintraegen (D, F)."""
    real_run_scan = pipeline.run_scan
    real_build = viewmodel.build
    with tempfile.TemporaryDirectory() as folder:
        path = str(Path(folder) / "tradeup.sqlite3")
        conn = db.connect(path)
        try:
            _put_ages(conn, ages)
            conn.commit()
        finally:
            conn.close()
        argv = [
            "scan",
            "--schema", str(SNAPSHOT),
            "--db", path,
            "--collection", COLLECTION,
            "--c-max", str(C_MAX),
            "--hitrate-min", HR_MIN,
            "--wear", TARGET_WEAR,
        ]
        if as_json:
            argv.append("--json")
        out, err = io.StringIO(), io.StringIO()
        pipeline.run_scan = lambda *a, **k: _scan_result(count, paper=paper)
        if strip_level:
            viewmodel.build = lambda *a, **k: _without_level(_REAL_BUILD(*a, **k))
        try:
            code = cli.main(
                argv,
                out=out,
                err=err,
                now=NOW,
                deps=cli.Deps(transport=_no_transport, query_transport=_no_transport),
            )
        finally:
            pipeline.run_scan = real_run_scan
            viewmodel.build = real_build
    assert code == cli.EXIT_OK, (code, err.getvalue())
    assert err.getvalue() == ""
    return out.getvalue()


def scan_text(ages, *, count: int = 1, strip_level: bool = False, paper: bool = False) -> str:
    """Die Textausgabe von `cli scan` zu diesen Altern (auch der Erzeuger aus Festlegung C)."""
    return _cli(ages, count=count, as_json=False, strip_level=strip_level, paper=paper)


def scan_json(ages, *, count: int = 1, strip_level: bool = False):
    """Die JSON-Ausgabe von `cli scan --json` zu diesen Altern (E4)."""
    return json.loads(_cli(ages, count=count, as_json=True, strip_level=strip_level))


# --- Lesen der Ausgabe (Hilfen aus 13b, gekuerzt uebernommen) -----------------------------------

def _field(text: str, label: str) -> str:
    """Wert der Zeile "<label>: <wert>" (Festlegung A aus 13b); genau eine Zeile passt."""
    prefix = f"{label}:"
    hits = [
        line.strip()[len(prefix):].strip()
        for line in text.splitlines()
        if line.strip().startswith(prefix)
    ]
    assert len(hits) == 1, f"Zeile {label!r} kommt {len(hits)}x vor"
    return hits[0]


def _message(level: str, age_text: str) -> str:
    """Der Satz zu einer Stufe, aus der oeffentlichen Zuordnung (Festlegung A)."""
    return viewmodel.PRICE_AGE_MESSAGES[level].format(age=age_text)


def _level_line(level: str, age_text: str) -> str:
    """Die ganze Zeile zur Stufe: eigenes Etikett, Satz unveraendert (N2).

    Das Etikett steht hier ausgeschrieben, wie "Preisdaten:" in den Tests darunter: es ist
    Teil des Ausgabeformats aus 13b (Festlegung A) und wird gepinnt, nicht aus dem Code
    gelesen. Der Satz dagegen kommt weiter aus `viewmodel.PRICE_AGE_MESSAGES` (E8).
    """
    return f"{LEVEL_LABEL}: {_message(level, age_text)}"


def _candidate_block(text: str, index: int) -> list[str]:
    """Die Zeilen des Blocks von Kandidat `index`: von "Kandidat i:" bis zur naechsten
    nicht eingerueckten Zeile (Festlegung A aus 13b - der Block ist genau das Eingerueckte).
    """
    lines = text.splitlines()
    head = lines.index(f"Kandidat {index}:")
    block = []
    for line in lines[head + 1:]:
        if not line.startswith(" "):
            break
        block.append(line)
    assert block, index
    return block


def _labels(lines: Iterable[str]) -> list[str]:
    """Die Etiketten dieser Zeilen: was vor dem ersten Doppelpunkt steht (13b, Festlegung A).

    Listenzeilen unter "Inputs:"/"Outcomes:" tragen kein Etikett, sondern Felder, die mit
    zwei Leerzeichen getrennt sind (Festlegung A); sie bleiben aussen vor. Gelesen wird die
    abgeschnittene Zeile - genauso, wie `_field` sie sucht.
    """
    found = []
    for line in lines:
        stripped = line.strip()
        if ":" not in stripped:
            continue
        label = stripped.split(":", 1)[0]
        if "  " in label:
            continue
        found.append(label)
    return found


def _added_line(with_level: str, without_level: str) -> str:
    """Die eine Zeile, die die Stufe hinzufuegt; alles andere bleibt Zeile fuer Zeile gleich."""
    left = with_level.splitlines()
    right = without_level.splitlines()
    assert len(left) == len(right) + 1, (len(left), len(right))
    index = next(
        (position for position, (a, b) in enumerate(zip(left, right)) if a != b), len(right)
    )
    assert left[:index] + left[index + 1:] == right
    return left[index]


def _string_constants(path: Path) -> set[str]:
    """Alle Zeichenkettenliterale einer Datei (implizite Verkettung ist beim Parsen erledigt)."""
    tree = ast.parse(path.read_text(encoding="utf-8"))
    return {
        node.value
        for node in ast.walk(tree)
        if isinstance(node, ast.Constant) and isinstance(node.value, str)
    }


def _sources() -> list[Path]:
    """Alle Module unter `src/tradeup/` (Paket und Unterpakete)."""
    root = Path(viewmodel.__file__).parent
    return sorted(root.rglob("*.py"))


@pytest.fixture
def stale() -> viewmodel.CandidateView:
    """Ein Kandidat auf der zweiten Schwelle - der laute Fall (E7)."""
    return _view({1: WARN_MIN}).candidates[0]


# --- E1: ein Wortlaut, ein Ort -----------------------------------------------------------------

def test_step14c5_the_viewmodel_carries_the_wording_of_both_levels():
    """E1: der Satz zur Stufe liegt oeffentlich im Modell, wie `PAPER_TRADING_NOTE`.

    Festlegung A pinnt Name und Form: eine Zuordnung von der Stufe auf eine Vorlage mit genau
    einem Platzhalter `{age}` - so benutzt `web/detail.py` den Text heute.
    """
    messages = viewmodel.PRICE_AGE_MESSAGES
    assert set(messages) == {viewmodel.PRICE_AGE_NOTICE, viewmodel.PRICE_AGE_WARN}
    for level, template in messages.items():
        assert isinstance(template, str), level
        fields = [name for _t, name, _s, _c in string.Formatter().parse(template) if name]
        assert fields == ["age"], (level, fields)
        assert template.format(age="").strip() != ""
    assert messages[viewmodel.PRICE_AGE_NOTICE] != messages[viewmodel.PRICE_AGE_WARN]


def test_step14c5_the_wording_is_written_down_exactly_once():
    """E1: "darf er nicht zweimal existieren" - der Satz steht in genau einer Datei (B).

    Gemessen an den Zeichenkettenliteralen des Syntaxbaums: eine Kopie in `cli.py` oder ein
    Rest in `web/detail.py` liefen beim naechsten Umbau auseinander.
    """
    for level, template in viewmodel.PRICE_AGE_MESSAGES.items():
        holders = [path.name for path in _sources() if template in _string_constants(path)]
        assert holders == [Path(viewmodel.__file__).name], (level, holders)


def test_step14c5_the_wording_did_not_change_with_the_move():
    """E1: "Der Wortlaut selbst aendert sich nicht" - die Zusicherungen aus 14c3 gelten weiter.

    14c3 prueft sie am gerenderten Detail (das Wort der Stufe, die genannte Schwelle); hier
    stehen dieselben Merkmale an der Quelle, damit der Umzug sie nicht still verliert.
    """
    notice = viewmodel.PRICE_AGE_MESSAGES[viewmodel.PRICE_AGE_NOTICE]
    warn = viewmodel.PRICE_AGE_MESSAGES[viewmodel.PRICE_AGE_WARN]
    assert "Hinweis" in notice
    assert "Warnung" in warn
    assert "price_age_notice_min" in notice
    assert "price_age_warn_min" in warn


def test_step14c5_no_module_of_the_web_package_reads_the_parameters():
    """E1/14c3: `web/` formatiert nur - der Umzug des Wortlauts aendert daran nichts.

    Uebernommen aus 14c3, weil dieser Schritt `web/detail.py` anfasst: ein `web/`-Modul, das
    `tradeup.params` liest, haette die Schwelle selbst in der Hand.
    """
    folder = Path(web_package.__file__).parent
    for source in sorted(folder.glob("*.py")):
        tree = ast.parse(source.read_text(encoding="utf-8"))
        imported: set[str] = set()
        for node in ast.walk(tree):
            if isinstance(node, ast.Import):
                imported.update(alias.name for alias in node.names)
            elif isinstance(node, ast.ImportFrom) and node.module:
                imported.add(node.module)
                imported.update(f"{node.module}.{alias.name}" for alias in node.names)
        assert "tradeup.params" not in imported, source.name


# --- E7: beide Stufen, beide Grenzen, in der Textausgabe ---------------------------------------

def test_step14c5_below_the_first_threshold_the_text_says_nothing():
    """#24: "Unterhalb der ersten Schwelle erscheint nichts" - auch in der Kommandozeile."""
    text = scan_text({1: NOTICE_MIN - _STEP})
    candidate = _view({1: NOTICE_MIN - _STEP}).candidates[0]
    assert candidate.price_age_level is None
    assert _field(text, "Preisdaten") == candidate.price_age_text
    for level in viewmodel.PRICE_AGE_MESSAGES:
        assert _message(level, candidate.price_age_text) not in text


def test_step14c5_without_a_cache_entry_the_text_keeps_the_dash():
    """#24: "Ohne Cache-Eintrag gibt es keine Stufe und keine Warnung, nur den Geviertstrich"."""
    text = scan_text({})
    assert _field(text, "Preisdaten") == viewmodel.EM_DASH
    for level in viewmodel.PRICE_AGE_MESSAGES:
        assert _message(level, viewmodel.EM_DASH) not in text


@pytest.mark.parametrize("extra", [0, _STEP])
def test_step14c5_the_notice_appears_from_its_threshold_on(extra):
    """#24: "dazwischen ein Hinweis" - auf der Schwelle (einschliesslich) und darueber (E7)."""
    ages = {1: NOTICE_MIN + extra}
    candidate = _view(ages).candidates[0]
    assert candidate.price_age_level == viewmodel.PRICE_AGE_NOTICE
    text = scan_text(ages)
    notice = _message(viewmodel.PRICE_AGE_NOTICE, candidate.price_age_text)
    assert text.count(notice) == 1
    assert _message(viewmodel.PRICE_AGE_WARN, candidate.price_age_text) not in text


@pytest.mark.parametrize("extra", [0, _STEP])
def test_step14c5_the_warning_appears_from_its_threshold_on(extra):
    """#24: "ab der zweiten eine Warnung" - einschliesslich, und sie verdraengt den Hinweis."""
    ages = {1: WARN_MIN + extra}
    candidate = _view(ages).candidates[0]
    assert candidate.price_age_level == viewmodel.PRICE_AGE_WARN
    text = scan_text(ages)
    warning = _message(viewmodel.PRICE_AGE_WARN, candidate.price_age_text)
    assert text.count(warning) == 1
    assert _message(viewmodel.PRICE_AGE_NOTICE, candidate.price_age_text) not in text


def test_step14c5_each_candidate_gets_its_own_line():
    """#24: die Stufe gilt je Kandidat - der eine ist alt, der andere nicht (E7)."""
    ages = {1: WARN_MIN, 2: NOTICE_MIN - _STEP}
    first, second = _view(ages, count=2).candidates
    text = scan_text(ages, count=2)
    assert text.count(_message(viewmodel.PRICE_AGE_WARN, first.price_age_text)) == 1
    for level in viewmodel.PRICE_AGE_MESSAGES:
        assert _message(level, second.price_age_text) not in text


# --- E2: eine eigene Zeile, angehaengt; die Zeile "Preisdaten" bleibt --------------------------

def test_step14c5_the_level_adds_exactly_one_line_and_changes_no_other(stale):
    """E2: "eine eigene Zeile, angehaengt" - und sonst kein Zeichen (Gegenprobe nach G).

    Verglichen wird derselbe Lauf mit und ohne Stufe: der Unterschied ist genau eine Zeile,
    alle uebrigen Zeilen stehen unveraendert und in derselben Reihenfolge.
    """
    with_level = scan_text({1: WARN_MIN})
    without_level = scan_text({1: WARN_MIN}, strip_level=True)
    line = _added_line(with_level, without_level)
    assert line.strip() == _level_line(viewmodel.PRICE_AGE_WARN, stale.price_age_text)


def test_step14c5_the_line_is_indented_like_the_other_lines_of_the_candidate():
    """E2: "dieselbe Behandlung" wie die Zeile zu `paper_trading_only` - dieselbe Einrueckung.

    Die Einrueckung wird aus der vorhandenen Zeile "Preisdaten" gelesen, nicht hingeschrieben.
    """
    with_level = scan_text({1: WARN_MIN})
    line = _added_line(with_level, scan_text({1: WARN_MIN}, strip_level=True))
    age_line = next(
        entry for entry in with_level.splitlines() if entry.strip().startswith("Preisdaten:")
    )
    indent = age_line[: len(age_line) - len(age_line.lstrip())]
    assert line.startswith(indent)
    assert line[len(indent)] != " "


def test_step14c5_the_line_stands_inside_the_candidate_block(stale):
    """E2: die Zeile gehoert zum Kandidaten, nicht in den Abschnitt aus 3.4 dahinter."""
    lines = scan_text({1: WARN_MIN}).splitlines()
    message = _level_line(viewmodel.PRICE_AGE_WARN, stale.price_age_text)
    position = next(index for index, line in enumerate(lines) if line.strip() == message)
    head = next(index for index, line in enumerate(lines) if line.startswith("Kandidat "))
    tail = next(index for index, line in enumerate(lines) if line.startswith("Nicht gescannt"))
    assert head < position < tail


def test_step14c5_the_line_follows_the_age_line_immediately(stale):
    """A2 (Teamleiter, 11.09.2026): die Stufe steht unmittelbar hinter dem Alter, das sie bewertet.

    Begruendung des Teamleiters: "steht sie am Ende des Blocks, muss der Leser zwischen Aussage
    und Bewertung hin und her springen." E2 laesst die Stelle innerhalb des Blocks offen (der
    Test darueber prueft nur das); hier wird sie festgenagelt. `paper_trading_only` bleibt
    davon unberuehrt, wo es steht - es gehoert zum Kandidaten als Ganzem, nicht zu einer
    einzelnen Kennzahl.
    """
    lines = scan_text({1: WARN_MIN}).splitlines()
    message = _level_line(viewmodel.PRICE_AGE_WARN, stale.price_age_text)
    position = next(index for index, line in enumerate(lines) if line.strip() == message)
    assert lines[position - 1].strip() == f"Preisdaten: {stale.price_age_text}"


def test_step14c5_the_age_line_itself_stays_untouched(stale):
    """E2: "Die vorhandene Zeile `Preisdaten: {price_age_text}` bleibt unveraendert stehen"."""
    text = scan_text({1: WARN_MIN})
    without_level = scan_text({1: WARN_MIN}, strip_level=True)
    assert _field(text, "Preisdaten") == stale.price_age_text
    assert _field(text, "Preisdaten") == _field(without_level, "Preisdaten")


# --- N2: ein Etikett, eine Bedeutung -----------------------------------------------------------

@pytest.mark.parametrize(
    "level,age",
    [(viewmodel.PRICE_AGE_NOTICE, NOTICE_MIN), (viewmodel.PRICE_AGE_WARN, WARN_MIN)],
)
def test_step14c5_no_label_appears_twice_in_a_candidate_block(level, age):
    """N2: im Block eines Kandidaten kommt kein Etikett zweimal vor (Lesekonvention aus 13b).

    Das Szenario traegt beides zugleich, und nur dieser Test tut das: `paper_trading_only`
    schreibt die Zeile "Hinweis: nur Paper-Trading (A1)", und der Wortlaut der ersten Stufe
    beginnt selbst mit "Hinweis:" - ohne eigenes Etikett stuenden zwei Zeilen mit demselben
    Etikett im Block, und `_field` (Festlegung A aus 13b) faende zu "Hinweis" zwei Werte.

    Geprueft wird die Sache, nicht die Schreibweise: gezaehlt werden alle Etiketten des Blocks.
    Der Test faellt also auch dann, wenn spaeter irgendein drittes Etikett doppelt vergeben
    wird - nicht nur bei diesen beiden Zeilen.
    """
    ages = {1: age}
    candidate = _view(ages, paper=True).candidates[0]
    assert candidate.price_age_level == level
    assert candidate.paper_trading_only
    text = scan_text(ages, paper=True)
    block = _candidate_block(text, candidate.index)
    assert _level_line(level, candidate.price_age_text) in [line.strip() for line in block]
    assert _field(text, "Hinweis") == viewmodel.PAPER_TRADING_NOTE
    labels = _labels(block)
    assert sorted({name for name in labels if labels.count(name) > 1}) == []


# --- E3: ohne Stufe aendert sich kein Zeichen --------------------------------------------------

def test_step14c5_without_a_level_the_text_is_byte_for_byte_the_one_of_today():
    """E3: die wichtigste Zusicherung des Schritts - der stille Fall bleibt, wie er war.

    Der Vergleichsstand stammt nicht aus diesem Test, sondern aus dem Code vor der Aenderung
    (Festlegung C); verglichen werden Bytes. Drei Kandidaten decken die drei stillen Faelle
    ab: ohne Cache-Eintrag, eben geholt, knapp unter der ersten Schwelle.
    """
    for candidate in _view(GOLDEN_AGES, count=GOLDEN_COUNT).candidates:
        assert candidate.price_age_level is None, candidate.index
    expected = json.loads(GOLDEN.read_text(encoding="utf-8"))["text"]
    assert scan_text(GOLDEN_AGES, count=GOLDEN_COUNT).encode("utf-8") == expected.encode("utf-8")


def test_step14c5_the_price_ages_of_step13b_stay_below_the_first_threshold():
    """E6: der gemessene Grund, warum `tests/test_step13b_cli.py` unberuehrt bleibt.

    Im Lauf jener Datei kommen genau drei Alter vor (0 min, kein Eintrag, 12 min; gemessen,
    siehe Kopf). Keines erreicht `price_age_notice_min`, also entsteht dort keine Stufe und
    keine zusaetzliche Zeile.
    """
    for minutes in STEP13B_AGES:
        candidate = _view({} if minutes is None else {1: minutes}).candidates[0]
        assert candidate.price_age_min == minutes
        assert candidate.price_age_level is None, minutes


# --- E4 und E5: JSON und Rechnung bleiben, wie sie sind ----------------------------------------

def test_step14c5_the_json_document_is_field_and_value_equal():
    """E4: "`json_payload` bleibt feldgleich und wertgleich" - die Stufe kommt nicht hinein.

    Verglichen wird der Lauf mit Stufe gegen denselben Lauf ohne Stufe (Festlegung G): das
    Dokument darf sich nicht um ein Feld und nicht um einen Wert unterscheiden.
    """
    ages = {1: WARN_MIN}
    assert scan_json(ages) == scan_json(ages, strip_level=True)


def test_step14c5_the_json_document_names_no_level():
    """E4: weder der Schluessel der Stufe noch ihr Satz stehen in der JSON-Ausgabe."""
    candidate = _view({1: WARN_MIN}).candidates[0]
    dumped = json.dumps(scan_json({1: WARN_MIN}), ensure_ascii=False)
    assert "price_age_level" not in dumped
    assert viewmodel.PRICE_AGE_WARN not in dumped
    assert _message(viewmodel.PRICE_AGE_WARN, candidate.price_age_text) not in dumped


def test_step14c5_the_level_moves_no_number_of_the_calculation():
    """E5: "`sell(o)` und der EV bleiben unberuehrt" - ein alter Preis wird nur kenntlich.

    Zwei Laeufe desselben Kandidaten, einmal uralt und einmal frisch: ausser dem Alter selbst
    ist das Dokument Feld fuer Feld dasselbe.
    """
    stale_doc = scan_json({1: WARN_MIN})["candidates"][0]
    fresh_doc = scan_json({1: NOTICE_MIN - _STEP})["candidates"][0]
    assert stale_doc["price_age_min"] != fresh_doc["price_age_min"]
    assert {key: value for key, value in stale_doc.items() if key != "price_age_min"} == {
        key: value for key, value in fresh_doc.items() if key != "price_age_min"
    }


def test_step14c5_the_level_changes_no_order():
    """E5: die Stufe ist kein Sortierschluessel - der alte Kandidat bleibt, wo er steht."""
    ages = {1: WARN_MIN, 2: NOTICE_MIN - _STEP}
    doc = scan_json(ages, count=2)
    plain = scan_json({1: NOTICE_MIN - _STEP, 2: NOTICE_MIN - _STEP}, count=2)
    assert [entry["target_skin_id"] for entry in doc["candidates"]] == [
        entry["target_skin_id"] for entry in plain["candidates"]
    ]


# --- E8: Web und Kommandozeile sagen denselben Satz --------------------------------------------

@pytest.mark.parametrize(
    "level,age",
    [(viewmodel.PRICE_AGE_NOTICE, NOTICE_MIN), (viewmodel.PRICE_AGE_WARN, WARN_MIN)],
)
def test_step14c5_web_and_command_line_say_the_same_sentence(level, age):
    """E8: derselbe Satz auf beiden Wegen, nachweislich aus derselben Quelle (Festlegung B).

    Der Satz kommt aus `viewmodel.PRICE_AGE_MESSAGES` (und steht nach dem Test oben nur dort);
    er erscheint unveraendert in der Textausgabe der Kommandozeile und im gerenderten Detail
    der Weboberflaeche. Ohne diese Zusicherung laufen die beiden Wortlaute auseinander.
    """
    ages = {1: age}
    view = _view(ages)
    candidate = view.candidates[0]
    assert candidate.price_age_level == level
    message = _message(level, candidate.price_age_text)
    state = webapp.AppState(view=view)
    path = layout.detail_path(candidate.index)
    rendered = webapp.route(*webapp.parse_target(path), state).body.decode("utf-8")
    assert message in rendered
    assert message in scan_text(ages)
