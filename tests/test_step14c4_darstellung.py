"""Schritt 14c4 - die Anzeigefehler der Augenscheine (Darstellung, kein neues Verhalten).

Spezifikation: `docs/TASKS.md` Zeile 14c4, der Entwurf `design/Tradeup Scanner.dc.html`
(`chip(on, block)` und der Warnungsblock im Abschnitt `isDetail`), das Design-System
`design/_ds/styles.css` (Token und `.tag`-Klassen), docs/PLAN.md "Nutzerfluss" Schritt 5
(Alter der Preisdaten) und Festlegung D aus 14b (Alter des Scans, Vorzeichen bleibt sichtbar).

Was dieser Schritt ist - und was er nicht ist
=============================================

Ein Korrekturschritt: es kommt kein Verhalten hinzu und keine Zahl in die Rechnung. Was sich
aendert, ist ausschliesslich, was ein Mensch sieht. `sell(o)`, EV, ROI, HitRate, die
Sortierung, `price_age_min`, `price_age_level` und die Felder von `json_payload` bleiben, wie
sie sind; die letzten beiden Punkte sind hier als Ausschluss gepruefte Zusicherungen.

Die fuenf Punkte (jeder Test nennt in seinem Docstring den seinen)
==================================================================

P1. Der aktive Schalter ist unsichtbar: `web/html.py:tag_chip` und
    `web/candidates.py:_sort_links` setzen `data-active` richtig, faerben aber
    `tag tag-accent` gegen `tag tag-neutral` - nach `design/_ds/styles.css` sind das
    `--color-accent-100` (#fff2ef) gegen `--color-neutral-100` (#f8f4f4) auf dem Kartengrund
    `--color-surface` (#eae9e9), also zwei Weisstoene. Der Entwurf fuellt den aktiven
    Schalter mit dem Akzent selbst und setzt die Schrift auf den hellen Grund
    (`chip(on)`: `background: accent; color: #fff`). Betroffen sind die Sortierschalter der
    Liste und die Schalter der Seitenleiste.
P2. Die Warnungszeilen im Detail benutzen `STYLE_LINE` mit `justify-content:space-between` -
    den Stil fuer "Bezeichnung links, Wert rechts". Das Ausrufezeichen steht damit links und
    der Text am rechten Rand. Der Entwurf hat dort ein Raster
    `grid-template-columns: 22px minmax(0,1fr)` mit `gap: 8px`.
P3. Das Alter ist ab einer Stunde unlesbar ("3870 min" beim Scan, "1445 min alt" bei den
    Preisdaten). Beide bekommen denselben oeffentlichen Formatierer aus `viewmodel.py`.
P4. `web/detail.py:116-117` sagt "verglichen wird ... gegen die Konstanten des Modells", der
    Code prueft `is not None` und schlaegt im Woerterbuch nach - nur eine Formulierung.
P5. Zwei ueberholte Kommentarstellen in `tests/test_step14c_webapp.py`.

P4 und P5 aendern nur Text und keine Zusicherung; sie haben hier darum keinen Test. Alles
andere in diesem Schritt hat einen.

Entscheidungen des Teamleiters (verbindlich fuer 14c4)
======================================================

T1. Der aktive Schalter wird mit `--color-accent` gefuellt, die Schrift steht auf dem hellen
    Grund - fuer die Sortierschalter der Liste UND die Schalter der Seitenleiste.
T2. Die Warnungszeilen bekommen das Raster des Entwurfs statt `justify-content:space-between`.
T3. Der Formatierer des Alters gehoert nach `viewmodel.py` (dort liegt die Anzeigeformatierung:
    `euro`, `percent`, `dash`) und ist oeffentlich, damit `web/overview.py` ihn benutzt statt
    eines eigenen. Unter einer Stunde bleibt es bei Minuten, darueber die groebere Einheit mit
    der feineren daneben, ab einem Tag Tage und Stunden.
T4. 60 und 24 sind keine Stellschrauben, sondern die Einteilung der Uhr - wie das vorhandene
    `timedelta(minutes=1)`. Sie stehen als `timedelta(hours=1)` / `timedelta(days=1)` im
    Modul und in dessen Abschnitt "Zahlen im Modul", nicht in `params.yaml`.
T5. Das Vorzeichen bleibt sichtbar: ein negatives Alter wird weiter als negativ angezeigt und
    nie auf 0 geschoben (Festlegung D aus 14b, E5 aus 14c3).
T6. `price_age_min` bleibt im Modell und in `json_payload` unveraendert in Minuten. Nur der
    Text aendert sich.

Festlegungen dieses Tests (aus den Entscheidungen abgeleitet, hier gepinnt)
==========================================================================

A.  Farbe wird nicht behauptet, sondern aufgeloest. Ein Test, der nur `data-active` prueft,
    hat genau diesen Fehler nicht gefunden (`test_step14c_list_head_carries_the_three_sort_links`
    ist gruen, obwohl man den aktiven Schalter nicht sieht); ein Test, der nur nachsieht, ob
    irgendwo "accent" steht, faende ihn auch nicht - `tag-accent` enthaelt das Wort. Dieser
    Test liest darum `design/_ds/styles.css` (dieselbe Datei, die die App ausliefert), loest
    `var(--token)` ueber `:root` auf und vergleicht die *Farbe* des Schalters mit dem Token
    `--color-accent`. Der Tonwert `--color-accent-100` ist damit nachweisbar etwas anderes als
    der Akzent, und die heutige Fassung faellt.
B.  (verschaerft vom Teamleiter, A4) Der Vordergrund des aktiven Schalters ist `--color-bg`.
    Der Entwurf schreibt `#fff`, das Design-System schreibt an derselben Stelle
    `var(--color-bg)` (`.btn-primary`, `.seg-opt:has(input:checked)`), und
    `web/html.py:STYLE_HERO` folgt dem schon. Zugelassen ist darum nur diese eine
    Schreibweise: dieselbe Farbe zweimal verschieden zu schreiben waere eine Falle beim
    naechsten Retusche-Durchgang. Eine dunkle Schrift auf dem Akzent ist es erst recht nicht.
C.  Beim Raster (P2) wird die Eigenschaft am Element geprueft, nicht das Aussehen:
    `display:grid`, die Spalten `22px minmax(0,1fr)` und ein Abstand von 8px - als Zahl oder
    als das Token `var(--space-2)`, das im Design-System 8px ist. Dazu die Gegenprobe: die
    Zeilen "Ausdruck - Wert" in §4 behalten `justify-content:space-between`, damit niemand
    `STYLE_LINE` fuer alle Zeilen umbaut.
D.  Die Schreibweise des Alters (T3 laesst sie frei; der Test trifft die Wahl, weil er zuerst
    geschrieben wird): exakte Zerlegung in Tage, Stunden und Minuten, angezeigt von der
    groessten Einheit, die vorkommt, bis zur kleinsten, die nicht 0 ist; Einheiten dazwischen
    bleiben stehen, damit die Reihe zusammenhaengt. Also "45 min", "1 h 30 min",
    "23 h 59 min", "1 d", "1 d 0 h 5 min", "2 d 16 h 30 min". Begruendung: (1) so wird
    ueberhaupt nicht gerundet - die Auflage "nicht runden, ohne es zu zeigen" braucht dann
    keine Kennzeichnung, die ein Leser uebersehen koennte; (2) es ist eine Regel fuer alle
    drei Baender statt drei; (3) vorn stehen genau die zwei Einheiten, die T3 verlangt (Tage
    und Stunden bzw. Stunden und Minuten), die Restminuten kosten sechs Zeichen und stehen
    hinten. Wer statt dessen bei zwei Einheiten abschneiden will, muss das Abschneiden
    anzeigen (etwa "2 d 16 h (3870 min)") - das ist die offene Frage an den Teamleiter.
E.  Das Vorzeichen ist ein Praefix auf den Betrag: `age_text(-m) == "-" + age_text(m)`. So
    bleibt ein negatives Alter negativ (T5) und ist nie mit 0 zu verwechseln.
F.  Name des Formatierers: `viewmodel.age_text(minutes: int) -> str`. `price_age_text` bleibt
    das Wort "alt" dahinter ("12 min alt"), weil "alt" die Aussage des Aufrufers ist und
    nicht Teil des Zahlenformats - der Scan sagt "3 min", die Preisdaten sagen "3 min alt".
    Angenehmer Nebeneffekt, kein Grund: unterhalb einer Stunde bleibt jeder heute gepinnte
    Text Zeichen fuer Zeichen derselbe (13b, 14a, 14b).
G.  Kein eigener Parser und kein eigenes Szenario: HTML-Parser und Szenario sind die Kopie aus
    `tests/test_step14c3_price_age.py` (dort Festlegung B/F; `tests/` ist kein Paket). Das
    Szenario setzt das Alter der Preisdaten ueber einen `api_cache`-Eintrag mit
    `fetched_at = NOW - <Alter>`, das Alter des Scans ueber die Uhr in `webapp.AppState`.
H.  Kein Socket, kein Netzwerk: gerendert wird ueber `webapp.route`, wie in 14b/14c.

Was hier NICHT geprueft wird
============================

*   Die Rechnung. Dass die Stufe des Preisalters EV, ROI, HitRate und die Reihenfolge nicht
    anruehrt, ist in 14c3 gepinnt; hier kommt nur der Text dazu, der das Alter zeigt.
*   Die Wortlaute der Warnungen (14c3) und die uebrige Aufteilung des Details (14c2).
*   Der Kontrast als Zahl: gemessen wird, welches Token die Farbe traegt, nicht wie hell es
    ist. Eine Leuchtdichte-Rechnung im Test waere eine zweite Meinung ueber das Design-System.

Beruehrte Annahmen aus Anhang A: keine.
"""
from __future__ import annotations

import datetime
import json
import re
from fractions import Fraction
from html.parser import HTMLParser

import pytest

from tradeup import (
    db,
    params,
    pipeline,
    rules,
    search,
    steam_client,
    valuation,
    viewmodel,
    wear,
    webapp,
)
from tradeup.schema.model import Skin
from tradeup.web import detail as detail_module
from tradeup.web import html as web_html
from tradeup.web import layout

_P = params.load()
UTC = datetime.UTC
NOW = datetime.datetime(2026, 9, 10, 12, tzinfo=UTC)

# --- Die Einteilung der Uhr (T4): Einheiten, keine Stellschrauben -------------------------------

_MINUTE = datetime.timedelta(minutes=1)
_HOUR = datetime.timedelta(hours=1)
_DAY = datetime.timedelta(days=1)

MINUTES_PER_HOUR = _HOUR // _MINUTE
MINUTES_PER_DAY = _DAY // _MINUTE
"""Aus den `timedelta` abgeleitet, damit die 60 und die 24 nirgends hingeschrieben werden."""

REPORTED_SCAN_AGE = 3870
"""Das gemeldete Alter des Scans ("3870 min" im Augenschein)."""

REPORTED_PRICE_AGE = 1445
"""Das gemeldete Alter der Preisdaten ("1445 min alt" im Augenschein)."""

MINUS = "-"
"""Vorzeichen des negativen Alters (T5) - dasselbe wie in `viewmodel.euro`."""

AGE_NOTE = "alt"
"""Das Wort hinter dem Alter der Preisdaten (Festlegung F); der Scan traegt es nicht."""

# --- Szenario (Festlegung G: Kopie aus 14c3) ----------------------------------------------------

COLLECTION = "collection-set-dust-2"

SAFARI = "skin-430436880a99"
M4A1S = "skin-2d90d1532701"
SAFARI_NAME = "AK-47 | Safari Mesh"
M4A1S_NAME = "M4A1-S | VariCamo"
SAFARI_FN = "AK-47 | Safari Mesh (Factory New)"
M4A1S_FN = "M4A1-S | VariCamo (Factory New)"

TARGET_NAME = {1: SAFARI_FN, 2: M4A1S_FN}
"""Der Cache-Schluessel je Kandidat: der Market-Hash-Name seines Ziel-Outcomes (v7.1 #24)."""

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

TARGET_WEAR = "FN"
"""Der einzige aktive Ziel-Wear des Auftrags - der aktive Schalter der Seitenleiste (P1)."""


def _skin(skin_id: str, name: str) -> Skin:
    """Ein Stammdatensatz, damit das Modell einen Market-Hash-Namen bilden kann."""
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
    """Zwei Skins, eine Collection; keine Preise - `max_repeats` bleibt unbekannt (0.1)."""
    return search.Universe(
        skins={SAFARI: _skin(SAFARI, SAFARI_NAME), M4A1S: _skin(M4A1S, M4A1S_NAME)},
        collections={COLLECTION: rules.CollectionInfo(collection_id=COLLECTION, gold_pool=())},
        prices={},
        steam_listings=(),
        csfloat_listings=(),
        buy_orders=(),
        r=Fraction(str(_P["fx_r_initial"])),
    )


def _valuation() -> valuation.Valuation:
    """Die Bewertung beider Kandidaten: `ev_cent = floor(EV)`, `ROI = EV / C_total - 1`."""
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
        target_wear=TARGET_WEAR,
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
        paper_trading_only=False,
    )


def _scan_result(candidates):
    """Ein `ScanResult` von Hand - so, wie `pipeline.run_scan` ihn liefern wuerde (14a)."""
    build = pipeline.BuildResult(
        universe=_universe(),
        outcomes_in_universe=(SAFARI, M4A1S),
        inputs_in_universe=(SAFARI,),
        skipped=(),
        budget_exhausted=False,
        requests_used=2,
    )
    return pipeline.ScanResult(
        build=build,
        result=search.SearchResult(candidates=tuple(candidates), way_a_throughput_by_skin={}),
    )


def _request() -> search.SearchRequest:
    """Die Eingabe aus Nutzerfluss Schritt 1: Ziel-Wear nur FN (P1: ein aktiver Schalter)."""
    return search.SearchRequest(
        c_max_cent=C_MAX, hitrate_min=HR_MIN, target_wears=(TARGET_WEAR,), include_gold=False
    )


def _view(ages) -> viewmodel.ScanView:
    """Das Modell zu zwei Kandidaten; `ages` gibt je Kandidatennummer das Alter in Minuten.

    Wer keinen Eintrag bekommen soll, fehlt in `ages` - dann gibt es zu seinem Ziel-Outcome
    keinen `pricehistory`-Eintrag im `api_cache` und das Alter bleibt unbekannt.
    """
    conn = db.connect()
    try:
        for index, minutes in ages.items():
            db.put_cached(
                conn,
                steam_client.ENDPOINT_PRICEHISTORY,
                TARGET_NAME[index],
                (NOW - datetime.timedelta(minutes=minutes)).isoformat(),
                CACHE_BODY,
            )
        scan = _scan_result((_candidate(SAFARI), _candidate(M4A1S)))
        return viewmodel.build(scan, _request(), NOW, conn)
    finally:
        conn.close()


def _first(minutes: int | None) -> viewmodel.CandidateView:
    """Der erste Kandidat mit genau diesem Alter (oder ohne Cache-Eintrag)."""
    return _view({} if minutes is None else {1: minutes}).candidates[0]


def _state(ages, clock=None) -> webapp.AppState:
    """Der Zustand der App; ohne gestellte Uhr ist der Scan gerade eben gelaufen."""
    view = _view(ages)
    return webapp.AppState(view=view, now=clock or (lambda: NOW))


def _aged_state(minutes: int) -> tuple[webapp.AppState, viewmodel.ScanView]:
    """Ein Zustand, dessen Uhr `minutes` hinter dem Scan steht (Festlegung D aus 14b)."""
    view = _view({})
    state = webapp.AppState(
        view=view, now=lambda: NOW + datetime.timedelta(minutes=minutes)
    )
    return state, view


# --- Parser (Festlegung G: Kopie aus 14c3) ------------------------------------------------------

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


def _markup(source: str) -> _Document:
    """Ein Stueck Markup als Dokument; unbalanciertes HTML ist ein Fehler, kein Ergebnis."""
    document = _Document()
    document.feed(source)
    document.close()
    assert document.errors == [], document.errors
    assert document.stack == [], [element.tag for element in document.stack]
    return document


def _parse(response) -> _Document:
    """Der Rumpf einer Antwort als Dokument."""
    return _markup(response.body.decode("utf-8"))


def _one(source: str) -> _Element:
    """Genau ein Element aus einem Markup-Schnipsel (`tag_chip` liefert eines)."""
    elements = _markup(source).elements
    assert len(elements) == 1, [element.tag for element in elements]
    return elements[0]


def _get(state, path: str):
    """Eine Antwort ohne Socket - ueber denselben Weg wie `serve` (wie in 14b/14c)."""
    return webapp.route(*webapp.parse_target(path), state)


def _main(state, path: str) -> _Element:
    """Der Inhaltsbereich einer Seite."""
    return _parse(_get(state, path)).by_tag("main")[0]


def _values(element) -> list[str]:
    """Die Texte aller Blattelemente eines Bereichs (Festlegung C aus 14c)."""
    parts = [element, *element.descendants()]
    return [part.text for part in parts if not part.children]


# --- Das Design-System lesen (Festlegung A) -----------------------------------------------------

_CSS = re.sub(
    r"^\s*@import.*$",
    "",
    re.sub(
        r"/\*.*?\*/", "", webapp.STYLESHEET_FILE.read_text(encoding="utf-8"), flags=re.DOTALL
    ),
    flags=re.MULTILINE,
)
"""`design/_ds/styles.css` ohne Kommentare und ohne `@import` - dieselbe Datei, die die App
ausliefert (`webapp.STYLESHEET_FILE`), damit der Test keine zweite Wahrheit ueber die Farben
aufmacht."""


def _declarations(block: str) -> dict[str, str]:
    """"name:wert;name:wert" als Woerterbuch, ohne Leerraum."""
    found: dict[str, str] = {}
    for part in block.split(";"):
        name, sep, value = part.partition(":")
        if sep:
            found[name.strip()] = value.strip()
    return found


def _rule(selector: str) -> dict[str, str]:
    """Die Deklarationen aller Regeln, die genau diesen Selektor fuehren (in Dateireihenfolge)."""
    found: dict[str, str] = {}
    for match in re.finditer(r"([^{}]+)\{([^{}]*)\}", _CSS):
        if selector in [part.strip() for part in match.group(1).split(",")]:
            found.update(_declarations(match.group(2)))
    return found


TOKENS = _rule(":root")
"""Die Farb- und Abstandstoken des Design-Systems."""

ACCENT = TOKENS["--color-accent"]
"""Die Akzentfarbe selbst - nicht ihr hellster Tonwert (`--color-accent-100`)."""

LIGHT_ON_ACCENT = frozenset({TOKENS["--color-bg"]})
"""Zulaessige Schrift auf dem Akzent (Festlegung B, verschaerft vom Teamleiter: A4).

Der Entwurf schreibt `#fff`; zugelassen ist hier nur `var(--color-bg)`, weil das
Design-System an derselben Stelle so schreibt (`.btn-primary`, `.seg-opt`) und
`web/html.py:STYLE_HERO` dem schon folgt. Zwei Schreibweisen derselben Farbe waeren eine
Falle beim naechsten Retusche-Durchgang."""

SPACE_2 = TOKENS["--space-2"]
"""Der Abstand, den der Entwurf im Warnungsraster als 8px schreibt."""


def _resolve(value: str) -> str:
    """`var(--token)` durch seinen Wert aus `:root` ersetzen; alles andere bleibt, wie es ist."""
    seen = value.strip()
    match = re.fullmatch(r"var\(\s*(--[a-z0-9-]+)\s*\)", seen)
    while match:
        seen = TOKENS[match.group(1)].strip()
        match = re.fullmatch(r"var\(\s*(--[a-z0-9-]+)\s*\)", seen)
    return seen


def _paint(element: _Element) -> tuple[str, str]:
    """Hintergrund und Schrift eines Elements: Klassen zuerst, der Inline-Stil schlaegt sie."""
    css: dict[str, str] = {}
    for name in (element.get("class") or "").split():
        css.update(_rule(f".{name}"))
    css.update(_declarations(element.get("style") or ""))
    background = css.get("background", css.get("background-color", ""))
    return _resolve(background), _resolve(css.get("color", ""))


def _colour_bearing(element: _Element) -> tuple[str, str]:
    """Die farbtragenden Eigenschaften am Element: Klasse und Inline-Stil."""
    return (element.get("class") or "", element.get("style") or "")


# --- Zugriffe auf die Schalter (P1) -------------------------------------------------------------

def _switches(document) -> list[_Element]:
    """Alle Elemente mit `data-active` (Festlegung C aus 14b)."""
    return [element for element in document.elements if element.get("data-active") is not None]


def _sort_links(document) -> list[_Element]:
    """Die drei Sortierschalter der Liste (Entscheidung 8 aus 14c2)."""
    return [
        link
        for link in document.by_tag("a")
        if (link.get("href") or "").startswith(f"{layout.CANDIDATES_PATH}?")
    ]


def _wear_chips(document) -> dict[str, _Element]:
    """Die Wear-Schalter der Seitenleiste, nach Stufe (wie in 14b)."""
    return {
        element.text: element
        for element in _switches(document)
        if element.text in wear.ORDER
    }


# --- P1: der aktive Schalter wird sichtbar ------------------------------------------------------

def test_step14c4_the_two_tag_classes_of_today_are_two_shades_of_white():
    """P1, Festlegung A: die Ausgangslage, gemessen statt behauptet.

    `.tag-accent` und `.tag-neutral` sind beide Tonwerte (`--color-accent-100`,
    `--color-neutral-100`) und keiner von beiden ist der Akzent. Faellt dieser Test, hat sich
    das Design-System geaendert und die Begruendung des Schrittes muss neu geprueft werden.
    """
    assert _resolve(_rule(".tag-accent")["background"]) == TOKENS["--color-accent-100"]
    assert _resolve(_rule(".tag-neutral")["background"]) == TOKENS["--color-neutral-100"]
    assert TOKENS["--color-accent-100"] != ACCENT
    assert TOKENS["--color-neutral-100"] != ACCENT


def test_step14c4_an_active_chip_is_filled_with_the_accent():
    """P1/T1: `chip(on)` des Entwurfs - Fuellung `--color-accent`, Schrift auf hellem Grund."""
    background, colour = _paint(_one(web_html.tag_chip("Factory New", True)))
    assert background == ACCENT
    assert colour in LIGHT_ON_ACCENT


def test_step14c4_active_and_inactive_chips_differ_in_a_colour_bearing_property():
    """P1: der Unterschied steht am Element - und er ist der Akzent, kein zweiter Weisston.

    Geprueft wird beides: dass sich Klasse oder Stil ueberhaupt unterscheiden, und dass der
    aufgeloeste Hintergrund verschieden ist. Der zweite Teil ist der, den die heutige Fassung
    nicht besteht.
    """
    on = _one(web_html.tag_chip("Factory New", True))
    off = _one(web_html.tag_chip("Factory New", False))
    assert _colour_bearing(on) != _colour_bearing(off)
    on_background, _on_colour = _paint(on)
    off_background, _off_colour = _paint(off)
    assert on_background != off_background
    assert on_background == ACCENT
    assert off_background != ACCENT


def test_step14c4_a_chip_without_a_statement_does_not_look_active():
    """P1 und Festlegung C aus 14b: `tag_chip(label, None)` behauptet keinen Zustand.

    Ohne Aussage des Modells traegt das Element weiter kein `data-active` - und es darf auch
    nicht so aussehen, als waere es an.
    """
    unknown = _one(web_html.tag_chip("StatTrak zulassen", None))
    assert unknown.get("data-active") is None
    background, _colour = _paint(unknown)
    assert background != ACCENT
    assert _paint(unknown) == _paint(_one(web_html.tag_chip("StatTrak zulassen", False)))


def test_step14c4_the_active_sort_link_of_the_list_is_filled_with_the_accent():
    """P1/T1: die Sortierschalter der Liste - der aktive traegt den Akzent, die anderen nicht."""
    state = _state({})
    for active, _label in layout.SORT_OPTIONS:
        document = _parse(_get(state, layout.sort_path(active)))
        links = _sort_links(document)
        assert len(links) == len(layout.SORT_OPTIONS), active
        for (key, _each), link in zip(layout.SORT_OPTIONS, links, strict=True):
            background, colour = _paint(link)
            if key == active:
                assert link.get("data-active") == web_html.TRUE, (active, key)
                assert background == ACCENT, (active, key)
                assert colour in LIGHT_ON_ACCENT, (active, key)
            else:
                assert link.get("data-active") == web_html.FALSE, (active, key)
                assert background != ACCENT, (active, key)


def test_step14c4_the_active_sidebar_chip_is_filled_with_the_accent():
    """P1/T1: die Seitenleiste hat denselben Fehler - der Auftrag zeigt Ziel-Wear FN."""
    document = _parse(_get(_state({}), layout.OVERVIEW_PATH))
    chips = _wear_chips(document)
    assert set(chips) == set(wear.ORDER)
    assert len(chips) > 1, "sonst prueft der Vergleich unten nichts"
    for stage, chip in chips.items():
        background, colour = _paint(chip)
        if stage == TARGET_WEAR:
            assert chip.get("data-active") == web_html.TRUE, stage
            assert background == ACCENT, stage
            assert colour in LIGHT_ON_ACCENT, stage
        else:
            assert chip.get("data-active") == web_html.FALSE, stage
            assert background != ACCENT, stage


def test_step14c4_every_active_switch_on_every_screen_carries_the_accent():
    """P1: die Regel gilt fuer jeden Schalter, nicht nur fuer die zwei geprueften Stellen."""
    state = _state({1: REPORTED_PRICE_AGE})
    paths = [
        layout.OVERVIEW_PATH,
        layout.CANDIDATES_PATH,
        layout.sort_path(layout.DEFAULT_SORT),
        layout.detail_path(state.view.candidates[0].index),
    ]
    seen = 0
    for path in paths:
        for switch in _switches(_parse(_get(state, path))):
            background, colour = _paint(switch)
            if switch.get("data-active") == web_html.TRUE:
                seen += 1
                assert background == ACCENT, (path, switch.text)
                assert colour in LIGHT_ON_ACCENT, (path, switch.text)
            else:
                assert background != ACCENT, (path, switch.text)
    assert seen > 0


# --- P2: das Raster der Warnungszeilen ----------------------------------------------------------

def _warning_lines(main) -> list[_Element]:
    """Die Warnungen eines Bereichs: Elemente mit `data-warning` (Festlegung F aus 14c2)."""
    return [
        part for part in [main, *main.descendants()] if part.get("data-warning") is not None
    ]


def _math_lines(main) -> list[_Element]:
    """Die Zeilen "Ausdruck - Wert" aus §4; sie behalten ihren Stil (Festlegung C)."""
    sections = [
        section
        for section in main.by_tag("section")
        if detail_module.HEAD_MATH in section.text
    ]
    assert len(sections) == 1, [section.text[:40] for section in sections]
    return [
        child
        for child in sections[0].children
        if child.tag == "div" and child.get("style") is not None
    ]


@pytest.fixture
def warned_main() -> _Element:
    """Ein Detail mit mindestens einer Warnung: das Preisalter reisst die zweite Schwelle."""
    state = _state({1: int(_P["price_age_warn_min"])})
    main = _main(state, layout.detail_path(state.view.candidates[0].index))
    assert _warning_lines(main) != []
    return main


def test_step14c4_warning_lines_use_the_grid_of_the_design(warned_main):
    """P2/T2: `display:grid` mit `22px minmax(0,1fr)` und 8px Abstand statt space-between."""
    for line in _warning_lines(warned_main):
        css = _declarations(line.get("style") or "")
        assert css.get("display") == "grid", line.text
        assert re.sub(r"\s+", " ", css.get("grid-template-columns", "")) == "22px minmax(0,1fr)", (
            line.text
        )
        assert css.get("gap") in {"8px", "var(--space-2)"}, line.text
        assert "justify-content" not in css, line.text


def test_step14c4_the_warning_grid_gap_is_the_eight_pixels_of_the_design():
    """P2, Festlegung C: `var(--space-2)` ist der 8px-Abstand des Design-Systems.

    Damit ist die zulaessige Tokenschreibweise oben keine Behauptung, sondern gemessen.
    """
    assert SPACE_2.rstrip("px").rstrip("0").rstrip(".") == "8"


def test_step14c4_the_label_value_lines_keep_their_layout(warned_main):
    """P2: die Gegenprobe - §4 bleibt "Ausdruck links, Wert rechts" (`space-between`).

    Der Stil ist dort richtig; wer ihn fuer die Warnungen umbaut statt einen zweiten
    einzufuehren, faellt hier.
    """
    lines = _math_lines(warned_main)
    assert lines != []
    for line in lines:
        css = _declarations(line.get("style") or "")
        assert css.get("justify-content") == "space-between", line.text
        assert css.get("display") != "grid", line.text


def test_step14c4_the_warning_still_carries_its_mark_and_its_text(warned_main):
    """P2: die Umstellung ist Darstellung - Merkmal (`data-warning`) und Text bleiben (14c3)."""
    lines = _warning_lines(warned_main)
    assert len(lines) == 1
    line = lines[0]
    assert (line.get("data-warning") or "").strip() != ""
    assert detail_module.HEAD_WARNINGS in warned_main.text
    assert "Warnung" in line.text


# --- P3: das Alter wird lesbar ------------------------------------------------------------------

EXPECTED_AGE = {
    0: "0 min",
    1: "1 min",
    59: "59 min",
    MINUTES_PER_HOUR: "1 h",
    MINUTES_PER_HOUR + 1: "1 h 1 min",
    90: "1 h 30 min",
    MINUTES_PER_DAY - 1: "23 h 59 min",
    MINUTES_PER_DAY: "1 d",
    MINUTES_PER_DAY + 1: "1 d 0 h 1 min",
    MINUTES_PER_DAY + MINUTES_PER_HOUR: "1 d 1 h",
    REPORTED_PRICE_AGE: "1 d 0 h 5 min",
    REPORTED_SCAN_AGE: "2 d 16 h 30 min",
}
"""Die Schreibweise aus Festlegung D, an den Grenzfaellen und an den zwei gemeldeten Altern."""

_UNIT_MINUTES = {"d": MINUTES_PER_DAY, "h": MINUTES_PER_HOUR, "min": 1}
"""Fuer die Gegenrechnung: der Text wird zurueck in Minuten gelesen (kein Rundungsverlust)."""


def _minutes_of(age_text: str) -> int:
    """Den Alterstext zurueck in Minuten lesen - die Probe auf "nicht runden" (T3)."""
    parts = re.findall(r"(\d+) (d|h|min)\b", age_text)
    assert parts, age_text
    total = sum(int(value) * _UNIT_MINUTES[unit] for value, unit in parts)
    return -total if age_text.startswith(MINUS) else total


def test_step14c4_the_age_formatter_is_public_in_the_viewmodel():
    """P3/T3: die Anzeigeformatierung liegt bei `euro`, `percent` und `dash` - und ist offen."""
    assert callable(viewmodel.age_text)
    assert not viewmodel.age_text.__name__.startswith("_")


@pytest.mark.parametrize("minutes", sorted(m for m in EXPECTED_AGE if m < MINUTES_PER_HOUR))
def test_step14c4_below_an_hour_the_age_stays_in_minutes(minutes):
    """P3/T3: "Unter einer Stunde bleibt es bei Minuten" - und die 0 ist eine 0, kein Strich."""
    assert viewmodel.age_text(minutes) == EXPECTED_AGE[minutes]


@pytest.mark.parametrize(
    "minutes", sorted(m for m in EXPECTED_AGE if MINUTES_PER_HOUR <= m < MINUTES_PER_DAY)
)
def test_step14c4_from_an_hour_the_age_carries_hours_and_minutes(minutes):
    """P3/T3: ab einer Stunde die groebere Einheit mit der feineren daneben."""
    assert viewmodel.age_text(minutes) == EXPECTED_AGE[minutes]


@pytest.mark.parametrize("minutes", sorted(m for m in EXPECTED_AGE if m >= MINUTES_PER_DAY))
def test_step14c4_from_a_day_the_age_carries_days_and_hours(minutes):
    """P3/T3: ab einem Tag Tage und Stunden - die Restminuten stehen dahinter (Festlegung D)."""
    assert viewmodel.age_text(minutes) == EXPECTED_AGE[minutes]


def test_step14c4_the_reported_ages_are_readable_now():
    """P3: genau die zwei Zahlen aus dem Augenschein - "3870 min" und "1445 min alt"."""
    assert viewmodel.age_text(REPORTED_SCAN_AGE) == "2 d 16 h 30 min"
    assert str(REPORTED_SCAN_AGE) not in viewmodel.age_text(REPORTED_SCAN_AGE)
    assert viewmodel.age_text(REPORTED_PRICE_AGE) == "1 d 0 h 5 min"
    assert str(REPORTED_PRICE_AGE) not in viewmodel.age_text(REPORTED_PRICE_AGE)


def test_step14c4_the_age_format_never_rounds():
    """P3/T3: "darf nicht runden" - der Text laesst sich Minute fuer Minute zurueckrechnen.

    Drei Tage in Schritten von sieben Minuten, dazu jede Minute der ersten drei Stunden: das
    deckt beide Uebergaenge und jede Kombination aus Rest und Null-Einheit ab.
    """
    for minutes in [*range(3 * MINUTES_PER_HOUR), *range(0, 3 * MINUTES_PER_DAY, 7)]:
        assert _minutes_of(viewmodel.age_text(minutes)) == minutes, minutes
        assert _minutes_of(viewmodel.age_text(-minutes)) == -minutes, minutes


@pytest.mark.parametrize("minutes", sorted(m for m in EXPECTED_AGE if m > 0))
def test_step14c4_a_negative_age_keeps_its_sign(minutes):
    """P3/T5: das Vorzeichen bleibt sichtbar und wird nie auf 0 geschoben (Festlegung E).

    Eine kaputte Uhr - die Uhr laeuft hinter den Eintrag - darf die Anzeige nicht verstecken.
    """
    negative = viewmodel.age_text(-minutes)
    assert negative == f"{MINUS}{EXPECTED_AGE[minutes]}"
    assert negative != viewmodel.age_text(minutes)
    assert negative != EXPECTED_AGE[0]
    assert _minutes_of(negative) == -minutes


def test_step14c4_the_price_age_keeps_the_word_of_its_caller():
    """P3, Festlegung F: `price_age_text` ist der Alterstext plus "alt"; der Scan sagt nur das
    Alter. Unterhalb einer Stunde bleibt der Wortlaut damit derselbe wie bisher (13b, 14a)."""
    assert _first(0).price_age_text == f"0 min {AGE_NOTE}"
    assert _first(12).price_age_text == f"12 min {AGE_NOTE}"
    assert _first(REPORTED_PRICE_AGE).price_age_text == (
        f"{viewmodel.age_text(REPORTED_PRICE_AGE)} {AGE_NOTE}"
    )


def test_step14c4_one_formatter_serves_both_screens():
    """P3/T3: derselbe Formatierer fuer "Letzter Scan" und "Preisdaten" - zwei Formate auf
    einer Seite waeren schlimmer als das heutige."""
    for minutes in (3, MINUTES_PER_HOUR, REPORTED_SCAN_AGE):
        state, view = _aged_state(minutes)
        document = _parse(_get(state, layout.OVERVIEW_PATH))
        stamp = view.generated_at.isoformat(timespec="minutes")
        titled = [element for element in document.elements if element.get("title") == stamp]
        assert [element.text for element in titled] == [viewmodel.age_text(minutes)], minutes


def test_step14c4_the_scan_age_of_the_report_is_readable_on_the_page():
    """P3: die Uebersicht zeigt "2 d 16 h 30 min" statt "3870 min" (Festlegung D aus 14b)."""
    state = _aged_state(REPORTED_SCAN_AGE)[0]
    texts = _values(_main(state, layout.OVERVIEW_PATH))
    assert viewmodel.age_text(REPORTED_SCAN_AGE) in texts
    assert f"{REPORTED_SCAN_AGE} min" not in texts


def test_step14c4_the_price_age_of_the_report_is_readable_on_the_detail():
    """P3: das Detail nennt das Alter der Preisdaten weiter (Nutzerfluss 5), jetzt lesbar."""
    state = _state({1: REPORTED_PRICE_AGE})
    candidate = state.view.candidates[0]
    assert candidate.price_age_min == REPORTED_PRICE_AGE
    main = _main(state, layout.detail_path(candidate.index))
    ages = [leaf for leaf in _values(main) if "Preisdaten" in leaf]
    assert len(ages) == 1
    assert candidate.price_age_text in ages[0]
    assert f"{REPORTED_PRICE_AGE} min" not in ages[0]


def test_step14c4_a_negative_scan_age_stays_negative_on_the_page():
    """P3/T5 und Festlegung D aus 14b: eine Uhr hinter dem Scan wird gezeigt, nicht versteckt."""
    state, view = _aged_state(-REPORTED_SCAN_AGE)
    stamp = view.generated_at.isoformat(timespec="minutes")
    document = _parse(_get(state, layout.OVERVIEW_PATH))
    titled = [element for element in document.elements if element.get("title") == stamp]
    assert [element.text for element in titled] == [
        f"{MINUS}{viewmodel.age_text(REPORTED_SCAN_AGE)}"
    ]


def test_step14c4_a_negative_price_age_stays_negative_in_the_model():
    """P3/T5 (E5 aus 14c3): das negative Alter bleibt negativ, ohne Stufe und ohne 0."""
    candidate = _first(-REPORTED_PRICE_AGE)
    assert candidate.price_age_min == -REPORTED_PRICE_AGE
    assert candidate.price_age_level is None
    assert candidate.price_age_text.startswith(MINUS)
    assert candidate.price_age_text == (
        f"{MINUS}{viewmodel.age_text(REPORTED_PRICE_AGE)} {AGE_NOTE}"
    )


def test_step14c4_without_a_cache_entry_the_age_stays_the_dash():
    """P3: ohne Eintrag bleibt es beim Geviertstrich - eine 0 waere die Aussage "eben erst"."""
    candidate = _first(None)
    assert candidate.price_age_min is None
    assert candidate.price_age_text == viewmodel.EM_DASH


# --- P3/T6: die Zahl und der Vertrag bleiben unveraendert ---------------------------------------

CANDIDATE_KEYS = {
    "collection",
    "target_wear",
    "target_skin_id",
    "way",
    "status",
    "contract_type",
    "paper_trading_only",
    "inputs",
    "outcomes",
    "float_budget_per_slot",
    "c_in_cent",
    "churn_cost_cent",
    "c_total_cent",
    "ev_cent",
    "ev_exact",
    "roi",
    "hitrate",
    "t_days",
    "max_repeats",
    "price_age_min",
    "shared_listing_ids",
}
"""Die Felder aus Schritt 13b/14a/14c3 - der Vertrag der JSON-Ausgabe, unveraendert."""


def test_step14c4_json_payload_keeps_its_fields_and_its_values():
    """P3/T6: nur der Text aendert sich - `price_age_min` bleibt die Zahl in Minuten.

    Der neue Alterstext darf in der JSON-Ausgabe nirgends auftauchen: sie traegt Zahlen, keine
    Anzeige (Entscheidung 4 aus 13b).

    Seit Schritt 14d1 steht `requests_limit` in der Menge (Freigabe des Teamleiters, Antwort
    A4): der Nenner des Anfragebudgets (3.4) ist eine Aussage des Scans, kein Anzeigewert. Die
    Aufzaehlung bleibt vollstaendig und die Zusicherung eine Gleichheit; der Alterstext gehoert
    weiterhin nicht hinein.
    """
    payload = viewmodel.json_payload(_view({1: REPORTED_PRICE_AGE, 2: REPORTED_SCAN_AGE}))
    assert set(payload) == {
        "candidates",
        "skipped",
        "budget_exhausted",
        "requests_used",
        "requests_limit",
    }
    first, second = payload["candidates"]
    assert set(first) == CANDIDATE_KEYS
    assert set(second) == CANDIDATE_KEYS
    assert first["price_age_min"] == REPORTED_PRICE_AGE
    assert second["price_age_min"] == REPORTED_SCAN_AGE
    dumped = json.dumps(payload)
    assert viewmodel.age_text(REPORTED_PRICE_AGE) not in dumped
    assert viewmodel.age_text(REPORTED_SCAN_AGE) not in dumped


def test_step14c4_the_level_of_the_price_age_is_untouched():
    """P3/T6: die Stufen aus 14c3 haengen an `price_age_min`, nicht am Text (v7.1 #24)."""
    notice_min = int(_P["price_age_notice_min"])
    warn_min = int(_P["price_age_warn_min"])
    assert _first(notice_min - 1).price_age_level is None
    assert _first(notice_min).price_age_level == viewmodel.PRICE_AGE_NOTICE
    assert _first(warn_min).price_age_level == viewmodel.PRICE_AGE_WARN


def test_step14c4_the_display_change_moves_no_number_of_the_calculation():
    """Der Kern des Schrittes: kein neues Verhalten, keine Zahl in der Rechnung.

    Zwei Kandidaten mit sehr verschiedenem Preisalter tragen Zahl fuer Zahl dieselbe
    Bewertung (wie in 14c3, hier gegen die neue Darstellung gehalten).
    """
    view = _view({1: REPORTED_PRICE_AGE, 2: 0})
    stale, fresh_one = view.candidates
    assert stale.price_age_text != fresh_one.price_age_text
    assert stale.ev_cent == fresh_one.ev_cent
    assert stale.ev_exact == fresh_one.ev_exact
    assert stale.roi == fresh_one.roi
    assert stale.hitrate == fresh_one.hitrate
    for left, right in zip(stale.outcomes, fresh_one.outcomes, strict=True):
        assert left.sell_cent == right.sell_cent
        assert left.effective_sell_cent == right.effective_sell_cent
