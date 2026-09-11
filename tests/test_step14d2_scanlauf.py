"""Schritt 14d2 - Halter und Routen des Scanlaufs: Zustandsautomat, ein Lauf, `POST /scan`.

Spezifikation: docs/PLAN.md "Nutzerfluss" Schritt 1 (Eingabe) und 3.4 (Anfragebudget),
`docs/TASKS.md` Zeile 14d2 und der Entwurf `design/Tradeup Scanner.dc.html`
(`s.scanning`, Seitenleiste "Auftrag" mit dem Knopf "Scan starten").

Gate der TASKS-Zeile, woertlich
==============================

    "Halter und Routen: Zustandsautomat (nichts gelaufen / laeuft / fertig / gescheitert)
    hinter einem Schloss, Arbeit **und** Starter injiziert, damit die Uebergaenge ohne echten
    Faden pruefbar sind. Ein Scan laeuft nie zweimal gleichzeitig; ein abgelehnter Start ist
    sichtbar (409), nicht still. Ein gescheiterter Lauf ist ein Zustand mit Klasse und Meldung
    und loescht das alte Ergebnis nicht. `POST /scan` startet und leitet weiter (303); keine
    `GET`-Route loest etwas aus oder aendert etwas. Der Halter importiert weder `pipeline`
    noch `steam_client` noch `search`."

Der Zuschnitt: was hier steht und was in 14d3 (Teamleiter, Phase 2)
===================================================================

Diese Datei war einmal der ganze Schritt 14d2 - Halter, Routen **und** Seite. Der Teamleiter
hat den Schritt geteilt, weil der Diff sonst ueber der ~300-Zeilen-Marke aus CLAUDE.md gelegen
haette; geteilt ist an der Naht, die dieser Test selbst gezogen hatte:

    14d2  `src/tradeup/runner.py`, `src/tradeup/webapp.py`: Form des Halters, die Uebergaenge,
          der Fortschritt als Wert, der Zustand der App (`webapp.scan_status`) und die Routen
          (`POST /scan` mit 303, 405, 409, 503 und 400).
    14d3  `src/tradeup/web/overview.py`, `src/tradeup/viewmodel.py`: die Seite - Start-Formular,
          `data-scan`, der Fortschritt in der Kachel, das alte Ergebnis waehrend des Laufs,
          Klasse und Meldung eines Fehlers, die leere Uebersicht mit dem Start.
    14d4  Persistenz ueber den Neustart.

Die Entscheidungen D1-D11 und die Festlegungen A-M stehen in beiden Dateien vollstaendig: sie
sind eine Abmachung ueber denselben Gegenstand, und eine halbe Abmachung ist keine. Geprueft
wird eine Aussage trotzdem nur an einem Ort - die Zusicherung aus D9, dass keine `GET`-Route
etwas ausloest, wohnt in `tests/test_step14d2_scanlauf.py`
(`test_step14d2_no_get_route_starts_or_changes_anything`), die Zusicherungen ueber das HTML
wohnen in `tests/test_step14d3_scananzeige.py`.

Entscheidungen des Teamleiters (verbindlich fuer 14d2 und 14d3)
==============================================================

D1. Dieselbe Trennung wie in 14b, eine Ebene tiefer: Entscheidung, Transport und jetzt der
    veraenderliche Zustand. Der Zustand sitzt in einem eigenen Halter hinter einem
    `threading.Lock`. Seine Uebergaenge sind ohne echten Faden pruefbar: die Arbeit wird
    injiziert, und **auch der Starter** wird injiziert (Vorbelegung: ein `threading.Thread`).
    Kein `time.sleep`, kein Warten auf einen echten Faden, kein Zeitlimit als Zusicherung -
    ein Test, der schlaeft, wird irgendwann grundlos rot.
D2. Die Zustaende sind: nichts gelaufen / laeuft / fertig / gescheitert, als oeffentliche
    Konstanten (wie `viewmodel.PRICE_AGE_NOTICE`), nicht als Zeichenketten im HTML verstreut.
    Gepinnt werden die erlaubten **und** die verbotenen Uebergaenge.
D3. Nie zwei Scans gleichzeitig. Ein Start waehrend "laeuft" wird abgelehnt, und die Ablehnung
    ist sichtbar, nicht still. Auch der Wettlauf wird geprueft: ein Start, der waehrend des
    laufenden Starts erneut versucht wird, ergibt genau einen Lauf.
D4. Nie ein halber Stand als ganzer. Waehrend "laeuft" bleibt das Ergebnis des vorigen Laufs
    sichtbar und ist als solches erkennbar; das neue ersetzt es erst, wenn der Lauf fertig
    ist. Ein gescheiterter Lauf ersetzt das alte Ergebnis nicht.
D5. Ein Fehler ist ein Zustand, kein stiller Abbruch: angezeigt werden Klasse und Meldung der
    Ausnahme, **kein** Stapelverlauf auf der Seite (der geht nach stderr fuer den Betreiber).
    Nach einem gescheiterten Lauf muss ein neuer Start moeglich sein.
D6. Fortschritt: waehrend des Laufs zeigt die Statuszeile die verbrauchten Anfragen gegen den
    Nenner aus 14d1; die Quelle ist das `RequestBudget` des laufenden Scans
    (`limit - remaining`), und auch sie wird injiziert. Der Wert ist ein **Schnappschuss**,
    der hinterherhinken darf: er dient ausschliesslich der Anzeige, keine Entscheidung haengt
    an ihm, und das Lesen eines `int` ist unter CPython atomar - das ist die Begruendung,
    nicht der Zufall.
D7. Der Halter importiert nicht die halbe Anwendung: `pipeline`, `steam_client` und `search`
    sind ihm verboten. Arbeit und Fortschrittsquelle kommen herein; wer sie baut, ist nicht
    dieser Schritt - die Weboberflaeche darf den Scan nicht ein zweites Mal neben `cli.py`
    zusammenbauen.
D8. Routen: `POST /scan` startet und antwortet mit einer Weiterleitung (303) auf die
    Uebersicht - ein Neuladen der Seite loest keinen zweiten Scan aus. Kein `GET /scan`; ein
    `GET` darauf ist 405. Der `Allow`-Kopf stimmt damit nicht mehr global: auf `/scan` ist er
    `POST`, sonst weiter `GET`. Die 405-Zusicherungen aus 14b/14c gelten unveraendert.
D9. `route` ist nicht mehr rein - das gehoert benannt. 14b Entscheidung 1 ("`route` ist eine
    reine Funktion") gilt ab hier nur noch fuer die `GET`-Routen; `POST /scan` hat genau einen
    Seiteneffekt, naemlich den Start. Dass **keine** `GET`-Route etwas startet oder
    veraendert, ist die Zusicherung, die den Rest traegt
    (`test_step14d2_no_get_route_starts_or_changes_anything`).
D10. Aus dem abgeschalteten Knopf "Scan starten" der Seitenleiste wird ein Formular
    (`method="post"`, `action="/scan"`); der Hinweis "Der Scan wird in Schritt 14d2
    ausgeloest." faellt weg. Waehrend "laeuft" ist der Knopf abgeschaltet.
D11. Nicht in 14d2/14d3: keine Persistenz (14d4; nach einem Neustart ist der Zustand wieder
    "nichts gelaufen"), kein Abbrechen eines laufenden Scans, keine Selbstaktualisierung der
    Seite (kein Skript - 14b sichert zu, dass die Seite kein `<script>` enthaelt; das bleibt
    so, der Nutzer laedt neu).

Warum die Meldung der Ausnahme sichtbar sein darf (Abwaegung zu D5)
==================================================================

Die Seite laeuft auf 127.0.0.1, und der Betreiber ist ihr einziger Leser. Darum steht die
Meldung der Ausnahme auf der Seite: wer ein Geheimnis in eine Ausnahmemeldung schreibt, sieht
es auf seinem eigenen Schirm. Der Stapelverlauf bleibt trotzdem draussen - er gehoert nach
stderr, wo der Betreiber ihn sucht, und eine Seite voller Rahmenzeilen sagt dem Nutzer nichts
ueber seinen Scan. Das ist eine bewusste Abwaegung, keine Nachlaessigkeit.

Festlegungen dieses Tests (wo die Vorgabe offen war; hier gepinnt, weil zuerst geschrieben)
===========================================================================================

A.  Der Halter wohnt in `src/tradeup/runner.py` und heisst `ScanRunner`. Ein eigenes Modul,
    damit die Importsperre aus D7 ueberhaupt pruefbar ist: `webapp.py` reicht `viewmodel`
    herein und koennte die Sperre nur noch fuer sich selbst behaupten. `webapp` importiert den
    Halter und reicht seine Namen weiter (wie `OVERVIEW_PATH` aus `web.layout`), damit ein
    Aufrufer nur eine Adresse kennen muss. Der Befund dazu ist erledigt: `docs/TASKS.md`
    nannte in Zeile 14d2 nur `webapp.py`; seit dem neuen Zuschnitt (Phase 2) steht `runner.py`
    dort, und `web/overview.py` mit `viewmodel.py` stehen in Zeile 14d3.
B.  Die vier Zustaende heissen `runner.SCAN_IDLE`, `SCAN_RUNNING`, `SCAN_DONE`, `SCAN_FAILED`
    (Werte `"scan_idle"` usw., Form wie `viewmodel.PRICE_AGE_NOTICE`), ihre Reihenfolge steht
    in `SCAN_STATES`, ihr sichtbares Wort in `SCAN_STATE_TEXT` (ein Wortlaut, ein Ort - wie
    `viewmodel.PRICE_AGE_SHORT`).
C.  `ScanRunner(work, progress=None, starter=runner.thread_starter)`.
    `work: Callable[[], viewmodel.ScanView]`, `progress: Callable[[], ScanProgress | None]`,
    `starter: Callable[[Callable[[], None]], None]`. `start() -> bool`: `True`, wenn dieser
    Aufruf den Lauf ausgeloest hat, `False`, wenn er abgelehnt wurde (D3).
    `snapshot() -> ScanStatus` ist der einzige Leseweg.
D.  `ScanStatus(state, view, progress, error, can_start)` ist eine frozen dataclass;
    `ScanProgress(used, limit)` und `ScanError(kind, message)` ebenso. `kind` ist
    `type(exc).__name__`, `message` ist `str(exc)` - kein Stapelverlauf (D5).
    `can_start` sagt der Seite, ob der Knopf an ist; ohne Halter ist er aus.
E.  `webapp.AppState` bekommt das Feld `runner: ScanRunner | None = None`;
    `webapp.scan_status(state) -> ScanStatus` ist der eine Ort, der daraus einen Zustand
    macht. Ohne Halter gilt genau das Verhalten aus 14b: `AppState.view` ist das Ergebnis
    (Zustand "fertig", wenn eines da ist, sonst "nichts gelaufen") und der Knopf bleibt aus.
    Mit Halter sagt allein der Halter, was zu sehen ist; `AppState.view` wird dann nicht
    dazugemischt - zwei Quellen fuer dasselbe Ergebnis waeren der halbe Stand aus D4. (Fuer
    14d4 heisst das: das geladene Ergebnis kommt in den Halter, nicht daneben.)
F.  Der Fortschritt wird nicht in `web/` zusammengesetzt (14d1, E3): `viewmodel._budget_text`
    wird oeffentlich als `viewmodel.budget_text(used, limit)` - dieselbe Schreibweise
    "<verbraucht> / <Nenner>" wie im fertigen Modell, ein Ort. Ohne Fortschrittswert steht
    der Geviertstrich (`viewmodel.EM_DASH`) und keine geratene Zahl. Entschieden (Teamleiter,
    Phase 2): der Entwurf schreibt waehrend des Scans "…" (`s.scanning ? "…"`), hier steht
    trotzdem der Geviertstrich - er ist in dieser App das Wort fuer "wissen wir nicht", und
    zwei Zeichen fuer dieselbe Aussage waeren eine Falle. Hausregel schlaegt Entwurf.
G.  Der Zustand steht maschinenlesbar als `data-scan="<Zustand>"` an genau einem Element der
    Uebersicht (Form wie `data-price-age` aus 14d1, Festlegung D) und sichtbar als
    `SCAN_STATE_TEXT[state]` darin. Er steht in **jedem** Zustand da, auch ohne Ergebnis:
    sonst gaebe es keinen Weg, den ersten Scan zu starten.
H.  Die Uebersicht ohne Ergebnis (14b, Festlegung F: nur der Hinweis, keine Seitenleiste)
    traegt ab hier trotzdem das Start-Formular. Ohne das kann der Nutzer den ersten Scan nicht
    ausloesen - ein Knopf, den es erst gibt, wenn schon ein Ergebnis da ist, ist keiner.
    Zahlen kommen dadurch keine auf die leere Seite; die Zusicherungen von
    `test_step14b_overview_without_a_scan_shows_a_note_and_no_numbers` bleiben wahr. Der
    Teamleiter hat die Einschraenkung von 14b Festlegung F freigegeben (Phase 2): die Substanz
    bleibt - auf der leeren Seite steht keine Zahl -, nur "keine Seitenleiste" faellt.
J.  Ein `POST /scan` waehrend "laeuft" ist **409** mit `SCAN_BUSY_NOTE` im Rumpf, kein 303:
    D3 verlangt eine sichtbare Ablehnung, und eine Weiterleitung auf eine Seite, die ohnehin
    "laeuft" sagt, erzaehlt dem Nutzer nicht, dass sein Klick nichts ausgeloest hat. Ein
    `POST /scan` ohne eingerichteten Halter ist **503** mit `SCAN_UNAVAILABLE_NOTE` - die App
    kann diesen Dienst nicht, und ein stilles 303 wuerde einen Scan behaupten.
    Entschieden (Teamleiter, Phase 2): D8 nennt fuer `POST /scan` die Weiterleitung; sie
    gilt fuer den Start, der wirklich einen Lauf ausloest. Fuer die Ablehnung traegt der
    Statuscode die Auskunft - eine Weiterleitung auf eine Seite, die ohnehin "laeuft" sagt,
    teilt dem Nutzer nicht mit, dass **sein** Klick nichts bewirkt hat, und ein fuenfter
    Zustand dafuer waere zu teuer.
K.  Der Pfad heisst `web.layout.SCAN_PATH == "/scan"` (die Pfade wohnen seit 14c1 in
    `layout`), `webapp` reicht ihn weiter. `webapp.METHOD_POST == "POST"`,
    `webapp.STATUS_SEE_OTHER == 303`, `STATUS_CONFLICT == 409`, `STATUS_UNAVAILABLE == 503`.
L.  Kein eigener Parser: uebernommen ist der winzige HTML-Parser aus
    `tests/test_step14c_webapp.py` / `tests/test_step14d1_budget.py` in derselben Form
    (Kopie, kein Import; `tests/` ist kein Paket). Enthalten ist nur, was hier gebraucht wird.
M.  Das Szenario ist von Hand gebaut wie in 14b/14c/14d1: ein Kandidat, keine Preisdaten im
    Cache (also keine Altersstufe), zwei Ergebnisse, die sich unterscheiden lassen
    (verschiedene `requests_used`, also verschiedene `requests_budget_text`).

Befunde: bestehende Tests, die durch diese Umsetzung fallen
===========================================================

*   Keiner. `tests/test_step14b_webapp.py:773` `test_step14b_sidebar_form_does_not_submit_yet`
    faellt durch D10 (aus dem abgeschalteten Knopf wird ein Formular) - das ist aber Schritt
    14d3: 14d2 fasst `web/overview.py` nicht an, und bis dahin bleibt der Test gruen. Der
    Befund steht in `tests/test_step14d3_scananzeige.py`.
*   `tests/test_step14d1_budget.py:1017`
    `test_step14d1_the_state_is_still_injected_and_nothing_starts_a_scan` bleibt gruen: sein
    `AppState` hat keinen Halter, und ohne Halter bleibt der Knopf abgeschaltet (Festlegung
    E). Sein Name bleibt richtig - der Zustand kommt dort weiter injiziert.

Was hier NICHT geprueft wird
============================

*   Die Seite: Start-Formular, `data-scan`, der Fortschritt in der Kachel, Klasse und Meldung
    eines Fehlers, die leere Uebersicht (`tests/test_step14d3_scananzeige.py`). Diese Datei
    liest darum kein HTML und braucht keinen Parser.
*   Persistenz ueber den Neustart (14d4), Abbrechen eines Laufs und Selbstaktualisierung der
    Seite (D11).
*   Wer Arbeit und Fortschrittsquelle zusammenbaut (`pipeline.run_scan` + `viewmodel.build`
    + `RequestBudget`): das ist nicht dieser Schritt (D7).
*   Echte Nebenlaeufigkeit zweier Faeden. Der Halter wird ohne Faden geprueft (D1); dass die
    Vorbelegung des Starters einen `threading.Thread` baut, wird strukturell geprueft
    (`test_step14d2_the_default_starter_builds_a_daemon_thread`), ohne einen zu starten.
*   `serve`: der Transport bleibt nach 14b Entscheidung 1 ungetestet. Dass `POST` dort
    ankommt, sichert der bestehende `__getattr__`-Weg (`do_POST`).

Beruehrte Annahmen aus Anhang A: keine.
"""
from __future__ import annotations

import ast
import dataclasses
import datetime
import inspect
import threading
from fractions import Fraction
from pathlib import Path

import pytest

from tradeup import db, params, pipeline, rules, runner, search, valuation, viewmodel, webapp
from tradeup.schema.model import Skin
from tradeup.web import layout

_P = params.load()
UTC = datetime.UTC
NOW = datetime.datetime(2026, 9, 11, 12, tzinfo=UTC)

# --- Szenario (Festlegung M) --------------------------------------------------------------------

COLLECTION = "collection-set-dust-2"
SAFARI = "skin-430436880a99"
SAFARI_NAME = "AK-47 | Safari Mesh"

FLOAT_EXACT = "0.06519339233636856"
NORM_EXACT = 0.007018097751849409
OUT_FLOAT = 0.0038889681970750985
LISTING_BASE = "40386551"

C_MAX = 31000
HR_MIN = Fraction(1, 2)
PRICE_CENT = 1000
C_IN_CENT = PRICE_CENT * int(_P["n_inputs_standard"])
SELL_CENT = 13334
DISCOUNT = Fraction(1, 10)
EFFECTIVE_CENT = 12000
EV_EXACT = Fraction(EFFECTIVE_CENT)
HITRATE = Fraction(1)

SCAN_LIMIT = 41
"""Der Nenner des Budgets, das der Scan benutzt hat (14d1, E2) - frei gewaehlt, nie geraten."""

OLD_USED = 2
NEW_USED = 7
RUNNING_USED = 11
"""Drei Zaehlerstaende: voriges Ergebnis, neues Ergebnis, laufender Scan (D4/D6)."""


def _skin() -> Skin:
    """Ein Stammdatensatz, damit das Modell einen Market-Hash-Namen bilden kann (14a)."""
    return Skin(
        skin_id=SAFARI,
        name=SAFARI_NAME,
        weapon=SAFARI_NAME.split(" | ")[0],
        collection=COLLECTION,
        rarity="milspec",
        min_float="0",
        max_float="1",
        has_stattrak=False,
        has_souvenir=False,
        phase_variant=str(_P["phase_variant_none"]),
    )


def _universe() -> search.Universe:
    """Ein Skin, eine Collection; keine Preise - `max_repeats` bleibt unbekannt (0.1)."""
    return search.Universe(
        skins={SAFARI: _skin()},
        collections={COLLECTION: rules.CollectionInfo(collection_id=COLLECTION, gold_pool=())},
        prices={},
        steam_listings=(),
        csfloat_listings=(),
        buy_orders=(),
        r=Fraction(str(_P["fx_r_initial"])),
    )


def _valuation() -> valuation.Valuation:
    """Die Bewertung des einen Kandidaten: `ev_cent = floor(EV)`, `ROI = EV / C_total - 1`."""
    return valuation.Valuation(
        c_in_cent=C_IN_CENT,
        churn_cost_cent=0,
        c_total_cent=C_IN_CENT,
        ev_exact=EV_EXACT,
        ev_cent=int(EV_EXACT),
        roi=EV_EXACT / C_IN_CENT - 1,
        hitrate=HITRATE,
    )


def _candidate() -> search.Candidate:
    """Ein Kandidat ohne jedes Warnmerkmal: exakt, ein Outcome mit `P(o) = 1` und Preis."""
    return search.Candidate(
        collection=COLLECTION,
        target_wear="FN",
        target_skin_id=SAFARI,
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
                skin_id=SAFARI,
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


def _scan_result(used: int) -> pipeline.ScanResult:
    """Ein `ScanResult` von Hand - so, wie `pipeline.run_scan` ihn liefern wuerde (14a/14d1)."""
    return pipeline.ScanResult(
        build=pipeline.BuildResult(
            universe=_universe(),
            outcomes_in_universe=(SAFARI,),
            inputs_in_universe=(SAFARI,),
            skipped=(),
            budget_exhausted=False,
            requests_used=used,
            requests_limit=SCAN_LIMIT,
        ),
        result=search.SearchResult(candidates=(_candidate(),), way_a_throughput_by_skin={}),
    )


def _build_view(used: int) -> viewmodel.ScanView:
    """Das Anzeigemodell eines fertigen Scans; `used` unterscheidet die beiden Ergebnisse."""
    conn = db.connect()
    try:
        return viewmodel.build(_scan_result(used), _request(), NOW, conn)
    finally:
        conn.close()


OLD_VIEW = _build_view(OLD_USED)
"""Das Ergebnis des vorigen Laufs (D4)."""

NEW_VIEW = _build_view(NEW_USED)
"""Das Ergebnis des neuen Laufs - unterscheidbar am Zaehler der Anfragen (D4)."""


# --- Injizierte Arbeit, Starter und Fortschrittsquelle (D1, D6) ---------------------------------

class _Work:
    """Die injizierte Arbeit: sie zaehlt ihre Aufrufe und liefert der Reihe nach (D1).

    Ein `BaseException` in der Liste wird geworfen statt geliefert - so ist ein gescheiterter
    Lauf derselbe Mechanismus wie ein gelungener, nur mit anderem Ausgang.
    """

    def __init__(self, *results: object) -> None:
        self.results = list(results)
        self.calls = 0

    def __call__(self) -> object:
        self.calls += 1
        result = self.results.pop(0) if self.results else None
        if isinstance(result, BaseException):
            raise result
        return result


def _immediate(job) -> None:
    """Ein Starter, der die Arbeit sofort im selben Faden ausfuehrt (D1)."""
    job()


def _forbidden(*args: object) -> None:
    """Was hier gerufen wird, ist ein Fehler - kein Lauf, kein stiller Seiteneffekt (D9)."""
    raise AssertionError(f"unerwarteter Aufruf: {args}")


class _Deferred:
    """Ein Starter, der die Arbeit aufhebt, statt sie auszufuehren (D1).

    Nur so ist der Zustand "laeuft" ueberhaupt beobachtbar, ohne auf einen echten Faden zu
    warten: zwischen `start()` und `run()` steht der Halter still in "laeuft".
    """

    def __init__(self) -> None:
        self.jobs: list[object] = []

    def __call__(self, job) -> None:
        self.jobs.append(job)

    def run(self) -> None:
        """Die aufgehobene Arbeit ausfuehren - der Faden, den dieser Test nicht braucht."""
        self.jobs.pop(0)()


class _Reentrant:
    """Ein Starter, der aus sich heraus erneut `start()` ruft - der Wettlauf aus D3.

    Zwei Faeden, die gleichzeitig starten, sind nicht deterministisch pruefbar; dieser Starter
    ist es: er ruft `start()` genau in dem Moment, in dem der erste Start noch laeuft. Der
    Halter muss ihn ablehnen (`False`) und darf dabei nicht an seinem eigenen Schloss haengen.
    """

    def __init__(self) -> None:
        self.holder: runner.ScanRunner | None = None
        self.answers: list[bool] = []

    def __call__(self, job) -> None:
        assert self.holder is not None
        self.answers.append(self.holder.start())
        job()


class _Progress:
    """Die injizierte Fortschrittsquelle (D6): ein Schnappschuss, den der Test stellt."""

    def __init__(self, value: object = None) -> None:
        self.value = value
        self.calls = 0

    def __call__(self) -> object:
        self.calls += 1
        return self.value


def _runner(*results: object, progress=None, starter=_immediate) -> runner.ScanRunner:
    """Ein Halter mit injizierter Arbeit, Fortschrittsquelle und Starter (D1)."""
    return runner.ScanRunner(_Work(*results), progress=progress, starter=starter)


def _clock() -> datetime.datetime:
    """Die gestellte Uhr der Oberflaeche (14b, Festlegung D) - hier steht sie."""
    return NOW


def _app(holder: runner.ScanRunner | None = None, view: viewmodel.ScanView | None = None):
    """Der Zustand der App: seit 14d2 mit dem Halter (Festlegung E); die Uhr steht."""
    return webapp.AppState(view=view, runner=holder, now=_clock)


def _idle_app():
    """Ein Halter, der noch nichts gelaufen ist - und dessen Arbeit nie gerufen werden darf."""
    return _app(runner.ScanRunner(_forbidden, starter=_forbidden))


def _running_app(progress=None, view: viewmodel.ScanView | None = None):
    """Ein Halter mitten im Lauf (D4): das vorige Ergebnis `view` steht noch, das neue nicht."""
    deferred = _Deferred()
    results = [NEW_VIEW] if view is None else [view, NEW_VIEW]
    holder = runner.ScanRunner(_Work(*results), progress=progress, starter=deferred)
    if view is not None:
        holder.start()
        deferred.run()
    holder.start()
    return _app(holder), holder, deferred


# --- Zugriffe auf die Seite ---------------------------------------------------------------------

def _get(state, path: str):
    """Eine Antwort ohne Socket - ueber denselben Weg wie `serve` (wie in 14b/14c/14d1)."""
    return webapp.route(*webapp.parse_target(path), state)


def _post(state, path: str):
    """Dasselbe mit `POST` - der einzige Seiteneffekt der Anwendung (D9)."""
    return webapp.route(*webapp.parse_target(path), state, webapp.METHOD_POST)


def _body(response) -> str:
    """Der Rumpf als Text."""
    return response.body.decode("utf-8")


# --- Form des Halters (D1, D2, Festlegungen B, C, D) --------------------------------------------

def test_step14d2_the_four_states_are_public_constants():
    """D2: vier Zustaende als oeffentliche Konstanten - keine Zeichenkette im HTML."""
    states = (runner.SCAN_IDLE, runner.SCAN_RUNNING, runner.SCAN_DONE, runner.SCAN_FAILED)
    assert all(isinstance(state, str) and state for state in states)
    assert len(set(states)) == len(states)
    assert runner.SCAN_STATES == states
    assert set(runner.SCAN_STATE_TEXT) == set(states)
    words = [runner.SCAN_STATE_TEXT[state] for state in states]
    assert all(isinstance(word, str) and word.strip() for word in words)
    assert len(set(words)) == len(words)


def test_step14d2_webapp_passes_the_names_of_the_holder_on():
    """Festlegung A: ein Aufrufer soll nur eine Adresse kennen muessen (wie `OVERVIEW_PATH`)."""
    for name in ("SCAN_IDLE", "SCAN_RUNNING", "SCAN_DONE", "SCAN_FAILED", "ScanRunner"):
        assert getattr(webapp, name) is getattr(runner, name), name
        assert name in webapp.__all__, name
    assert webapp.SCAN_PATH is layout.SCAN_PATH
    assert webapp.SCAN_PATH == "/scan"
    assert "SCAN_PATH" in webapp.__all__
    assert "scan_status" in webapp.__all__


def test_step14d2_holder_work_progress_and_starter_have_the_agreed_shape():
    """Festlegung C: Arbeit, Fortschrittsquelle und Starter kommen herein (D1, D6)."""
    signature = inspect.signature(runner.ScanRunner.__init__)
    assert list(signature.parameters) == ["self", "work", "progress", "starter"]
    assert signature.parameters["progress"].default is None
    assert signature.parameters["starter"].default is runner.thread_starter
    assert list(inspect.signature(runner.ScanRunner.start).parameters) == ["self"]
    assert list(inspect.signature(runner.ScanRunner.snapshot).parameters) == ["self"]


def test_step14d2_status_progress_and_error_are_frozen_records():
    """Festlegung D: der Leseweg ist ein Schnappschuss - unveraenderlich, mit festen Feldern."""
    for record, names in (
        (runner.ScanStatus, ["state", "view", "progress", "error", "can_start"]),
        (runner.ScanProgress, ["used", "limit"]),
        (runner.ScanError, ["kind", "message"]),
    ):
        assert dataclasses.is_dataclass(record), record
        assert [field.name for field in dataclasses.fields(record)] == names, record
        assert record.__dataclass_params__.frozen, record


def test_step14d2_the_holder_does_not_import_the_application():
    """D7: `pipeline`, `steam_client` und `search` sind dem Halter verboten.

    Geprueft wird der Quelltext, nicht das Verhalten: wer den Scan im Halter zusammenbaut,
    baut ihn ein zweites Mal neben `cli.py` - und das faellt erst auf, wenn beide
    auseinanderlaufen. Der Import waere der erste Schritt dahin.
    """
    tree = ast.parse(Path(inspect.getfile(runner)).read_text(encoding="utf-8"))
    imported: set[str] = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            imported.update(alias.name for alias in node.names)
        elif isinstance(node, ast.ImportFrom):
            imported.add(node.module or "")
            imported.update(f"{node.module or ''}.{alias.name}" for alias in node.names)
    for forbidden in ("pipeline", "steam_client", "search"):
        assert not any(part.endswith(forbidden) for part in imported), (forbidden, imported)


def test_step14d2_the_holder_owns_its_state_behind_a_lock():
    """D1: der veraenderliche Zustand sitzt hinter einem `threading.Lock`.

    Geprueft wird die Struktur, nicht ein Faden: irgendein Attribut des Halters ist ein
    Schloss. Ohne das waere "nie zwei Scans gleichzeitig" (D3) eine Hoffnung und keine
    Zusicherung - `snapshot()` und `start()` laufen aus verschiedenen Faeden.
    """
    holder = _runner(OLD_VIEW)
    lock_type = type(threading.Lock())
    attributes = (
        dict(vars(holder))
        if hasattr(holder, "__dict__")
        else {name: getattr(holder, name) for name in dir(holder) if not name.startswith("__")}
    )
    locks = [value for value in attributes.values() if isinstance(value, lock_type)]
    assert locks != [], sorted(attributes)


# --- Uebergaenge (D2) ---------------------------------------------------------------------------

def test_step14d2_a_fresh_holder_has_run_nothing():
    """D2: der Anfangszustand ist "nichts gelaufen" - kein Ergebnis, kein Fehler, kein Wert."""
    status = _runner(OLD_VIEW).snapshot()
    assert status.state == runner.SCAN_IDLE
    assert status.view is None
    assert status.error is None
    assert status.progress is None
    assert status.can_start is True


def test_step14d2_start_runs_the_work_and_ends_in_done():
    """D2: nichts gelaufen -> laeuft -> fertig; das Ergebnis ist genau das der Arbeit."""
    work = _Work(OLD_VIEW)
    holder = runner.ScanRunner(work, starter=_immediate)
    assert holder.start() is True
    status = holder.snapshot()
    assert work.calls == 1
    assert status.state == runner.SCAN_DONE
    assert status.view is OLD_VIEW
    assert status.error is None
    assert status.can_start is True


def test_step14d2_while_the_work_runs_the_state_is_running():
    """D1/D2: der Zustand "laeuft" ist ohne echten Faden beobachtbar (aufgehobener Starter)."""
    deferred = _Deferred()
    work = _Work(OLD_VIEW)
    holder = runner.ScanRunner(work, starter=deferred)
    assert holder.start() is True
    running = holder.snapshot()
    assert running.state == runner.SCAN_RUNNING
    assert running.can_start is False
    assert work.calls == 0
    deferred.run()
    done = holder.snapshot()
    assert done.state == runner.SCAN_DONE
    assert done.view is OLD_VIEW
    assert work.calls == 1


def test_step14d2_a_second_start_while_running_is_refused():
    """D3: nie zwei Scans gleichzeitig - der zweite Start laeuft nicht, er wird abgelehnt."""
    deferred = _Deferred()
    work = _Work(OLD_VIEW, NEW_VIEW)
    holder = runner.ScanRunner(work, starter=deferred)
    assert holder.start() is True
    assert holder.start() is False
    assert holder.start() is False
    assert len(deferred.jobs) == 1
    assert holder.snapshot().state == runner.SCAN_RUNNING
    deferred.run()
    assert work.calls == 1
    assert holder.snapshot().view is OLD_VIEW


def test_step14d2_a_start_during_the_start_yields_exactly_one_run():
    """D3: der Wettlauf - ein Start waehrend des laufenden Starts ergibt genau einen Lauf.

    Der Starter ruft `start()` aus sich heraus. Damit steht der zweite Start genau in dem
    Fenster, das ein zweiter Faden ausnutzen wuerde. Haengt der Halter dabei an seinem eigenen
    Schloss, laeuft dieser Test nicht durch - genau das soll er zeigen.
    """
    reentrant = _Reentrant()
    work = _Work(OLD_VIEW, NEW_VIEW)
    holder = runner.ScanRunner(work, starter=reentrant)
    reentrant.holder = holder
    assert holder.start() is True
    assert reentrant.answers == [False]
    assert work.calls == 1
    assert holder.snapshot().state == runner.SCAN_DONE


def test_step14d2_the_work_cannot_start_itself_again():
    """D3: auch aus der laufenden Arbeit heraus gibt es keinen zweiten Lauf."""
    answers: list[bool] = []
    holder: runner.ScanRunner | None = None

    def work():
        assert holder is not None
        answers.append(holder.start())
        return OLD_VIEW

    holder = runner.ScanRunner(work, starter=_immediate)
    assert holder.start() is True
    assert answers == [False]
    assert holder.snapshot().state == runner.SCAN_DONE


def test_step14d2_a_failing_work_becomes_a_state_and_not_a_silent_stop(capsys):
    """D5: Klasse und Meldung werden zum Zustand; der Stapelverlauf geht nach stderr."""
    error = ValueError("Steam antwortet nicht")
    holder = _runner(error)
    assert holder.start() is True
    status = holder.snapshot()
    assert status.state == runner.SCAN_FAILED
    assert status.error == runner.ScanError(kind="ValueError", message="Steam antwortet nicht")
    assert status.view is None
    captured = capsys.readouterr()
    assert "ValueError" in captured.err
    assert "Traceback" in captured.err
    assert captured.out == ""


def test_step14d2_a_failed_run_does_not_replace_the_last_good_result():
    """D4: ein kaputter Lauf nimmt dem Nutzer kein gutes Ergebnis weg."""
    holder = _runner(OLD_VIEW, RuntimeError("kaputt"))
    holder.start()
    holder.start()
    status = holder.snapshot()
    assert status.state == runner.SCAN_FAILED
    assert status.view is OLD_VIEW
    assert status.error is not None


def test_step14d2_after_a_failure_a_new_start_is_possible():
    """D5: ein gescheiterter Lauf sperrt die App nicht - der naechste Start geht."""
    holder = _runner(RuntimeError("kaputt"), NEW_VIEW)
    holder.start()
    assert holder.snapshot().state == runner.SCAN_FAILED
    assert holder.start() is True
    status = holder.snapshot()
    assert status.state == runner.SCAN_DONE
    assert status.view is NEW_VIEW
    assert status.error is None


def test_step14d2_the_previous_result_stays_until_the_new_run_is_done():
    """D4: nie ein halber Stand als ganzer - das neue Ergebnis ersetzt erst am Ende."""
    deferred = _Deferred()
    holder = runner.ScanRunner(_Work(OLD_VIEW, NEW_VIEW), starter=deferred)
    holder.start()
    deferred.run()
    assert holder.snapshot().view is OLD_VIEW
    holder.start()
    during = holder.snapshot()
    assert during.state == runner.SCAN_RUNNING
    assert during.view is OLD_VIEW
    deferred.run()
    after = holder.snapshot()
    assert after.state == runner.SCAN_DONE
    assert after.view is NEW_VIEW


def test_step14d2_these_transitions_do_not_exist():
    """D2: die verbotenen Uebergaenge - gepinnt, damit niemand sie aus Versehen einbaut.

    Es gibt keinen Weg zurueck nach "nichts gelaufen", keinen Weg von "fertig" nach "laeuft"
    ohne Start, und `snapshot()` bewegt nichts. Ebenso gibt es kein Abbrechen (D11): ein
    halber Scan, den die Oberflaeche wegwirft, waere ein Ergebnis, das niemand mehr einordnen
    kann.
    """
    holder = _runner(OLD_VIEW, RuntimeError("kaputt"))
    holder.start()
    for _ in range(3):
        assert holder.snapshot().state == runner.SCAN_DONE
        assert holder.snapshot().view is OLD_VIEW
    holder.start()
    for _ in range(3):
        assert holder.snapshot().state == runner.SCAN_FAILED
    for name in ("reset", "clear", "cancel", "stop", "abort"):
        assert not hasattr(holder, name), name
    assert holder.snapshot().state != runner.SCAN_IDLE


def test_step14d2_the_state_never_stays_running_after_the_work_returned():
    """D2: auch ein `BaseException` laesst den Halter nicht in "laeuft" stehen.

    Ein Halter, der nach einem `KeyboardInterrupt` fuer immer "laeuft" sagt, nimmt dem Nutzer
    jeden weiteren Scan - und zwar still. Die Ausnahme selbst wird nicht geschluckt: sie ist
    keine Sache des Scans.
    """
    holder = _runner(KeyboardInterrupt())
    with pytest.raises(KeyboardInterrupt):
        holder.start()
    status = holder.snapshot()
    assert status.state == runner.SCAN_FAILED
    assert status.error is not None
    assert status.error.kind == "KeyboardInterrupt"


def test_step14d2_the_holder_does_not_look_into_the_result():
    """D7: der Halter haelt, was die Arbeit liefert - er kennt das Modell nicht."""
    result = object()
    holder = _runner(result)
    holder.start()
    assert holder.snapshot().view is result


# --- Fortschritt (D6) ---------------------------------------------------------------------------

def test_step14d2_progress_is_a_snapshot_of_the_injected_source_while_running():
    """D6: waehrend des Laufs ist der Fortschritt abrufbar - jedes Mal frisch, nie gemerkt."""
    progress = _Progress(runner.ScanProgress(used=0, limit=SCAN_LIMIT))
    deferred = _Deferred()
    holder = runner.ScanRunner(_Work(OLD_VIEW), progress=progress, starter=deferred)
    holder.start()
    assert holder.snapshot().progress == runner.ScanProgress(used=0, limit=SCAN_LIMIT)
    progress.value = runner.ScanProgress(used=RUNNING_USED, limit=SCAN_LIMIT)
    assert holder.snapshot().progress == runner.ScanProgress(used=RUNNING_USED, limit=SCAN_LIMIT)
    deferred.run()
    assert holder.snapshot().progress is None


def test_step14d2_progress_is_only_asked_while_a_scan_runs():
    """D6: kein Fortschritt eines Scans, der nicht laeuft - das waere eine falsche Auskunft."""
    progress = _Progress(runner.ScanProgress(used=RUNNING_USED, limit=SCAN_LIMIT))
    holder = runner.ScanRunner(_Work(OLD_VIEW), progress=progress, starter=_immediate)
    assert holder.snapshot().progress is None
    assert progress.calls == 0
    holder.start()
    assert holder.snapshot().progress is None
    assert progress.calls == 0


def test_step14d2_without_a_source_there_is_no_guessed_progress():
    """D6/CLAUDE.md: ohne Fortschrittsquelle bleibt der Fortschritt unbekannt, nie eine 0."""
    deferred = _Deferred()
    holder = runner.ScanRunner(_Work(OLD_VIEW), starter=deferred)
    holder.start()
    assert holder.snapshot().progress is None
    deferred.run()


def test_step14d2_the_default_starter_builds_a_daemon_thread(monkeypatch):
    """D1: die Vorbelegung ist ein Faden - strukturell geprueft, ohne einen zu starten.

    Ein echter Faden braeuchte ein Warten, und ein Warten braeuchte ein Zeitlimit; ein Test
    mit Zeitlimit wird irgendwann grundlos rot. Geprueft wird darum, was der Starter baut:
    einen Faden auf die uebergebene Arbeit, der den Prozess beim Beenden nicht festhaelt.
    """
    built: list[dict] = []

    class _FakeThread:
        def __init__(self, **kwargs):
            self.kwargs = kwargs
            self.started = 0

        def start(self):
            self.started += 1
            built.append({**self.kwargs, "started": self.started})

    monkeypatch.setattr(runner.threading, "Thread", _FakeThread)
    job = _Work(None)
    runner.thread_starter(job)
    assert len(built) == 1
    assert built[0]["target"] is job
    assert built[0]["daemon"] is True
    assert built[0]["started"] == 1
    assert job.calls == 0


# --- Der Zustand der App (Festlegung E) ---------------------------------------------------------

def test_step14d2_app_state_carries_the_holder_and_keeps_the_14b_behaviour():
    """Festlegung E: ohne Halter ist alles wie in 14b - der Zustand kommt injiziert."""
    fields = {field.name: field for field in dataclasses.fields(webapp.AppState)}
    assert "runner" in fields
    assert fields["runner"].default is None
    empty = webapp.scan_status(webapp.AppState())
    assert empty.state == runner.SCAN_IDLE
    assert empty.view is None
    assert empty.can_start is False
    injected = webapp.scan_status(webapp.AppState(view=OLD_VIEW))
    assert injected.state == runner.SCAN_DONE
    assert injected.view is OLD_VIEW
    assert injected.can_start is False
    assert injected.progress is None
    assert injected.error is None


def test_step14d2_with_a_holder_the_holder_alone_says_what_is_shown():
    """Festlegung E: zwei Quellen fuer dasselbe Ergebnis waeren der halbe Stand aus D4."""
    holder = _runner(NEW_VIEW)
    state = _app(holder, view=OLD_VIEW)
    assert webapp.scan_status(state).view is None
    holder.start()
    assert webapp.scan_status(state).view is NEW_VIEW


# --- Routen (D8, D9) ----------------------------------------------------------------------------

def test_step14d2_post_scan_starts_and_answers_with_a_redirect():
    """D8: `POST /scan` startet genau einen Lauf und leitet auf die Uebersicht weiter."""
    work = _Work(OLD_VIEW)
    holder = runner.ScanRunner(work, starter=_immediate)
    response = _post(_app(holder), webapp.SCAN_PATH)
    assert response.status == webapp.STATUS_SEE_OTHER == 303
    assert ("Location", layout.OVERVIEW_PATH) in tuple(response.headers)
    assert response.content_type == webapp.TEXT_CONTENT_TYPE
    assert _body(response).strip() != ""
    assert work.calls == 1
    assert holder.snapshot().state == runner.SCAN_DONE


def test_step14d2_reloading_the_overview_starts_no_second_scan():
    """D8: darum die Weiterleitung - die Uebersicht selbst loest nichts aus."""
    work = _Work(OLD_VIEW, NEW_VIEW)
    holder = runner.ScanRunner(work, starter=_immediate)
    state = _app(holder)
    _post(state, webapp.SCAN_PATH)
    for _ in range(3):
        assert _get(state, layout.OVERVIEW_PATH).status == webapp.STATUS_OK
    assert work.calls == 1
    assert holder.snapshot().view is OLD_VIEW


def test_step14d2_get_on_the_scan_route_is_405_with_allow_post():
    """D8: es gibt kein `GET /scan` - ein Scan ist keine Adresse, die man besuchen kann."""
    state = _idle_app()
    for method in (webapp.METHOD_GET, "PUT", "DELETE"):
        response = webapp.route(webapp.SCAN_PATH, {}, state, method)
        assert response.status == webapp.STATUS_METHOD_NOT_ALLOWED, method
        assert ("Allow", webapp.METHOD_POST) in tuple(response.headers), method
        assert _body(response).strip() != "", method


def test_step14d2_the_allow_header_names_the_methods_of_its_path():
    """D8: der `Allow`-Kopf stimmt nicht mehr global - auf `/scan` `POST`, sonst `GET`."""
    state = _idle_app()
    for path in (layout.OVERVIEW_PATH, layout.CANDIDATES_PATH, layout.detail_path(1),
                 layout.STYLESHEET_PATH):
        for method in (webapp.METHOD_POST, "PUT", "DELETE"):
            response = webapp.route(path, {}, state, method)
            assert response.status == webapp.STATUS_METHOD_NOT_ALLOWED, (path, method)
            assert ("Allow", webapp.METHOD_GET) in tuple(response.headers), (path, method)
    assert webapp.ALLOW_HEADER == ("Allow", webapp.METHOD_GET)


def test_step14d2_post_to_another_path_starts_nothing():
    """D8: die 405-Zusicherungen aus 14b/14c gelten unveraendert - und loesen nichts aus."""
    holder = runner.ScanRunner(_forbidden, starter=_forbidden)
    state = _app(holder, view=OLD_VIEW)
    for path in (layout.OVERVIEW_PATH, layout.CANDIDATES_PATH, layout.detail_path(1)):
        assert webapp.route(path, {}, state, webapp.METHOD_POST).status == 405, path
    assert holder.snapshot().state == runner.SCAN_IDLE


def test_step14d2_no_get_route_starts_or_changes_anything():
    """D9: `route` ist nur noch fuer `GET` rein - und genau das wird hier gepinnt.

    Der Halter bekommt eine Arbeit und einen Starter, die beide nicht gerufen werden duerfen.
    Jede `GET`-Route der App wird abgefragt, auch die, die 404 und 400 antworten; danach steht
    der Halter unveraendert auf "nichts gelaufen".
    """
    holder = runner.ScanRunner(_forbidden, progress=_forbidden, starter=_forbidden)
    state = _app(holder, view=OLD_VIEW)
    before = holder.snapshot()
    paths = (
        layout.OVERVIEW_PATH,
        f"{layout.OVERVIEW_PATH}?sort=roi",
        layout.CANDIDATES_PATH,
        layout.sort_path(layout.DEFAULT_SORT),
        f"{layout.CANDIDATES_PATH}?quatsch=1",
        layout.detail_path(1),
        layout.detail_path(99),
        layout.STYLESHEET_PATH,
        "/gibt-es-nicht",
        webapp.SCAN_PATH,
    )
    for path in paths:
        _get(state, path)
    assert holder.snapshot() == before
    assert before.state == runner.SCAN_IDLE


def test_step14d2_a_start_while_a_scan_runs_is_refused_visibly():
    """D3/Festlegung J: der Nutzer erfaehrt, dass sein Klick nichts ausgeloest hat."""
    state, holder, deferred = _running_app()
    response = _post(state, webapp.SCAN_PATH)
    assert response.status == webapp.STATUS_CONFLICT == 409
    assert response.content_type == webapp.TEXT_CONTENT_TYPE
    assert webapp.SCAN_BUSY_NOTE in _body(response)
    assert len(deferred.jobs) == 1
    assert holder.snapshot().state == runner.SCAN_RUNNING
    deferred.run()
    assert holder.snapshot().state == runner.SCAN_DONE


def test_step14d2_without_a_holder_the_app_refuses_to_claim_a_scan():
    """Festlegung J: kein Halter, kein Scan - ein stilles 303 wuerde einen Lauf behaupten."""
    response = _post(webapp.AppState(view=OLD_VIEW), webapp.SCAN_PATH)
    assert response.status == webapp.STATUS_UNAVAILABLE == 503
    assert response.content_type == webapp.TEXT_CONTENT_TYPE
    assert webapp.SCAN_UNAVAILABLE_NOTE in _body(response)


def test_step14d2_a_post_with_parameters_is_rejected_and_starts_nothing():
    """B2 aus 14c2, jetzt fuer `POST`: ein unbekannter Parameter versteckt einen Tippfehler."""
    holder = runner.ScanRunner(_forbidden, starter=_forbidden)
    state = _app(holder)
    response = _post(state, f"{webapp.SCAN_PATH}?c_max=999")
    assert response.status == webapp.STATUS_BAD_REQUEST
    assert "c_max" in _body(response)
    assert holder.snapshot().state == runner.SCAN_IDLE


