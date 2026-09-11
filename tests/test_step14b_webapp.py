"""Schritt 14b - `webapp.py`: Routing als reine Funktion, `_ds/styles.css`, Bildschirm Uebersicht.

Spezifikation: docs/PLAN.md "Nutzerfluss" Schritte 1 und 5, 3.4 ("Was nicht im Universum ist,
wird nicht gescannt - das steht sichtbar in der App"), Anhang C (Bankroll-Warnung),
`docs/TASKS.md` Zeile 14b und der Entwurf `design/Tradeup Scanner.dc.html` (Bildschirm 1,
"Uebersicht") mit `design/README.md`.

Was hier geprueft wird
======================

Die Weboberflaeche zeigt an, was `viewmodel.ScanView` traegt - nicht mehr. Das Modell ist die
Datenquelle (Schritt 14a); die Anzeige rechnet nichts nach und formatiert nichts selbst
(Entscheidung 8). Geprueft werden Routing, Auslieferung des Stylesheets und der Rumpf des
Uebersichtsbildschirms.

Entscheidungen des Teamleiters (verbindlich fuer Schritt 14b)
============================================================

1.  Kein Socket in Tests. Transport und Inhalt sind getrennt: `route(path, query, state,
    method)` ist eine reine Funktion und wird ohne Netzwerk geprueft. `Response` ist eine
    frozen Dataclass mit `status: int`, `content_type: str`, `body: bytes` und `headers`.
    `serve(state, host, port)` ist der duenne `http.server`-Aufsatz und wird NICHT
    unit-getestet - nur seine Existenz und seine Signatur.
2.  Serverseitiges Rendern, Standardbibliothek, kein Framework, kein Build-Schritt. HTML wird
    mit `html.escape` gebaut; jeder Wert aus dem Modell wird escaped (Skin-Namen enthalten
    `|` und `★`). Antworten immer `charset=utf-8`.
3.  `AppState` haelt die aktuelle `viewmodel.ScanView` (oder `None`) und den Pfad zum
    Stylesheet. In 14b wird der Zustand injiziert; das Ausloesen eines Scans kommt in 14d.
    Ohne Ergebnis rendert die Uebersicht einen leeren Zustand mit Hinweis, keinen Fehler.
4.  Routen in 14b: `GET /` -> Uebersicht (HTML), `GET /_ds/styles.css` -> die Datei aus
    `design/_ds/styles.css` (Pfad ueber die Repo-Wurzel wie in `params.py`; fehlt die Datei,
    dann 404 mit klarer Meldung, niemals ein geratener Ersatz), alles andere -> 404. Andere
    Methoden als GET -> 405.
5.  Inhalt der Uebersicht nach dem Entwurf: Kopfzeile ("CS2 Trade-up Scanner", "Plan v7.1",
    drei Reiter), Statuszeile (Anfragen je Scan, Budget, Letzter Scan, Universum),
    "§1 - Bester Kandidat" (ROI, EV, HitRate, C_total, Contract, T_beschaffung, max_repeats,
    Alter der Preisdaten), "§2 - Kandidaten" als Tabelle (Nr, Ziel-Outcome, ROI, HitRate,
    Kosten C), "§4 - Nicht gescannt (3.4)" (Name und Grund) und die Seitenleiste
    "Auftrag"/"Filter". Die Seitenleiste ist ein Formular, das noch nichts abschickt.
6.  Nicht in 14b: "§3 - Von Filter 4 verworfen" (14e), Kandidatenliste und Detail (14c),
    Scan-Ausloesung und Fortschritt (14d), Preisverlauf und Params-Bildschirm (14f). Keine
    Platzhalter fuer Dinge, deren Form noch nicht feststeht.
7.  Die Bankroll-Warnung (Anhang C) wird angezeigt, wenn das Modell sie traegt. Die Schwelle
    rechnet die Weboberflaeche nicht. `ScanView` traegt heute weder Bankroll noch Warnung -
    darum steht in der Seitenleiste der Geviertstrich und es erscheint keine Warnung (siehe
    "Was der Entwurf verlangt und das Modell nicht liefert").
8.  Kein `float`, nirgends. Alle Zahlen kommen als fertige Texte aus dem Modell; die
    Weboberflaeche formatiert nur ueber die Formatierer aus `viewmodel` nach.

Festlegungen dieses Tests (aus den Entscheidungen abgeleitet, hier gepinnt)
==========================================================================

A.  Signatur: `route(path: str, query: Mapping[str, Sequence[str]], state: AppState,
    method: str = "GET") -> Response`. Die Anfrageparameter kommen bereits geparst herein
    (wie aus `urllib.parse.parse_qs`); in 14b wertet sie niemand aus, aber die Form steht
    fest, damit 14d/14e sie ohne Umbau benutzen koennen.
B.  404 und 405 antworten als `text/plain; charset=utf-8` mit einer Meldung im Rumpf; die
    405-Antwort traegt den Kopf `Allow: GET`. Ein 404 wegen fehlendem Stylesheet nennt den
    gesuchten Pfad - eine stille leere CSS-Antwort waere ein geratener Ersatz.
C.  Der aktive/inaktive Zustand eines Schalters steht als `data-active="true"|"false"` am
    Element. Die Auswahlliste der Wear-Stufen kommt aus `wear.ORDER` (das seinerseits
    `params.yaml` liest); welche davon aktiv sind, sagt allein das Modell
    (`view.target_wears`).
D.  (korrigiert vom Teamleiter) `isoformat` ist kein Anzeigewert. Der Entwurf zeigt das Alter
    des Scans relativ ("3 min"). Das Alter haengt vom Zeitpunkt des Aufrufs ab, nicht vom
    Scan; es gehoert damit in die Weboberflaeche und nicht ins Modell: `AppState` traegt ein
    Feld `now: Callable[[], datetime]` (Vorbelegung `lambda: datetime.now(UTC)`), und die
    Statuszeile rendert daraus das Alter in ganzen Minuten, mit dem genauen Zeitpunkt
    (`generated_at.isoformat(timespec="minutes")`) als `title`. `viewmodel.py` wird dafuer
    nicht angefasst.
E.  Traegt das Modell einen Wert der Seitenleiste nicht (ROI_min, StatTrak, Bankroll), steht
    dort `viewmodel.EM_DASH` - nie eine 0 (CLAUDE.md: eine 0 waere eine Aussage).
F.  Ohne Scan (`state.view is None`) erscheint der Hinweis `webapp.EMPTY_NOTE` und weder
    Statuszeile noch Kandidat noch Zahlen. Ein Scan ohne Kandidaten zeigt Statuszeile und
    "§4", aber ebenfalls den Hinweis statt eines besten Kandidaten.
G.  Das Szenario ist das aus Schritt 13a/14a, aber das Modell wird hier von Hand gebaut
    (`viewmodel.build` mit einem `search.Candidate` von Hand, wie in
    `tests/test_step14a_viewmodel.py`): geprueft wird die Anzeige, nicht die Pipeline. Die
    Zahlen sind dieselben - `C_in 11475`, `ROI 4706/34425`, `HitRate 2/3` - und damit
    dieselben Texte "114,75 €", "13,67 %", "66,67 %".

Was der Entwurf verlangt und das Modell (`viewmodel.ScanView`) heute nicht liefert
=================================================================================

Diese Felder zeigt der Entwurf, `ScanView` traegt sie nicht. Sie werden hier NICHT gerechnet
und NICHT geraten; die Tests pinnen den Geviertstrich bzw. das Fehlen:

*   `roiMinText` (Seitenleiste "ROI_min" und "min ..." am ROI des besten Kandidaten) -
    `SearchRequest` kennt kein `roi_min`; der Wert steht nur in `params.yaml`.
*   `statTrakState` - der Nutzerfluss nennt "StatTrak ja/nein", `SearchRequest` hat den
    Schalter nicht (siehe TASKS 13b, offener Punkt).
*   `bankrollEuro` und `bankrollWarning` (Anhang C) - das Modell traegt weder Bankroll noch
    Warnung; die Schwelle darf die Anzeige nicht rechnen (Entscheidung 7).
*   `statusCells[0]` "184 / 600" - das Modell traegt `requests_used`, nicht das Budget je
    Scan; angezeigt wird darum nur die benutzte Zahl.
*   "Letzter Scan" als Text ("3 min") - das Modell traegt `generated_at` als `datetime` ohne
    fertigen Text; das Alter rechnet die Weboberflaeche aus der Uhr in `AppState`, weil es
    zum Aufruf gehoert und nicht zum Scan (Festlegung D).
*   `collectionOptions` mit Klartextnamen ("The Dust 2 Collection") - das Modell traegt nur
    `collection_ids`; angezeigt wird die Id, kein geratener Name.
*   `sortOptions` (EV/ROI/Kosten) - Sortierung ist Schritt 14c; das Modell sortiert nicht
    (14a Festlegung E).

Beruehrte Annahmen aus Anhang A: keine.
"""
from __future__ import annotations

import datetime
import inspect
import re
from dataclasses import FrozenInstanceError, fields, is_dataclass
from fractions import Fraction
from html.parser import HTMLParser
from pathlib import Path

import pytest

from tradeup import db, params, pipeline, rules, search, valuation, viewmodel, wear, webapp
from tradeup.schema.model import Skin

_P = params.load()
UTC = datetime.UTC

# --- Szenario (Zahlen wie Schritt 13a/14a, Modell von Hand: Festlegung G) ----------------------

NOW = datetime.datetime(2026, 9, 7, 2, tzinfo=UTC)
LAST_SCAN_TEXT = "2026-09-07T02:00+00:00"

COLLECTION = "collection-set-dust-2"
SAFARI = "skin-430436880a99"
M4A1S = "skin-2d90d1532701"
SAFARI_NAME = "AK-47 | Safari Mesh"
M4A1S_NAME = "M4A1-S | VariCamo"
M4A1S_FN = "M4A1-S | VariCamo (Factory New)"
BIZON_FN = "PP-Bizon | Brass (Factory New)"
TEC9_FN = "Tec-9 | VariCamo (Factory New)"

C_MAX = 12000
HR_MIN = Fraction(1, 2)
C_IN = 11475
EV_CENT = 13043
ROI = Fraction(4706, 34425)
HITRATE = Fraction(2, 3)
SELL_M4A1S = 21739
T_DAYS = Fraction(11)
FIRST_LISTING = "552407901322620896"
FIRST_FLOAT = "0.06519339233636856"

C_IN_TEXT = "114,75 €"
ROI_TEXT = "13,67 %"
HITRATE_TEXT = "66,67 %"
C_MAX_TEXT = "120,00 €"
HR_MIN_TEXT = "50,00 %"

EM_DASH = viewmodel.EM_DASH

# Ein Name mit `&`, `<` und `"` (Entscheidung 2); so etwas kommt aus den Stammdaten herein.
NASTY_FINISH = 'A & B <script> "Zoll"'
NASTY_SKIPPED = 'AWP | <Redline> & "Rot" (FN)'


def _skin(skin_id: str, name: str) -> Skin:
    """Ein Stammdatensatz, damit das Modell einen Market-Hash-Namen bilden kann (14a, I)."""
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
    """Das Universum des Szenarios: zwei Skins, eine Collection (3.4)."""
    return search.Universe(
        skins={SAFARI: _skin(SAFARI, SAFARI_NAME), M4A1S: _skin(M4A1S, M4A1S_NAME)},
        collections={COLLECTION: rules.CollectionInfo(collection_id=COLLECTION, gold_pool=())},
        prices={},
        steam_listings=(),
        csfloat_listings=(),
        buy_orders=(),
        r=Fraction(str(_P["fx_r_initial"])),
    )


def _candidate() -> search.Candidate:
    """Der Kandidat des 13a-Szenarios von Hand; nur die Zahlen, die die Anzeige braucht."""
    n_inputs = int(_P["n_inputs_standard"])
    inputs = tuple(
        search.CandidateInput(
            listing_id=FIRST_LISTING if slot == 0 else f"listing-{slot}",
            marketplace=search.MARKET_STEAM,
            skin_id=SAFARI,
            float_text=FIRST_FLOAT,
            norm=0.007018097751849409,
            price_cent=1078,
        )
        for slot in range(n_inputs)
    )
    outcomes = (
        search.CandidateOutcome(
            skin_id=M4A1S,
            out_float=0.0038889681970750985,
            wear="FN",
            prob=HITRATE,
            sell_cent=SELL_M4A1S,
            discount=Fraction(1, 10),
            effective_sell_cent=19565,
            gold_item=None,
        ),
        search.CandidateOutcome(
            skin_id=SAFARI,
            out_float=0.0038889681970750985,
            wear="FN",
            prob=Fraction(1, 3),
            sell_cent=1000,
            discount=Fraction(1, 10),
            effective_sell_cent=900,
            gold_item=None,
        ),
    )
    return search.Candidate(
        collection=COLLECTION,
        target_wear="FN",
        target_skin_id=M4A1S,
        way="B1",
        status=search.STATUS_EXACT,
        inputs=inputs,
        outcomes=outcomes,
        avg_norm=0.007018097751849409,
        avg_norm_max=0.07,
        float_budget_per_slot=None,
        valuation=valuation.Valuation(
            c_in_cent=C_IN,
            churn_cost_cent=0,
            c_total_cent=C_IN,
            ev_exact=Fraction(39131, 3),
            ev_cent=EV_CENT,
            roi=ROI,
            hitrate=HITRATE,
        ),
        t_days=T_DAYS,
        shared_listing_ids=frozenset(),
        contract_type=search.CONTRACT_STANDARD,
        paper_trading_only=False,
    )


SKIPPED = (
    (BIZON_FN, pipeline.REASON_NO_PRICE),
    (TEC9_FN, pipeline.REASON_NO_LISTINGS),
    (TEC9_FN, pipeline.REASON_NO_ORDERBOOK),
)


def _scan_result(candidates=(), skipped=SKIPPED, universe=None):
    """Ein `ScanResult` von Hand - so, wie `pipeline.run_scan` ihn liefern wuerde (14a)."""
    build = pipeline.BuildResult(
        universe=_universe() if universe is None else universe,
        outcomes_in_universe=(M4A1S, SAFARI),
        inputs_in_universe=(SAFARI,),
        skipped=tuple(skipped),
        budget_exhausted=False,
        requests_used=11,
    )
    return pipeline.ScanResult(
        build=build,
        result=search.SearchResult(candidates=tuple(candidates), way_a_throughput_by_skin={}),
    )


def _request() -> search.SearchRequest:
    """Die Eingabe aus Nutzerfluss Schritt 1: Ziel-Wear nur FN, kein 5er-Gold-Pfad."""
    return search.SearchRequest(
        c_max_cent=C_MAX, hitrate_min=HR_MIN, target_wears=("FN",), include_gold=False
    )


def _view(scan) -> viewmodel.ScanView:
    """Das Anzeigemodell zu einem `ScanResult`; `conn` nur fuer das Alter der Preisdaten."""
    conn = db.connect()
    try:
        return viewmodel.build(scan, _request(), NOW, conn)
    finally:
        conn.close()


@pytest.fixture
def view() -> viewmodel.ScanView:
    """Das Modell des Gate-Szenarios: ein Kandidat, drei nicht gescannte Eintraege."""
    return _view(_scan_result((_candidate(),)))


@pytest.fixture
def state(view) -> webapp.AppState:
    """Der Zustand der App: das Modell plus der Pfad zum Stylesheet (Entscheidung 3)."""
    return webapp.AppState(view=view)


# --- Parser: "wohlgeformt genug" und Zugriff auf Elemente --------------------------------------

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


class _Document(HTMLParser):
    """Minimaler Strukturpruefer: unbalancierte Tags landen in `errors` (kein `float` noetig)."""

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

    def with_text(self, text):
        return [element for element in self.elements if element.text == text]


def _parse(response) -> _Document:
    """Rumpf als Dokument; unbalanciertes HTML ist ein Fehler, kein Ergebnis."""
    document = _Document()
    document.feed(response.body.decode("utf-8"))
    document.close()
    assert document.errors == [], document.errors
    assert document.stack == [], [element.tag for element in document.stack]
    return document


def _body(response) -> str:
    """Rumpf als Text - fuer Aussagen ueber sichtbare Texte."""
    return response.body.decode("utf-8")


def _status_cell(document, label):
    """Der Wert der Statuskachel mit dieser Bezeichnung (Entwurf: `statusCells`, 14d1).

    Gesucht wird ueber die Struktur - die Kachel hat ein Kind `.card-kicker` mit genau dieser
    Bezeichnung -, nicht ueber eine Zeichenkette irgendwo auf der Seite.
    """
    cells = [
        element
        for element in document.elements
        if any(
            child.get("class") == "card-kicker" and child.text == label
            for child in element.children
        )
    ]
    assert len(cells) == 1, label
    values = [child for child in cells[0].children if child.get("class") == "card-title"]
    assert len(values) == 1, label
    return values[0]


def _rows(document):
    """Die Zeilen der Kandidatentabelle als Liste von Zellentexten."""
    return [
        [cell.text for cell in row.children if cell.tag in ("td", "th")]
        for row in document.by_tag("tr")
    ]


# --- Modul und API (Entscheidung 1) ------------------------------------------------------------

def test_step14b_public_api_is_complete():
    """`route`, `serve`, `Response`, `AppState` und die Konstanten der Routen sind oeffentlich."""
    for name in (
        "route",
        "serve",
        "Response",
        "AppState",
        "OVERVIEW_PATH",
        "STYLESHEET_PATH",
        "STYLESHEET_FILE",
        "HTML_CONTENT_TYPE",
        "CSS_CONTENT_TYPE",
        "TEXT_CONTENT_TYPE",
        "EMPTY_NOTE",
    ):
        assert hasattr(webapp, name), name
    assert webapp.OVERVIEW_PATH == "/"
    assert webapp.STYLESHEET_PATH == "/_ds/styles.css"
    assert webapp.HTML_CONTENT_TYPE == "text/html; charset=utf-8"
    assert webapp.CSS_CONTENT_TYPE == "text/css; charset=utf-8"
    assert webapp.TEXT_CONTENT_TYPE == "text/plain; charset=utf-8"
    assert webapp.EMPTY_NOTE.strip() != ""


def test_step14b_response_is_a_frozen_dataclass_of_status_type_and_bytes():
    """Entscheidung 1: `Response` traegt Status, Content-Type, Rumpf als `bytes` und Header."""
    assert is_dataclass(webapp.Response)
    names = {field.name for field in fields(webapp.Response)}
    assert {"status", "content_type", "body", "headers"} <= names
    response = webapp.Response(status=200, content_type=webapp.TEXT_CONTENT_TYPE, body=b"x")
    assert isinstance(response.body, bytes)
    with pytest.raises(FrozenInstanceError):
        response.status = 500


def test_step14b_appstate_holds_the_model_and_the_stylesheet_path():
    """Entscheidung 3: der Zustand wird injiziert; das Stylesheet liegt in `design/_ds/`."""
    empty = webapp.AppState()
    assert empty.view is None
    assert isinstance(empty.stylesheet, Path)
    assert empty.stylesheet == params.PARAMS_PATH.parent / "design" / "_ds" / "styles.css"
    assert empty.stylesheet.is_file()
    assert webapp.STYLESHEET_FILE == empty.stylesheet


def test_step14b_route_signature_is_the_agreed_one():
    """Festlegung A: `route(path, query, state, method="GET")` - eine reine Funktion."""
    signature = inspect.signature(webapp.route)
    assert list(signature.parameters) == ["path", "query", "state", "method"]
    assert signature.parameters["method"].default == "GET"


def test_step14b_serve_exists_but_is_not_called():
    """Entscheidung 1: `serve(state, host, port)` ist der Transport - hier nur seine Form."""
    assert callable(webapp.serve)
    assert list(inspect.signature(webapp.serve).parameters) == ["state", "host", "port"]


def test_step14b_module_neither_reaches_the_network_nor_prints():
    """Kein `requests`, kein Socket beim Import (CLAUDE.md); der Import laeuft ja hier schon."""
    source = Path(inspect.getfile(webapp)).read_text(encoding="utf-8")
    assert "import requests" not in source
    assert "urllib.request" not in source
    assert re.search(r"^\s*print\(", source, re.MULTILINE) is None


# --- Routing (Entscheidung 4) ------------------------------------------------------------------

def test_step14b_overview_answers_200_as_utf8_html(state):
    """`GET /` liefert den Uebersichtsbildschirm als HTML in UTF-8 (Entscheidung 2)."""
    response = webapp.route("/", {}, state)
    assert response.status == 200
    assert response.content_type == webapp.HTML_CONTENT_TYPE
    assert isinstance(response.body, bytes)
    assert response.body.decode("utf-8").startswith("<!DOCTYPE html>")


def test_step14b_unknown_path_is_404_with_a_message(state):
    """Alles ausser `/` und dem Stylesheet ist 404 - kein stiller Umweg auf die Uebersicht."""
    response = webapp.route("/gibt-es-nicht", {}, state)
    assert response.status == 404
    assert response.content_type == webapp.TEXT_CONTENT_TYPE
    assert "/gibt-es-nicht" in _body(response)


def test_step14b_other_methods_than_get_are_405(state):
    """Festlegung B: die Seitenleiste schickt in 14b nichts ab - POST hat kein Ziel."""
    for method in ("POST", "PUT", "DELETE"):
        response = webapp.route("/", {}, state, method)
        assert response.status == 405, method
        assert ("Allow", "GET") in tuple(response.headers)
        assert _body(response).strip() != ""


def test_step14b_query_is_accepted_but_unused_in_this_step(state):
    """Festlegung A: die Parameter kommen geparst herein; 14b wertet sie noch nicht aus."""
    plain = webapp.route("/", {}, state)
    with_query = webapp.route("/", {"sort": ["roi"], "c_max": ["999"]}, state)
    assert with_query.status == 200
    assert with_query.body == plain.body


# --- Stylesheet (Entscheidung 4) ---------------------------------------------------------------

def test_step14b_stylesheet_is_served_from_design(state):
    """Der Entwurf wird unveraendert ausgeliefert (design/README.md).

    Verglichen wird byteweise, nicht als Text: Lesen als Text uebersetzt CRLF still zu LF, und
    mit `core.autocrlf=true` legt ein frischer Klon `design/_ds/styles.css` mit CRLF ab. Ein
    Textvergleich liesse eine ausgelieferte Umschrift der Datei durchgehen.
    """
    response = webapp.route("/_ds/styles.css", {}, state)
    assert response.status == 200
    assert response.content_type == webapp.CSS_CONTENT_TYPE
    assert "--color-accent" in _body(response)
    assert response.body == webapp.STYLESHEET_FILE.read_bytes()


def test_step14b_missing_stylesheet_is_404_and_never_an_invented_substitute(tmp_path, view):
    """Fehlt die Datei, sagt die App das - ein leeres CSS waere ein geratener Ersatz."""
    missing = tmp_path / "styles.css"
    state = webapp.AppState(view=view, stylesheet=missing)
    response = webapp.route("/_ds/styles.css", {}, state)
    assert response.status == 404
    assert response.content_type == webapp.TEXT_CONTENT_TYPE
    assert str(missing) in _body(response)
    assert response.body != b""


def test_step14b_stylesheet_is_served_byte_for_byte_even_with_crlf(tmp_path, view):
    """CRLF bleibt CRLF - die Zusicherung haengt nicht am Zeilenende des Arbeitsverzeichnisses.

    Der Test darueber vergleicht mit `STYLESHEET_FILE.read_bytes()` und sichert damit nur zu,
    dass ausgeliefert wird, was gerade auf der Platte liegt. Wie die Datei dort liegt, haengt
    am Klon: im Repo steht LF, ein frischer Klon mit `core.autocrlf=true` legt sie mit CRLF ab.
    Wo LF liegt, bliebe ein `read_text(...).encode(...)` in `_stylesheet` (universal newlines)
    unbemerkt. Hier wird die Datei selbst mit CRLF angelegt, deshalb faellt eine solche
    Umschrift in beiden Faellen auf - und "unveraendert" (design/README.md) heisst byteweise.
    """
    stylesheet = tmp_path / "styles.css"
    stylesheet.write_bytes(b":root {\r\n  --color-accent: #d4af37;\r\n}\r\n")
    state = webapp.AppState(view=view, stylesheet=stylesheet)
    response = webapp.route("/_ds/styles.css", {}, state)
    assert response.status == 200
    assert response.body == stylesheet.read_bytes()
    assert b"\r\n" in response.body


# --- Kopfzeile und Grundgeruest (Entscheidung 5) -----------------------------------------------

def test_step14b_page_is_well_formed_and_self_contained(state):
    """`html.parser` laeuft ohne Befund durch; DOCTYPE, `lang="de"`, Stylesheet-Link."""
    response = webapp.route("/", {}, state)
    document = _parse(response)
    text = _body(response)
    assert text.startswith("<!DOCTYPE html>")
    assert '<html lang="de">' in text
    stylesheets = [
        link.get("href")
        for link in document.by_tag("link")
        if (link.get("rel") or "") == "stylesheet"
    ]
    assert webapp.STYLESHEET_PATH in stylesheets
    assert "<script" not in text.lower()
    external = re.findall(r'https?://[^"\'\s]+', text)
    assert all("fonts.googleapis.com" in url or "fonts.gstatic.com" in url for url in external)


# `test_step14b_header_carries_brand_and_the_three_tabs` zog mit Schritt 14c2 nach
# `tests/test_step14c_webapp.py` um (dort `test_step14c_header_carries_brand_and_the_three_tabs`):
# seit Entscheidung 9 des Teamleiters ist "Kandidaten" ein Link, und die Zusicherung "kein
# `href`, der ins Leere fuehrt" gilt jetzt fuer alle drei Bildschirme zugleich. Sie ist umgezogen
# und erweitert, nicht entfallen.


def test_step14b_status_row_shows_requests_budget_last_scan_and_universe(state, view):
    """Entwurf `statusCells`; die Werte kommen aus dem Modell (Entscheidung 8, Festlegung D).

    Die Zusicherung zur Kachel "Budget" ist mit Schritt 14d1 schaerfer geworden (Freigabe des
    Teamleiters, Antwort A3): sie war "irgendwo im Rumpf steht `budget_exhausted_text`" und
    ist jetzt "der Blatttext der Kachel ist genau `budget_state_text`". Damit bleibt gepinnt,
    welches Feld die Kachel zeigt - seit 14d1 der Wortlaut des Entwurfs ("nicht aufgebraucht")
    statt des "ja"/"nein", das der Kommandozeile aus 13b gehoert. Beide Texte entstehen aus
    demselben `budget_exhausted` und koennen einander nicht widersprechen.
    """
    document = _parse(webapp.route("/", {}, state))
    text = _body(webapp.route("/", {}, state))
    for label in ("Anfragen je Scan", "Budget", "Letzter Scan", "Universum"):
        assert label in text, label
    assert view.requests_used_text == "11"
    assert "11" in text
    assert _status_cell(document, "Budget").text == view.budget_state_text
    assert view.collection_count_text == "1 Collections"
    assert view.collection_count_text in text
    assert any("Universum" in element.text for element in document.elements)


def test_step14b_last_scan_shows_the_age_at_the_time_of_the_request(view):
    """Festlegung D: das Alter kommt aus der Uhr in `AppState`, nicht aus dem Modell."""
    def clock():
        return NOW + datetime.timedelta(minutes=3)

    document = _parse(webapp.route("/", {}, webapp.AppState(view=view, now=clock)))
    assert any(element.text == "3 min" for element in document.elements)


def test_step14b_last_scan_carries_the_exact_moment_as_a_title(view):
    """Festlegung D: der genaue Zeitpunkt geht nicht verloren - er steht als `title` daran."""
    def clock():
        return NOW + datetime.timedelta(minutes=3)

    document = _parse(webapp.route("/", {}, webapp.AppState(view=view, now=clock)))
    assert LAST_SCAN_TEXT == view.generated_at.isoformat(timespec="minutes")
    titled = [element for element in document.elements if element.get("title") == LAST_SCAN_TEXT]
    assert [element.text for element in titled] == ["3 min"]


# --- §1 Bester Kandidat (Nutzerfluss 5) --------------------------------------------------------

def test_step14b_best_candidate_shows_the_known_numbers_of_the_13a_scenario(state, view):
    """Gate: ROI, EV, HitRate, C_total und der Ziel-Skin des Szenarios stehen im Rumpf."""
    text = _body(webapp.route("/", {}, state))
    best = view.best
    assert best is not None
    assert "§1 — Bester Kandidat" in text
    assert C_IN_TEXT == best.c_total_text and C_IN_TEXT in text
    assert ROI_TEXT == best.roi_text and ROI_TEXT in text
    assert HITRATE_TEXT == best.hitrate_text and HITRATE_TEXT in text
    assert best.ev_text in text
    assert best.target_skin_id == M4A1S
    assert best.target_market_hash_name_text == M4A1S_FN
    assert M4A1S_FN in text
    for label in ("ROI", "EV", "HitRate", "C_total", "Contract"):
        assert label in text, label


def test_step14b_best_candidate_shows_procurement_repeats_and_price_age(state, view):
    """Nutzerfluss 5: "T_beschaffung, max_repeats, Alter der Preisdaten" stehen dabei."""
    text = _body(webapp.route("/", {}, state))
    best = view.best
    assert "T_beschaffung" in text
    assert "max_repeats" in text
    assert best.t_days_text in text
    assert best.max_repeats_text in text
    assert best.price_age_text in text
    assert best.status in text
    assert best.contract_type in text
    assert best.way in text


# --- §2 Kandidaten (Entwurf: Tabelle) ----------------------------------------------------------

def test_step14b_candidate_table_has_the_columns_of_the_design(state, view):
    """Entwurf: Nr, Ziel-Outcome, ROI, HitRate, Kosten C - eine Zeile je Kandidat."""
    document = _parse(webapp.route("/", {}, state))
    text = _body(webapp.route("/", {}, state))
    assert "§2 — Kandidaten" in text
    headers = [cell.text for cell in document.by_tag("th")]
    assert headers == ["Nr", "Ziel-Outcome", "ROI", "HitRate", "Kosten C"]
    rows = [row for row in _rows(document) if row and row[0] not in ("Nr",)]
    assert len(rows) == len(view.candidates) == 1
    row = " ".join(rows[0])
    assert str(view.candidates[0].index) in row
    assert M4A1S_FN in row
    assert ROI_TEXT in row
    assert HITRATE_TEXT in row
    assert C_IN_TEXT in row


# --- §4 Nicht gescannt (3.4) -------------------------------------------------------------------

def test_step14b_not_scanned_section_names_every_entry_with_its_reason(state, view):
    """3.4: "Was nicht im Universum ist, wird nicht gescannt - das steht sichtbar in der App"."""
    text = _body(webapp.route("/", {}, state))
    assert "§4 — Nicht gescannt (3.4)" in text
    assert len(view.skipped) == 3
    for entry in view.skipped:
        assert entry.market_hash_name in text
        assert entry.reason in text
    assert pipeline.REASON_NO_PRICE in text
    assert pipeline.REASON_NO_LISTINGS in text
    assert pipeline.REASON_NO_ORDERBOOK in text


def test_step14b_rejected_section_is_not_built_in_this_step(state):
    """Entscheidung 6: "§3 - Von Filter 4 verworfen" ist Schritt 14e - kein Platzhalter."""
    text = _body(webapp.route("/", {}, state))
    assert "§3" not in text
    assert "verworfen" not in text


# --- Seitenleiste Auftrag/Filter (Nutzerfluss 1) -----------------------------------------------

def test_step14b_sidebar_shows_the_order_from_the_model(state, view):
    """Nutzerfluss 1: C_max und HR_min stehen als Text des Modells in der Seitenleiste."""
    text = _body(webapp.route("/", {}, state))
    assert "Auftrag" in text
    assert "Filter" in text
    assert "C_max" in text
    assert view.c_max_text == C_MAX_TEXT and C_MAX_TEXT in text
    assert "HR_min" in text
    assert view.hitrate_min_text == HR_MIN_TEXT and HR_MIN_TEXT in text


def test_step14b_sidebar_marks_the_target_wears_from_the_model(state, view):
    """Festlegung C: die Stufen kommen aus `wear.ORDER`, die aktive Auswahl aus dem Modell."""
    document = _parse(webapp.route("/", {}, state))
    stages = {}
    for element in document.elements:
        if element.get("data-active") is not None and element.text in wear.ORDER:
            stages[element.text] = element.get("data-active")
    assert set(stages) == set(wear.ORDER)
    assert view.target_wears == ("FN",)
    assert stages["FN"] == "true"
    assert all(value == "false" for stage, value in stages.items() if stage != "FN")


def test_step14b_sidebar_shows_collections_and_the_gold_switch(state, view):
    """Die Collections des Universums (3.4) und der 5er-Schalter kommen aus dem Modell."""
    document = _parse(webapp.route("/", {}, state))
    text = _body(webapp.route("/", {}, state))
    assert view.collection_ids == (COLLECTION,)
    assert COLLECTION in text
    assert "Gold" in text
    gold = [
        element
        for element in document.elements
        if element.get("data-active") is not None and "Gold" in element.text
    ]
    assert len(gold) == 1
    assert view.include_gold is False
    assert gold[0].get("data-active") == "false"


def test_step14b_sidebar_shows_a_dash_where_the_model_carries_nothing(state):
    """Festlegung E: ROI_min, StatTrak und Bankroll fehlen im Modell - Geviertstrich, keine 0.

    Die Null-Zusicherung sitzt auf den Blaettern (Elemente ohne Kinder) und nicht auf dem
    Rumpf, weil ein Betrag wie "120,00 €" die Zeichenfolge "0,00 €" als Teilstring enthaelt:
    gemeint ist "kein Nullwert als eigener Anzeigewert", nicht "die Zeichenfolge kommt
    nirgends vor".
    """
    document = _parse(webapp.route("/", {}, state))
    text = _body(webapp.route("/", {}, state))
    for label in ("ROI_min", "StatTrak", "Bankroll"):
        assert label in text, label
        holders = [
            element
            for element in document.elements
            if label in element.text and EM_DASH in element.text
        ]
        assert holders != [], label
    leaves = [element.text for element in document.elements if element.children == []]
    assert "0,00 €" not in leaves
    assert "0,00 %" not in leaves


# `test_step14b_sidebar_form_does_not_submit_yet` zog mit Schritt 14d3 nach
# `tests/test_step14d3_scananzeige.py` um. Die Zusicherung war der Zwischenstand von 14b ("does
# not submit **yet**"): das Formular der Seitenleiste traegt weder `action` noch `method="post"`,
# und jeder Knopf ist abgeschaltet. Entscheidung D10 des Teamleiters dreht genau das um - aus
# dem abgeschalteten Knopf wird das Start-Formular. Der Ersatz steht in drei Stuecken und ist
# schaerfer, nicht schwaecher: `test_step14d3_the_sidebar_button_became_a_form_to_the_scan_route`
# (das Formular geht auf `/scan` und traegt `method="post"`),
# `test_step14d3_no_form_of_the_page_leads_nowhere` (kein Formular fuehrt ins Leere - jedes ohne
# `action` bleibt bei `GET`, jedes andere Ziel antwortet) und
# `test_step14d3_without_a_holder_the_button_stays_off` (ohne eingerichteten Halter bleibt jeder
# Knopf abgeschaltet - das Verhalten aus 14b, jetzt an seiner Bedingung festgemacht).


def test_step14b_no_bankroll_warning_without_a_bankroll_in_the_model(state):
    """Entscheidung 7/Anhang C: ohne Bankroll im Modell rechnet die Anzeige keine Schwelle."""
    text = _body(webapp.route("/", {}, state))
    assert "Anhang C" not in text
    assert "Positionsgröße" not in text
    assert "position_size" not in text


# --- Leerer Zustand (Entscheidung 3, Festlegung F) ---------------------------------------------

def test_step14b_overview_without_a_scan_shows_a_note_and_no_numbers():
    """Ohne Ergebnis ist die Uebersicht leer und sagt das - kein Fehler, kein Kandidat."""
    response = webapp.route("/", {}, webapp.AppState())
    assert response.status == 200
    assert response.content_type == webapp.HTML_CONTENT_TYPE
    document = _parse(response)
    text = _body(response)
    assert webapp.EMPTY_NOTE in text
    assert "Anfragen je Scan" not in text
    assert "§1" not in text
    assert _rows(document) == []
    assert re.search(r"\d,\d\d\s*[€%]", text) is None


def test_step14b_overview_with_a_scan_without_candidates_stays_honest():
    """Ein Scan ohne Treffer zeigt Statuszeile und §4 - aber keinen erfundenen Kandidaten."""
    response = webapp.route("/", {}, webapp.AppState(view=_view(_scan_result())))
    assert response.status == 200
    document = _parse(response)
    text = _body(response)
    assert webapp.EMPTY_NOTE in text
    assert "Anfragen je Scan" in text
    assert "§4 — Nicht gescannt (3.4)" in text
    assert BIZON_FN in text
    assert [row for row in _rows(document) if row and row[0] != "Nr"] == []
    assert ROI_TEXT not in text
    assert C_IN_TEXT not in text


# --- Escaping (Entscheidung 2) -----------------------------------------------------------------

def test_step14b_values_from_the_model_are_escaped():
    """Skin-Namen tragen `|`, `★`, und Quellen koennen `&`, `<` und `"` liefern."""
    scan = _scan_result(skipped=((NASTY_SKIPPED, pipeline.REASON_NO_PRICE),))
    response = webapp.route("/", {}, webapp.AppState(view=_view(scan)))
    assert response.status == 200
    text = _body(response)
    assert NASTY_SKIPPED not in text
    assert "&lt;Redline&gt;" in text
    assert "&amp;" in text
    assert "<script>" not in text
    document = _parse(response)
    assert any(NASTY_SKIPPED in element.text for element in document.elements)


def test_step14b_gold_names_with_star_and_pipe_survive_the_rendering():
    """Ein Gold-Outcome traegt `★` und `|`; der Name darf weder brechen noch verschwinden."""
    item = ("Bayonet", NASTY_FINISH, False)
    name = pipeline.gold_market_hash_name(item, "FN")
    candidate = _candidate()
    outcome = search.CandidateOutcome(
        skin_id=name,
        out_float=0.05,
        wear="FN",
        prob=Fraction(1),
        sell_cent=SELL_M4A1S,
        discount=Fraction(1, 10),
        effective_sell_cent=19565,
        gold_item=item,
    )
    gold = search.Candidate(
        collection=candidate.collection,
        target_wear="FN",
        target_skin_id=name,
        way="A",
        status=search.STATUS_PLANNED,
        inputs=candidate.inputs,
        outcomes=(outcome,),
        avg_norm=candidate.avg_norm,
        avg_norm_max=candidate.avg_norm_max,
        float_budget_per_slot=0.0699,
        valuation=candidate.valuation,
        t_days=T_DAYS,
        shared_listing_ids=frozenset(),
        contract_type=search.CONTRACT_GOLD,
        paper_trading_only=True,
    )
    response = webapp.route("/", {}, webapp.AppState(view=_view(_scan_result((gold,)))))
    document = _parse(response)
    text = _body(response)
    assert "★" in text
    assert "&lt;script&gt;" in text
    assert "<script" not in text.lower()
    assert any(name in element.text for element in document.elements)
    assert viewmodel.PAPER_TRADING_NOTE in text


# --- UTF-8 und Rumpf als bytes (Entscheidung 2) ------------------------------------------------

def test_step14b_every_response_is_utf8_bytes(state):
    """Jede Antwort nennt `charset=utf-8` und traegt einen dekodierbaren Rumpf."""
    responses = [
        webapp.route("/", {}, state),
        webapp.route("/_ds/styles.css", {}, state),
        webapp.route("/nichts", {}, state),
        webapp.route("/", {}, state, "POST"),
    ]
    for response in responses:
        assert isinstance(response.body, bytes)
        assert "charset=utf-8" in response.content_type
        response.body.decode("utf-8")
