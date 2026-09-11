"""Schritt 14d1 - der Nenner des Anfragebudgets und die Stufe des Preisalters auf zwei Schirmen.

Spezifikation: docs/PLAN.md 3.4 ("Anfragebudget und Universum"), Aenderungsprotokoll v7.1
Eintrag #24 (Alter der Preisdaten, zweistufig bewertet), "Nutzerfluss" Schritt 5,
`docs/TASKS.md` Zeile 14d1 und der Entwurf `design/Tradeup Scanner.dc.html` (`statusCells`).

Plan-Wortlaut, der hier gesichert wird
=====================================

3.4: "Steam: `steam_rate_limit_per_min` (Default 20). Inspect: `inspect_rate_limit_per_sec`
(1). Bei `scan_interval_min = 30` stehen je Scan **600 Steam-Anfragen** ... zur Verfuegung."

#24: "... Unterhalb der ersten Schwelle erscheint nichts, dazwischen ein Hinweis, ab der
zweiten eine Warnung. Die Stufe aendert nur die Anzeige: `sell(o)` und der EV bleiben
unberuehrt - ein alter Preis wird nicht abgewertet, sondern kenntlich gemacht (nie
schaetzen). Ohne Cache-Eintrag gibt es keine Stufe und keine Warnung, nur den Geviertstrich."

Entwurf (`statusCells`), woertlich:

    { label: "Anfragen je Scan", value: s.scanning ? "…" : "184 / 600", color: INK },
    { label: "Budget",           value: "nicht aufgebraucht",           color: INK },

Entscheidungen des Teamleiters (verbindlich fuer Schritt 14d1)
=============================================================

E1. Der Nenner ist eine Aussage des Scans, keine der Oberflaeche. `RequestBudget.limit`
    (3.4: `steam_rate_limit_per_min` x `scan_interval_min`) reicht durch: `pipeline`
    traegt ihn neben `requests_used`, `viewmodel.ScanView` traegt ihn als Zahl und als
    fertigen Text. Die Weboberflaeche rechnet nichts und liest keine Parameter
    (Entscheidung 8 aus 14b).
E2. Kein zweiter Ort fuer dieselbe Zahl: der Nenner wird nicht in `viewmodel` aus
    `params.yaml` nachgerechnet, sondern kommt aus dem Budget, das der Scan benutzt hat.
    Sonst liefen Anzeige und Wirklichkeit auseinander, wenn jemand die Parameter zwischen
    Scan und Anzeige aendert.
E3. Die Schreibweise ist "<verbraucht> / <Nenner>" (Entwurf: "184 / 600"). Beide Zahlen
    kommen als fertiger Text aus dem Modell; `web/` setzt sie nicht selbst zusammen.
E4. Die Kachel "Budget" nach Entwurf. Wo der Entwurf etwas verlangt, das das Modell nicht
    traegt, wird nichts geraten - dann steht der Geviertstrich.
E5. Die Stufe des Preisalters steht auch auf Uebersicht (am besten Kandidaten) und in der
    Liste (je Zeile): eine kurze, maschinell pruefbare Markierung plus ein knapper
    sichtbarer Zusatz, nicht der ganze Satz aus `PRICE_AGE_MESSAGES`. Unterhalb der ersten
    Schwelle und ohne Cache-Eintrag erscheint nichts. Die Stufe aendert weiterhin nichts an
    der Rechnung und nichts an der Sortierung.
E6. Keine Nebenlaeufigkeit in diesem Schritt: kein Faden, kein Zustandsautomat, kein
    Ausloesen eines Scans (14d2). Der Zustand kommt weiter injiziert.
E7. `json_payload` darf um den Nenner wachsen - das waere eine echte neue Aussage des Scans,
    kein Anzeigewert. Ob er hineinkommt, entscheidet der Teamleiter; dieser Test laesst
    beide Entscheidungen offen (siehe `test_step14d1_json_payload_keeps_the_contract_open`).
E8. Die drei Kleinigkeiten der TASKS-Zeile (Zeilenlaenge `webapp.py`, `padding` in
    `web/html.py`, `"tag tag-neutral"` woertlich) sind Aufraeumarbeit ohne Verhalten; hier
    steht dazu nur die eine Zusicherung, die sich pruefen laesst, ohne den Wortlaut eines
    Stils festzuschreiben (`test_step14d1_no_module_repeats_the_chip_class_verbatim`).

Festlegungen dieses Tests (wo die Vorgabe offen war; hier gepinnt, weil zuerst geschrieben)
===========================================================================================

A.  Namen des Nenners: `pipeline.BuildResult.requests_limit` und
    `viewmodel.ScanView.requests_limit` / `.requests_limit_text` / `.requests_budget_text`.
    `requests_used` und `requests_used_text` bleiben, was sie sind (die blosse Zahl) - die
    Kommandozeile schreibt damit weiter "Anfragen: <n>", und ihr Textbild ist in
    `tests/fixtures/step14c5_cli_text_ohne_stufe.json` festgehalten.
B.  `requests_limit` ist `int | None` und hat in `BuildResult` die Vorbelegung `None`:
    "unbekannt" heisst Geviertstrich, nicht 600 (CLAUDE.md: nie schaetzen). Die Vorbelegung
    ist zugleich der Grund, dass die von Hand gebauten `BuildResult` der Schritte 13b/14a/14b
    und 14c unveraendert weiterlaufen - ein Pflichtfeld haette sechs bestehende Testdateien
    zerbrochen, und Tests werden nicht geaendert, um Code gruen zu bekommen.
C.  Die Kachel "Budget" zeigt den Zustand im Wortlaut des Entwurfs
    ("aufgebraucht"/"nicht aufgebraucht"). Er steht als eigenes Feld
    `viewmodel.ScanView.budget_state_text` neben `budget_exhausted_text` ("ja"/"nein"), weil
    Letzteres der Vertrag der Kommandozeile aus Schritt 13b ist (dort "Budget aufgebraucht:
    ja|nein") und der Warnungszeile im Detail. Ein Feld fuer beide Zwecke haette eines von
    beiden verbogen. ACHTUNG, Befund fuer den Teamleiter: damit verschwindet "nein" vom
    Uebersichtsschirm, und `tests/test_step14b_webapp.py:580`
    (`assert view.budget_exhausted_text in text`) faellt. Der Test wird nicht angefasst; der
    Befund steht in der Rueckmeldung.
D.  Die Markierung der Altersstufe ist das Attribut `data-price-age`, dessen Wert genau die
    Stufe des Modells ist (`viewmodel.PRICE_AGE_NOTICE` / `PRICE_AGE_WARN`) - dieselbe Form
    wie `data-warning` im Detail (Festlegung F aus 14c2) und `data-shared` an den Inputs.
    Ohne Stufe fehlt das Attribut ganz, statt einen Zustand zu behaupten (wie `data-active`
    bei `tag_chip(..., None)`).
E.  Der sichtbare Zusatz ist ein kurzes Wort je Stufe aus dem Modell:
    `viewmodel.PRICE_AGE_SHORT[level]`. Ein Wortlaut, ein Ort - wie `PRICE_AGE_MESSAGES`,
    dessen langer Satz mit demselben Wort beginnt ("Hinweis: ..." / "Warnung: ...").
F.  Das Szenario ist von Hand gebaut wie in 14b/14c/14c3: drei Kandidaten mit gleicher
    Bewertung und verschiedenen Ziel-Outcomes (verschieden, weil der Cache-Schluessel der
    Market-Hash-Name des Ziel-Outcomes ist), keiner mit einem anderen Warnmerkmal.
G.  Das Alter wird gesetzt, indem der Test einen `api_cache`-Eintrag mit
    `fetched_at = NOW - <Alter>` schreibt - denselben Weg, den `steam_client` geht (v7.1 #21).
H.  Kein eigener Parser: uebernommen ist der winzige HTML-Parser aus
    `tests/test_step14c_webapp.py` in derselben Form (Kopie, kein Import; `tests/` ist kein
    Paket). Enthalten ist nur, was hier gebraucht wird.
J.  Nachtrag des Teamleiters (Antwort A6 zu 14d1): die Zeilen der §2-Tabelle auf der
    Uebersicht tragen die Stufe ebenso wie die Zeilen der Liste. Dieselbe Zeile darf sich auf
    zwei Bildschirmen nicht verschieden verhalten - sonst lernt der Nutzer, der Uebersicht
    weniger zu trauen als der Liste. Die Markierung sitzt dort am `<tr>`: ein `<a>` darf keine
    Tabellenzeile umschliessen (14c2, Festlegung H von `web/overview.py`), und die Aussage
    gilt der Zeile, nicht einem Wort in ihr.
I.  Der Scan durch `pipeline` laeuft auf einem leeren Schema und ohne Collection: dann stellt
    niemand eine Anfrage, und geprueft wird genau das, worum es geht - dass der Nenner der
    des benutzten Budgets ist und nicht der des Restes. Ein Transport, der doch gerufen
    wuerde, ist ein Fehler (`_never`), kein stiller Netzwerkzugriff.

Was hier NICHT geprueft wird
============================

*   Nebenlaeufigkeit, das Ausloesen eines Scans, das "…" der Kachel waehrend eines laufenden
    Scans und die Akzentfarbe von "Letzter Scan" waehrend des Scans (Entwurf: `s.scanning`)
    - alles 14d2 (E6).
*   Der Wortlaut der langen Saetze zu den zwei Stufen (14c3/14c5) und die Warnungszeile im
    Detail - sie bleibt, wie sie ist.
*   Die Farbe (`color: INK`) der Statuskacheln: der Entwurf faerbt alle vier gleich, das ist
    keine Aussage des Modells.
*   Das Inspect-Budget aus 3.4 (`inspect_rate_limit_per_sec`): es gibt heute keinen
    Inspect-Weg (v7.1 #22), also auch keine verbrauchte Anfrage, die anzuzeigen waere.

Beruehrte Annahmen aus Anhang A: keine. Die zweite Schwelle aus #24 steht auf der
Handelssperre (A3), gemessen wird sie hier nicht.
"""
from __future__ import annotations

import ast
import dataclasses
import datetime
import json
from fractions import Fraction
from html.parser import HTMLParser
from pathlib import Path

import pytest

from tradeup import (
    db,
    params,
    pipeline,
    rules,
    search,
    steam_client,
    steam_listings,
    valuation,
    viewmodel,
    webapp,
)
from tradeup import web as web_package
from tradeup.schema.model import Schema, Skin
from tradeup.web import html as html_module
from tradeup.web import layout

_P = params.load()
UTC = datetime.UTC
NOW = datetime.datetime(2026, 9, 10, 12, tzinfo=UTC)

# --- Das Budget aus 3.4 (E1: die Zahl steht nur in params.yaml) --------------------------------

PARAMS_LIMIT = int(_P["steam_rate_limit_per_min"]) * int(_P["scan_interval_min"])
"""3.4: "Bei `scan_interval_min = 30` stehen je Scan 600 Steam-Anfragen zur Verfuegung"."""

SCAN_LIMIT = 41
"""Das Limit eines Scans, der mit anderen Parametern gelaufen ist (E2).

Die Zahl ist frei gewaehlt und bewusst keine, die sich aus `params.yaml` ergibt: ein Modell,
das den Nenner nachrechnet statt ihn zu uebernehmen, zeigte hier `PARAMS_LIMIT` und faellt.
Sie ist kein Rechenwert des Programms, sondern der Messwert dieses Tests.
"""

REQUESTS_USED = 2
"""Verbrauchte Anfragen des von Hand gebauten Scans (wie in 14c3)."""

SEPARATOR = " / "
"""Die Schreibweise des Entwurfs: "184 / 600" (E3)."""

# --- Die zwei Schwellen aus #24 (wie in 14c3: aus params.yaml, nie hingeschrieben) --------------

NOTICE_MIN = int(_P["price_age_notice_min"])
WARN_MIN = int(_P["price_age_warn_min"])
_STEP = 1
"""Ein Schritt der Einheit: "knapp unter der Schwelle" ist eine Minute darunter."""

# --- Szenario (Festlegung F) --------------------------------------------------------------------

COLLECTION = "collection-set-dust-2"

SAFARI = "skin-430436880a99"
M4A1S = "skin-2d90d1532701"
SG553 = "skin-473110a625aa"
SAFARI_NAME = "AK-47 | Safari Mesh"
M4A1S_NAME = "M4A1-S | VariCamo"
SG553_NAME = "SG 553 | Ultraviolet"

TARGETS = (SAFARI, M4A1S, SG553)
TARGET_NAME = {
    1: "AK-47 | Safari Mesh (Factory New)",
    2: "M4A1-S | VariCamo (Factory New)",
    3: "SG 553 | Ultraviolet (Factory New)",
}
"""Der Cache-Schluessel je Kandidat: der Market-Hash-Name seines Ziel-Outcomes (#24)."""

FLOAT_EXACT = "0.06519339233636856"
NORM_EXACT = 0.007018097751849409
OUT_FLOAT = 0.0038889681970750985
LISTING_BASE = "40386551"
CACHE_BODY = "{}"

C_MAX = 31000
HR_MIN = Fraction(1, 2)
PRICE_CENT = 1000
C_IN_CENT = PRICE_CENT * int(_P["n_inputs_standard"])
SELL_CENT = 13334
DISCOUNT = Fraction(1, 10)
EFFECTIVE_CENT = 12000
EV_EXACT = Fraction(EFFECTIVE_CENT)
HITRATE = Fraction(1)
"""Alle drei Kandidaten tragen dieselbe Bewertung - Unterschied ist allein das Alter (E5)."""

AGES = {1: WARN_MIN, 2: NOTICE_MIN, 3: NOTICE_MIN - _STEP}
"""Warnstufe, Hinweisstufe, unterhalb der ersten Schwelle - in dieser Reihenfolge."""

LEVEL_OF = {1: viewmodel.PRICE_AGE_WARN, 2: viewmodel.PRICE_AGE_NOTICE, 3: None}
"""Die Stufe, die `viewmodel.build` zu `AGES` liefern muss (#24, Schritt 14c3)."""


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
    """Drei Skins, eine Collection; keine Preise - `max_repeats` bleibt unbekannt (0.1)."""
    return search.Universe(
        skins={
            SAFARI: _skin(SAFARI, SAFARI_NAME),
            M4A1S: _skin(M4A1S, M4A1S_NAME),
            SG553: _skin(SG553, SG553_NAME),
        },
        collections={COLLECTION: rules.CollectionInfo(collection_id=COLLECTION, gold_pool=())},
        prices={},
        steam_listings=(),
        csfloat_listings=(),
        buy_orders=(),
        r=Fraction(str(_P["fx_r_initial"])),
    )


def _valuation() -> valuation.Valuation:
    """Die Bewertung aller drei Kandidaten: `ev_cent = floor(EV)`, `ROI = EV / C_total - 1`."""
    return valuation.Valuation(
        c_in_cent=C_IN_CENT,
        churn_cost_cent=0,
        c_total_cent=C_IN_CENT,
        ev_exact=EV_EXACT,
        ev_cent=int(EV_EXACT),
        roi=EV_EXACT / C_IN_CENT - 1,
        hitrate=HITRATE,
    )


def _candidate(target_skin_id: str) -> search.Candidate:
    """Ein Kandidat ohne jedes Warnmerkmal: exakt, ein Outcome mit `P(o) = 1` und Preis."""
    return search.Candidate(
        collection=COLLECTION,
        target_wear="FN",
        target_skin_id=target_skin_id,
        way="B1",
        status=search.STATUS_EXACT,
        inputs=tuple(
            search.CandidateInput(
                listing_id=f"{LISTING_BASE}{slot:02d}",
                marketplace=search.MARKET_STEAM,
                skin_id=SAFARI,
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
                wear="FN",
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
        paper_trading_only=False,
    )


def _request() -> search.SearchRequest:
    """Die Eingabe aus Nutzerfluss Schritt 1: Ziel-Wear nur FN."""
    return search.SearchRequest(
        c_max_cent=C_MAX, hitrate_min=HR_MIN, target_wears=("FN",), include_gold=False
    )


def _scan_result(*, exhausted: bool = False, limit: int | None = SCAN_LIMIT):
    """Ein `ScanResult` von Hand - so, wie `pipeline.run_scan` ihn liefern wuerde (14a).

    `limit` ist der Nenner des Scans (E1). `limit=None` baut den `BuildResult` ohne das Feld
    und prueft damit die Vorbelegung aus Festlegung B.
    """
    fields = {
        "universe": _universe(),
        "outcomes_in_universe": TARGETS,
        "inputs_in_universe": (SAFARI,),
        "skipped": (),
        "budget_exhausted": exhausted,
        "requests_used": REQUESTS_USED,
    }
    if limit is not None:
        fields["requests_limit"] = limit
    return pipeline.ScanResult(
        build=pipeline.BuildResult(**fields),
        result=search.SearchResult(
            candidates=tuple(_candidate(skin_id) for skin_id in TARGETS),
            way_a_throughput_by_skin={},
        ),
    )


def _view(ages=None, **kwargs) -> viewmodel.ScanView:
    """Das Modell zu drei Kandidaten; `ages` gibt je Kandidatennummer das Alter in Minuten.

    Wer in `ages` fehlt, hat keinen `pricehistory`-Eintrag im `api_cache`: sein Alter bleibt
    unbekannt und er traegt keine Stufe (#24).
    """
    conn = db.connect()
    try:
        for index, minutes in (ages or {}).items():
            db.put_cached(
                conn,
                steam_client.ENDPOINT_PRICEHISTORY,
                TARGET_NAME[index],
                (NOW - datetime.timedelta(minutes=minutes)).isoformat(),
                CACHE_BODY,
            )
        return viewmodel.build(_scan_result(**kwargs), _request(), NOW, conn)
    finally:
        conn.close()


def _state(ages=None, **kwargs) -> webapp.AppState:
    """Der Zustand der App (Entscheidung 3 aus 14b: injiziert, E6: kein Faden)."""
    return webapp.AppState(view=_view(ages, **kwargs), now=lambda: NOW)


@pytest.fixture
def view() -> viewmodel.ScanView:
    """Das Modell des Szenarios: Warnstufe, Hinweisstufe, stiller Kandidat."""
    return _view(AGES)


@pytest.fixture
def state() -> webapp.AppState:
    """Derselbe Zustand als App-Zustand."""
    return _state(AGES)


@pytest.fixture
def quiet() -> webapp.AppState:
    """Ein Zustand ohne jeden Cache-Eintrag: kein Alter, keine Stufe (#24)."""
    return _state({})


# --- Ein Scan durch `pipeline` (Festlegung I) ---------------------------------------------------

def _never(url: str) -> str:
    """Ein Transport, der nicht gerufen werden darf; ein Ruf ist ein Fehler, kein Ergebnis."""
    raise AssertionError(f"unerwartete Anfrage: {url}")


def _empty_schema() -> Schema:
    """Ein Schema ohne Skins: der Scan darauf stellt keine einzige Anfrage (Festlegung I)."""
    return Schema(
        skins={},
        collections={},
        gold_finishes={},
        excluded={},
        source_path="tests/test_step14d1_budget.py",
        source_sha256="0" * 64,
        skin_count=0,
    )


def _run_empty_scan(budget: steam_client.RequestBudget) -> pipeline.BuildResult:
    """`build_universe` mit diesem Budget - ohne Collection, also ohne Anfrage."""
    conn = db.connect()
    try:
        clients = pipeline.Clients(
            steam=steam_client.SteamClient(conn, _never, lambda: NOW, budget),
            listings=steam_listings.ListingsClient(conn, _never, lambda: NOW, budget),
            budget=budget,
        )
        return pipeline.build_universe(_empty_schema(), (), clients, _request(), NOW)
    finally:
        conn.close()


# --- Parser (Festlegung H: Kopie aus 14c, auf das Noetige gekuerzt) -----------------------------

_VOID = frozenset(
    {"area", "base", "br", "col", "embed", "hr", "img", "input", "link", "meta", "source", "wbr"}
)


class _Element:
    """Ein geschlossenes Element: Tag, Attribute, der enthaltene Text."""

    def __init__(self, tag, attrs):
        self.tag = tag
        self.attrs = dict(attrs)
        self.parts: list[str] = []
        self.children: list[_Element] = []

    @property
    def text(self) -> str:
        return " ".join("".join(self.parts).split())

    def get(self, name):
        return self.attrs.get(name)

    def descendants(self):
        """Alle enthaltenen Elemente, in Dokumentreihenfolge."""
        for child in self.children:
            yield child
            yield from child.descendants()

    def by_tag(self, tag):
        """Die enthaltenen Elemente eines Tags."""
        return [element for element in self.descendants() if element.tag == tag]


class _Document(HTMLParser):
    """Minimaler Strukturpruefer: unbalancierte Tags landen in `errors`."""

    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.stack: list[_Element] = []
        self.elements: list[_Element] = []
        self.errors: list[str] = []

    def handle_starttag(self, tag, attrs):
        if tag in _VOID:
            self.elements.append(_Element(tag, attrs))
            return
        self.stack.append(_Element(tag, attrs))

    def handle_startendtag(self, tag, attrs):
        self.elements.append(_Element(tag, attrs))

    def handle_endtag(self, tag):
        if tag in _VOID:
            return
        if not self.stack:
            self.errors.append(f"</{tag}> ohne offenes Element")
            return
        element = self.stack.pop()
        if element.tag != tag:
            self.errors.append(f"</{tag}> schliesst <{element.tag}>")
        self.elements.append(element)
        if self.stack:
            self.stack[-1].parts.append(f" {element.text} ")
            self.stack[-1].children.append(element)

    def handle_data(self, data):
        if self.stack:
            self.stack[-1].parts.append(data)

    def by_tag(self, tag):
        return [element for element in self.elements if element.tag == tag]


def _parse(response) -> _Document:
    """Rumpf als Dokument; unbalanciertes HTML ist ein Fehler, kein Ergebnis."""
    document = _Document()
    document.feed(response.body.decode("utf-8"))
    document.close()
    assert document.errors == [], document.errors
    assert document.stack == [], [element.tag for element in document.stack]
    return document


# --- Zugriffe auf die Seite ---------------------------------------------------------------------

def _get(state, path: str):
    """Eine Antwort ohne Socket - ueber denselben Weg wie `serve` (wie in 14b/14c)."""
    return webapp.route(*webapp.parse_target(path), state)


def _main(state, path: str) -> _Element:
    """Der Inhaltsbereich eines Bildschirms."""
    return _parse(_get(state, path)).by_tag("main")[0]


def _values(element) -> list[str]:
    """Die Texte aller Blattelemente eines Bereichs (Festlegung C aus 14c)."""
    parts = [element, *element.descendants()]
    return [part.text for part in parts if not part.children]


def _shows(element, value: str) -> bool:
    """Ein Blatt des Bereichs zeigt diesen Wert."""
    return any(value in leaf for leaf in _values(element))


def _section(main: _Element, prefix: str) -> _Element:
    """Der Bereich, dessen Ueberschrift so beginnt - als Element, nicht als Textstelle.

    Gesucht wird das `<section>` selbst und nicht der kleinste Block mit diesem Textanfang
    (so wie `_block` in 14c): der kleinste waere die Kopfzeile der Karte, und die Zusicherung
    ginge an der Karte vorbei.
    """
    blocks = [
        part
        for part in [main, *main.descendants()]
        if part.tag == "section" and part.text.startswith(prefix)
    ]
    assert len(blocks) == 1, prefix
    return blocks[0]


def _status_cell(main: _Element, label: str) -> _Element:
    """Die Statuskachel mit dieser Bezeichnung (Entwurf: `statusCells`, `html.status_cell`).

    Gesucht wird ueber die Struktur - Kachel mit einem Kind `.card-kicker`, dessen Text genau
    die Bezeichnung ist -, nicht ueber eine Zeichenkette irgendwo auf der Seite.
    """
    cells = [
        part
        for part in [main, *main.descendants()]
        if any(
            child.get("class") == "card-kicker" and child.text == label
            for child in part.children
        )
    ]
    assert len(cells) == 1, (label, [cell.tag for cell in cells])
    values = [child for child in cells[0].children if child.get("class") == "card-title"]
    assert len(values) == 1, label
    return values[0]


def _marked(element) -> list[_Element]:
    """Die Elemente mit einer Altersstufe (Festlegung D)."""
    return [
        part
        for part in [element, *element.descendants()]
        if part.get("data-price-age") is not None
    ]


def _rows(document) -> list[_Element]:
    """Die Zeilen der Kandidatenliste: die Links auf ein Detail, in Dokumentreihenfolge."""
    return [
        link
        for link in document.by_tag("a")
        if (link.get("href") or "").startswith(layout.DETAIL_PREFIX)
    ]


def _table_rows(document) -> list[_Element]:
    """Die Zeilen der §2-Tabelle der Uebersicht: die `<tr>`, die auf ein Detail verlinken (J)."""
    return [
        row
        for row in document.by_tag("tr")
        if any(
            (link.get("href") or "").startswith(layout.DETAIL_PREFIX)
            for link in row.by_tag("a")
        )
    ]


def _order(document) -> tuple[int, ...]:
    """Die Reihenfolge der angezeigten Kandidaten, gelesen aus den Detail-Links (14c)."""
    return tuple(
        int((link.get("href") or "").removeprefix(layout.DETAIL_PREFIX))
        for link in document.by_tag("a")
        if (link.get("href") or "").startswith(layout.DETAIL_PREFIX)
    )


# --- Der Nenner am Scan (E1) --------------------------------------------------------------------

def test_step14d1_the_scan_reports_the_limit_of_the_budget_it_used():
    """3.4/E1: `BuildResult` traegt den Nenner - das Limit des Budgets dieses Scans.

    Der Scan laeuft auf einem leeren Schema (Festlegung I): er stellt keine Anfrage, und
    genau darum ist sichtbar, dass der Nenner nicht aus dem Verbrauch stammt.
    """
    budget = steam_client.RequestBudget(SCAN_LIMIT)
    build = _run_empty_scan(budget)
    assert build.requests_limit == SCAN_LIMIT == budget.limit
    assert build.requests_used == 0
    assert build.budget_exhausted is False


def test_step14d1_the_denominator_is_the_limit_not_what_is_left():
    """3.4: der Nenner ist das Budget je Scan, nicht der Rest - `limit`, nicht `remaining`.

    Vor dem Scan ist schon etwas ausgegeben worden (v7.1 #21: der Cache traegt das Budget
    ueber Scans hinweg). Der Nenner bleibt das volle Limit, der Zaehler zaehlt nur diesen Lauf.
    """
    budget = steam_client.RequestBudget(SCAN_LIMIT)
    budget.spend()
    budget.spend()
    build = _run_empty_scan(budget)
    assert budget.remaining == SCAN_LIMIT - 2
    assert build.requests_limit == SCAN_LIMIT
    assert build.requests_used == 0


def test_step14d1_a_budget_from_params_carries_the_600_of_the_plan():
    """3.4: "Bei `scan_interval_min = 30` stehen je Scan 600 Steam-Anfragen zur Verfuegung".

    Der Test rechnet die Zahl aus den Parametern nach, statt sie hinzuschreiben (CLAUDE.md);
    dass es heute 600 sind, haelt `tests/test_step09_steam_client.py` fest.
    """
    build = _run_empty_scan(steam_client.RequestBudget.from_params())
    assert build.requests_limit == PARAMS_LIMIT


def test_step14d1_build_result_carries_the_limit_as_an_optional_field():
    """Festlegung B: `requests_limit` ist `int | None` mit der Vorbelegung `None`.

    Ohne Angabe ist der Nenner unbekannt - das ist keine 600 und keine 0, sondern nichts.
    Die Vorbelegung haelt zugleich die von Hand gebauten `BuildResult` der Schritte 13b, 14a,
    14b, 14c, 14c3, 14c4 und 14c5 am Leben, ohne einen einzigen bestehenden Test anzufassen.
    """
    fields = {field.name: field for field in dataclasses.fields(pipeline.BuildResult)}
    assert "requests_limit" in fields
    assert _scan_result(limit=None).build.requests_limit is None


# --- Der Nenner am Modell (E1, E2, E3) ----------------------------------------------------------

def test_step14d1_the_view_carries_the_denominator_as_number_and_text(view):
    """E1: `ScanView` traegt den Nenner als Zahl und als fertigen Text - `web/` rechnet nicht."""
    fields = {field.name for field in dataclasses.fields(viewmodel.ScanView)}
    assert {"requests_limit", "requests_limit_text", "requests_budget_text"} <= fields
    assert view.requests_limit == SCAN_LIMIT
    assert view.requests_limit_text == str(SCAN_LIMIT)


def test_step14d1_the_view_shows_the_limit_of_the_scan_not_the_one_of_the_params(view):
    """E2: kein zweiter Ort fuer dieselbe Zahl - angezeigt wird das Limit des Scans.

    Der Scan des Szenarios ist mit einem anderen Limit gelaufen, als `params.yaml` heute
    ergaebe. Ein Modell, das den Nenner nachrechnet, zeigte hier `PARAMS_LIMIT` - und die
    Anzeige liefe von der Wirklichkeit weg, sobald jemand die Parameter zwischen Scan und
    Anzeige verstellt.
    """
    assert SCAN_LIMIT != PARAMS_LIMIT
    assert view.requests_limit == SCAN_LIMIT
    assert str(PARAMS_LIMIT) not in view.requests_budget_text


def test_step14d1_the_budget_text_is_used_slash_limit(view):
    """E3: die Schreibweise des Entwurfs ist "<verbraucht> / <Nenner>" ("184 / 600")."""
    assert view.requests_used_text == str(REQUESTS_USED)
    assert view.requests_budget_text == f"{REQUESTS_USED}{SEPARATOR}{SCAN_LIMIT}"


def test_step14d1_without_a_limit_the_denominator_is_the_em_dash():
    """CLAUDE.md: fehlt der Nenner, steht der Geviertstrich - nie eine geratene 600.

    Der Zaehler bleibt sichtbar: verbraucht wurde, was verbraucht wurde; unbekannt ist allein,
    wogegen es zaehlt.
    """
    view = _view(limit=None)
    assert view.requests_limit is None
    assert view.requests_limit_text == viewmodel.EM_DASH
    assert view.requests_budget_text == f"{REQUESTS_USED}{SEPARATOR}{viewmodel.EM_DASH}"


def test_step14d1_requests_used_text_stays_the_bare_number(view):
    """Festlegung A: `requests_used_text` bleibt die blosse Zahl.

    Die Kommandozeile schreibt damit weiter "Anfragen: <n>" (Schritt 13b, Entscheidung 7);
    ihr Textbild liegt als Fixture vor (`tests/fixtures/step14c5_cli_text_ohne_stufe.json`).
    Der Nenner ist ein zweiter Wert, kein neues Format des ersten.
    """
    assert view.requests_used_text == str(REQUESTS_USED)
    assert SEPARATOR not in view.requests_used_text


def test_step14d1_the_viewmodel_does_not_read_the_two_budget_params():
    """E2: der Nenner wird im Anzeigemodell nicht aus `params.yaml` nachgerechnet.

    Geprueft wird die Quelle: taucht einer der beiden Schluessel in `viewmodel.py` oder in
    einem `web/`-Modul auf, hat dort jemand dieselbe Zahl ein zweites Mal gebildet - und
    genau das schliesst E2 aus.
    """
    sources = [Path(viewmodel.__file__), *sorted(Path(web_package.__file__).parent.glob("*.py"))]
    for source in sources:
        code = source.read_text(encoding="utf-8")
        assert "steam_rate_limit_per_min" not in code, source.name
        assert "scan_interval_min" not in code, source.name


# --- Die Statuszeile und die Kachel "Budget" (E3, E4) -------------------------------------------

def test_step14d1_status_row_shows_used_and_limit_in_one_cell(state, view):
    """Entwurf `statusCells`: die Kachel "Anfragen je Scan" zeigt "184 / 600" (E3).

    Geprueft wird der Text des Blattelements der Kachel, nicht ein Vorkommen irgendwo auf der
    Seite; zusammengesetzt hat ihn das Modell, nicht die Oberflaeche.
    """
    cell = _status_cell(_main(state, layout.OVERVIEW_PATH), "Anfragen je Scan")
    assert cell.text == view.requests_budget_text
    assert cell.text == f"{REQUESTS_USED}{SEPARATOR}{SCAN_LIMIT}"


def test_step14d1_status_row_shows_the_dash_when_the_limit_is_unknown():
    """CLAUDE.md: ohne Nenner steht der Geviertstrich auch auf der Seite - keine erfundene 600."""
    cell = _status_cell(_main(_state({}, limit=None), layout.OVERVIEW_PATH), "Anfragen je Scan")
    assert cell.text == f"{REQUESTS_USED}{SEPARATOR}{viewmodel.EM_DASH}"
    assert str(PARAMS_LIMIT) not in cell.text


def test_step14d1_the_budget_tile_is_named_and_worded_like_the_design(state, view):
    """E4/Entwurf: die Kachel heisst "Budget" und sagt "nicht aufgebraucht".

    Der Entwurf schreibt an dieser Stelle keinen Zahlenwert und keine zweite Aussage; mehr
    als den Zustand traegt das Modell dort auch nicht.
    """
    cell = _status_cell(_main(state, layout.OVERVIEW_PATH), "Budget")
    assert cell.text == view.budget_state_text == "nicht aufgebraucht"


def test_step14d1_the_budget_tile_says_it_when_the_budget_is_gone():
    """3.4/E4: ist das Budget aufgebraucht, sagt die Kachel genau das (Gegenprobe)."""
    state = _state({}, exhausted=True)
    cell = _status_cell(_main(state, layout.OVERVIEW_PATH), "Budget")
    assert cell.text == state.view.budget_state_text == "aufgebraucht"


def test_step14d1_the_state_text_is_a_second_field_and_not_the_cli_contract(view):
    """Festlegung C: `budget_exhausted_text` bleibt "ja"/"nein" - der Vertrag aus 13b.

    Die Kommandozeile schreibt "Budget aufgebraucht: ja|nein" (Schritt 13b, Entscheidung 7),
    das Detail baut daraus seine Warnungszeile. Der Wortlaut des Entwurfs steht daneben, er
    ersetzt ihn nicht.
    """
    fields = {field.name for field in dataclasses.fields(viewmodel.ScanView)}
    assert {"budget_exhausted_text", "budget_state_text"} <= fields
    assert view.budget_exhausted_text == "nein"
    assert _view({}, exhausted=True).budget_exhausted_text == "ja"


# --- Die Stufe des Preisalters auf der Uebersicht (E5) ------------------------------------------

def test_step14d1_the_model_carries_a_short_word_per_level():
    """E5/Festlegung E: der kurze Zusatz ist ein Wortlaut des Modells, keiner der Oberflaeche.

    Er passt zum langen Satz derselben Stufe (`PRICE_AGE_MESSAGES` beginnt mit demselben
    Wort): ein Wortlaut, ein Ort - sonst liefen kurze und lange Fassung auseinander.
    """
    short = viewmodel.PRICE_AGE_SHORT
    assert set(short) == {viewmodel.PRICE_AGE_NOTICE, viewmodel.PRICE_AGE_WARN}
    assert short[viewmodel.PRICE_AGE_NOTICE] != short[viewmodel.PRICE_AGE_WARN]
    for level, word in short.items():
        assert word.strip() != ""
        assert viewmodel.PRICE_AGE_MESSAGES[level].startswith(word), level


def test_step14d1_the_overview_marks_the_level_at_the_best_candidate(state, view):
    """E5: auf der Uebersicht wird die Stufe am besten Kandidaten kenntlich gemacht.

    Die Markierung ist maschinell pruefbar (`data-price-age` mit der Stufe des Modells,
    Festlegung D) und sichtbar (das kurze Wort der Stufe neben dem Alter). Der lange Satz aus
    `PRICE_AGE_MESSAGES` steht hier nicht - er gehoert in den Warnungsblock des Details.
    """
    best = view.best
    assert best.price_age_level == viewmodel.PRICE_AGE_WARN
    section = _section(_main(state, layout.OVERVIEW_PATH), "§1")
    marks = _marked(section)
    assert len(marks) == 1, [mark.text for mark in marks]
    assert marks[0].get("data-price-age") == best.price_age_level
    assert best.price_age_text in marks[0].text
    assert viewmodel.PRICE_AGE_SHORT[best.price_age_level] in marks[0].text
    assert viewmodel.PRICE_AGE_MESSAGES[best.price_age_level] not in section.text


def test_step14d1_the_overview_marks_nothing_without_a_level(quiet):
    """#24: "Ohne Cache-Eintrag gibt es keine Stufe und keine Warnung, nur den Geviertstrich"."""
    section = _section(_main(quiet, layout.OVERVIEW_PATH), "§1")
    assert _marked(section) == []
    for word in viewmodel.PRICE_AGE_SHORT.values():
        assert not _shows(section, word), word
    assert _shows(section, viewmodel.EM_DASH)


def test_step14d1_below_the_first_threshold_the_overview_stays_quiet():
    """#24: "Unterhalb der ersten Schwelle erscheint nichts" - auch keine leere Markierung.

    Das Alter selbst steht weiter da (Nutzerfluss 5); bewertet wird es nicht.
    """
    state = _state({1: NOTICE_MIN - _STEP})
    best = state.view.best
    assert best.price_age_level is None
    section = _section(_main(state, layout.OVERVIEW_PATH), "§1")
    assert _marked(section) == []
    assert _shows(section, best.price_age_text)


# --- Die Stufe des Preisalters in der Liste (E5) ------------------------------------------------

def test_step14d1_every_list_row_with_a_level_is_marked(state, view):
    """E5: in der Liste sieht der Nutzer, welche Kandidaten auf altem Preis stehen.

    Je Zeile dieselbe Markierung wie auf der Uebersicht (Festlegung D) und dasselbe kurze
    Wort; eine Zeile ohne Stufe traegt das Attribut gar nicht - "keine Stufe" ist kein
    Zustand, den man behaupten kann (wie `data-active` bei `tag_chip(..., None)`).
    """
    document = _parse(_get(state, layout.CANDIDATES_PATH))
    rows = _rows(document)
    assert len(rows) == len(view.candidates)
    for candidate, row in zip(view.candidates, rows, strict=True):
        level = LEVEL_OF[candidate.index]
        assert candidate.price_age_level == level, candidate.index
        assert row.get("data-price-age") == level, candidate.index
        if level is None:
            for word in viewmodel.PRICE_AGE_SHORT.values():
                assert not _shows(row, word), (candidate.index, word)
        else:
            assert _shows(row, viewmodel.PRICE_AGE_SHORT[level]), candidate.index
            assert _shows(row, candidate.price_age_text), candidate.index


def test_step14d1_the_overview_table_marks_its_rows_like_the_list(state, view):
    """E5/Festlegung J: dieselbe Zeile verhaelt sich auf beiden Bildschirmen gleich.

    Die §2-Tabelle der Uebersicht zeigt dieselben Kandidaten wie die Liste. Traegt eine Zeile
    ihre Stufe nur auf einem der beiden Bildschirme, waere die Uebersicht die unzuverlaessigere
    von beiden. Geprueft wird darum genau das, was auch die Liste zusichert: die Markierung am
    Zeilenelement (hier `<tr>`) und das kurze Wort in der Zeile.
    """
    rows = _table_rows(_parse(_get(state, layout.OVERVIEW_PATH)))
    assert len(rows) == len(view.candidates)
    for candidate, row in zip(view.candidates, rows, strict=True):
        level = LEVEL_OF[candidate.index]
        assert candidate.price_age_level == level, candidate.index
        assert row.get("data-price-age") == level, candidate.index
        if level is None:
            for word in viewmodel.PRICE_AGE_SHORT.values():
                assert not _shows(row, word), (candidate.index, word)
        else:
            assert _shows(row, viewmodel.PRICE_AGE_SHORT[level]), candidate.index
            assert _shows(row, candidate.price_age_text), candidate.index


def test_step14d1_the_list_marks_nothing_without_a_level(quiet):
    """#24: ohne Cache-Eintrag traegt keine Zeile eine Stufe und keine einen Zusatz."""
    document = _parse(_get(quiet, layout.CANDIDATES_PATH))
    rows = _rows(document)
    assert rows != []
    for row in rows:
        assert row.get("data-price-age") is None
        for word in viewmodel.PRICE_AGE_SHORT.values():
            assert not _shows(row, word), word


def test_step14d1_the_mark_uses_only_the_two_levels_of_the_model(state):
    """Festlegung D: der Wert der Markierung ist die Stufe des Modells, kein eigenes Wort."""
    known = {viewmodel.PRICE_AGE_NOTICE, viewmodel.PRICE_AGE_WARN}
    for path in (layout.OVERVIEW_PATH, layout.CANDIDATES_PATH):
        for mark in _marked(_main(state, path)):
            assert mark.get("data-price-age") in known, (path, mark.text)


# --- Die Stufe aendert nichts an Rechnung und Reihenfolge (E5) ----------------------------------

def test_step14d1_the_level_changes_neither_the_numbers_nor_their_display(view):
    """#24: "`sell(o)` und der EV bleiben unberuehrt" - drei Stufen, eine Bewertung.

    Die drei Kandidaten unterscheiden sich allein im Alter ihres Preises. Waere die Stufe in
    die Rechnung eingegangen ("alter Preis, also weniger wert"), stuende hier ein anderer EV -
    und das waere geschaetzt.
    """
    first, second, third = view.candidates
    for other in (second, third):
        assert other.ev_cent == first.ev_cent
        assert other.ev_exact == first.ev_exact
        assert other.roi == first.roi
        assert other.hitrate == first.hitrate
        assert other.c_total_cent == first.c_total_cent
        assert other.ev_text == first.ev_text
        assert other.roi_text == first.roi_text
        assert other.hitrate_text == first.hitrate_text
        for left, right in zip(other.outcomes, first.outcomes, strict=True):
            assert left.sell_cent == right.sell_cent
            assert left.effective_sell_cent == right.effective_sell_cent


def test_step14d1_the_level_changes_no_order_under_any_sort_key(state, quiet):
    """#24: die Stufe ist kein Sortierschluessel - sie aendert nur die Anzeige.

    Kandidat 1 traegt die Warnstufe. Wer die Stufe einrechnete ("altes zuletzt"), schoebe ihn
    ans Ende; bei Gleichstand bricht die Reihenfolge nach `index` auf (Entscheidung 3 aus
    14c2), also bleibt es unter jedem Schluessel bei (1, 2, 3).
    """
    for key in layout.SORT_KEYS:
        path = layout.sort_path(key)
        assert _order(_parse(_get(state, path))) == (1, 2, 3), key
        assert _order(_parse(_get(state, path))) == _order(_parse(_get(quiet, path))), key
    assert _order(_parse(_get(state, layout.OVERVIEW_PATH))) == (1, 2, 3)


# --- Vertraege (E7, E8) -------------------------------------------------------------------------

JSON_KEYS = {"candidates", "skipped", "budget_exhausted", "requests_used"}
"""Die Felder von `cli --json` seit Schritt 13b (14a, 14c3 halten sie fest)."""


def test_step14d1_json_payload_keeps_the_contract_open(view):
    """E7: der Nenner darf in die JSON-Ausgabe - ein Anzeigetext darf es nicht.

    Beide Entscheidungen des Teamleiters bleiben moeglich: die vier Felder aus Schritt 13b
    stehen unveraendert da, und wenn ein fuenftes hinzukommt, ist es der Nenner selbst
    (`requests_limit`, eine Aussage des Scans) und tragt die Zahl des Scans. Kein `*_text`
    wandert in den Vertrag - Formatierung ist Anzeige (Entscheidung 4 aus 14a).

    ACHTUNG: kommt `requests_limit` hinzu, fallen `test_step14a_json_payload_has_exactly_the
    _fields_of_step13b` und `test_step14c3_json_payload_keeps_exactly_the_fields_of_step13b`,
    die beide `set(payload) == {...}` pruefen. `tests/test_step13b_cli.py` prueft die
    Feldmenge nicht und bliebe gruen.
    """
    payload = viewmodel.json_payload(view)
    assert JSON_KEYS <= set(payload)
    assert payload["requests_used"] == REQUESTS_USED
    assert set(payload) - JSON_KEYS <= {"requests_limit"}
    if "requests_limit" in payload:
        assert payload["requests_limit"] == SCAN_LIMIT
    text = json.dumps(payload, ensure_ascii=False)
    for name in ("requests_budget_text", "requests_limit_text", "budget_state_text"):
        assert name not in text, name


def test_step14d1_an_unknown_denominator_stands_as_null_in_the_json():
    """A1/CLAUDE.md: fehlt der Nenner, traegt der Vertrag `null` - nie eine geratene 600.

    `test_step14d1_json_payload_keeps_the_contract_open` misst allein den bekannten Nenner; ein
    stiller Rueckfall auf das Budget aus `params.yaml` (`view.requests_limit or PARAMS_LIMIT`)
    liesse ihn gruen. Hier faellt er. Gemessen wird beides, was der Vertrag zusagt:

    *   Das Feld bleibt stehen. Die Feldmenge ist in `test_step14a_json_payload_has_exactly
        _the_fields_of_step13b`, `test_step14c3_json_payload_keeps_exactly_the_fields_of
        _step13b` und `test_step14c4_json_payload_keeps_its_fields_and_its_values` als
        Gleichheit gepinnt - ein bei unbekanntem Nenner weggelassenes Feld waere ein
        Vertragsbruch gegenueber jedem Leser, der die Felder zaehlt.
    *   Sein Wert ist `None` und serialisiert zu `null`; die 600 des Plans (3.4) steht nirgends
        im Dokument - weder als Wert dieses Feldes noch sonstwo.
    """
    payload = viewmodel.json_payload(_view(limit=None))
    assert set(payload) - JSON_KEYS == {"requests_limit"}
    assert payload["requests_limit"] is None
    assert payload["requests_used"] == REQUESTS_USED
    text = json.dumps(payload, ensure_ascii=False)
    assert '"requests_limit": null' in text
    assert json.loads(text)["requests_limit"] is None
    assert str(PARAMS_LIMIT) not in text


def test_step14d1_the_web_package_reads_no_parameters():
    """E1 (und Entscheidung 8 aus 14b): `web/` formatiert nur; es rechnet keine Zahl nach.

    Dieselbe Zusicherung wie in 14c3, hier fuer den Nenner: ein `web/`-Modul, das
    `tradeup.params` liest, haette das Budget selbst in der Hand.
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
        assert "params" not in {name.split(".")[-1] for name in imported}, source.name


def test_step14d1_no_module_repeats_the_chip_class_verbatim():
    """E8: `"tag tag-neutral"` steht einmal - in `web/html.py` als `CLASS_CHIP_OFF`.

    Woertlich wiederholt (heute in `web/detail.py`, `web/layout.py` und `web/overview.py`)
    liefe die Klasse beim naechsten Umbau des Design-Systems auseinander. Geprueft wird der
    Wert der Konstante, nicht ein hier hingeschriebener Stil.
    """
    folder = Path(web_package.__file__).parent
    for source in sorted(folder.glob("*.py")):
        if source.name == Path(html_module.__file__).name:
            continue
        code = source.read_text(encoding="utf-8")
        assert f'"{html_module.CLASS_CHIP_OFF}"' not in code, source.name


def test_step14d1_the_state_is_still_injected_and_nothing_starts_a_scan(state):
    """E6: keine Nebenlaeufigkeit in diesem Schritt - der Zustand kommt herein, fertig.

    Die Seite entsteht aus `AppState`; sie loest nichts aus, sie wartet auf nichts. Der Knopf
    "Scan starten" bleibt abgeschaltet, bis 14d2 ihn anschliesst.
    """
    document = _parse(_get(state, layout.OVERVIEW_PATH))
    buttons = document.by_tag("button")
    assert buttons != []
    for button in buttons:
        assert button.get("disabled") is not None, button.text
    assert isinstance(state.view, viewmodel.ScanView)
