"""Schritt 14d5 - `cli serve`: der Einstiegspunkt der Weboberflaeche.

Spezifikation: docs/TASKS.md Zeile 14d5 ("Einstiegspunkt": ein Befehl baut Halter und Server
aus denselben Teilen wie `cli scan`, **laedt den letzten Scan beim Start** und **speichert
nach jedem fertigen Lauf**; dazu der Rundlauf, den 14d4 nicht leisten konnte - ein von
`viewmodel.build` wirklich gebautes Modell durch Speichern und Laden), docs/PLAN.md
"Nutzerfluss" Schritte 1 und 5, 3.4 (Anfragebudget je Scan) und Anhang C (Bankroll-Warnung).

Was dieser Schritt verdrahtet
=============================

Heute ruft niemand `webapp.serve`, niemand baut den Halter aus `runner.py`, und `scanstore` ist
toter Code. Dieser Schritt setzt `pipeline.run_scan` + `viewmodel.build` + `RequestBudget` zu
`work` und `progress` zusammen, haengt sie an `runner.ScanRunner`, gibt den Halter als
`webapp.AppState.runner` an `webapp.serve` und legt das Ergebnis jedes fertigen Laufs mit
`scanstore.save` ab.

Entscheidungen des Teamleiters (verbindlich fuer Schritt 14d5)
=============================================================

E1. Kein zweiter Ort fuer den Zusammenbau. `cli scan` baut heute Schema, Collections, Anfrage,
    Clients und Budget zusammen; `serve` benutzt **dieselbe** Stelle. Wer sie kopiert, hat zwei
    Wahrheiten darueber, was ein Scan ist. Verhaltensneutral fuer `cli scan`:
    `tests/test_step13b_cli.py` und die Golden-Fixture
    `tests/fixtures/step14c5_cli_text_ohne_stufe.json` bleiben unveraendert gruen.
E2. Jeder Lauf bekommt ein frisches Budget (3.4: das Budget gilt je Scan); ein zweiter Lauf
    hungert nicht am Rest des ersten. Die Fortschrittsquelle zeigt auf das Budget des
    **laufenden** Laufs, nicht auf ein altes.
E3. Speichern nach jedem fertigen Lauf, Laden beim Start. Scheitert das Speichern, ist der Lauf
    trotzdem fertig: das Ergebnis liegt im Halter und ist gut, nur seine Ablage misslang - der
    Fehlschlag geht laut nach stderr und verwirft nichts. Ein gescheiterter Lauf speichert
    nichts.
E4. Faeden und die Datenbank. `sqlite3`-Verbindungen gehoeren nicht ueber Fadengrenzen
    (`check_same_thread` ist in `db.connect` nicht abgeschaltet). Wer welche Verbindung
    anfasst:

        Startfaden (im Befehl `serve`, vor `webapp.serve`):
            `db.connect(db_path)` -> `scanstore.load(conn)` (SELECT auf `last_scan`)
            -> `conn.close()`. Die Verbindung ueberlebt den Befehlsaufruf nicht.
        Scanfaden (je Lauf, in `work`):
            `db.connect(db_path)` -> `pipeline.run_scan` schreibt `api_cache`,
            `steam_listings` und die Orderbuecher -> `viewmodel.build` liest den
            `pricehistory`-Eintrag des Ziel-Outcomes -> `scanstore.save(conn, view)`
            -> `conn.close()`. Jeder Lauf oeffnet und schliesst seine eigene Verbindung.
        Anfragefaeden (`http.server`, in `route`):
            **keine** Verbindung. Gerendert wird das fertige `viewmodel.ScanView` aus dem
            Halter; die einzige Datei, die eine Anfrage liest, ist `design/_ds/styles.css`.
            `webapp` und `tradeup.web.*` importieren `db` nicht.

    Daraus folgt die Loesung: keine Verbindung wandert von einem Faden in einen anderen, und
    `check_same_thread` bleibt an. Gepinnt von
    `test_step14d5_every_run_opens_and_closes_its_own_connection`,
    `test_step14d5_no_connection_crosses_from_the_start_into_a_run` und
    `test_step14d5_answering_a_request_needs_no_database`.
E5. Host und Port sind Konfiguration, keine Mechanik: Argumente des Befehls, ihre Vorbelegung
    in params.yaml als `web_host`/`web_port` im Stil von `steam_country`/`steam_language`
    ("Konfiguration, keine Mechanik"). Keine Zahl im Code - die AST-Regel aus 13b
    (`test_step13b_module_holds_no_number_of_its_own`, Zahlen nur 0-3) gilt weiter und wird
    hier fuer diesen Schritt noch einmal gepinnt, denn der Port ist die Versuchung.
E6. Der Rundlauf, den 14d4 nicht leisten konnte: ein von `viewmodel.build` **wirklich**
    gebautes Modell geht durch Speichern und Laden und kommt exakt zurueck. 14d4 prueft
    handgebaute `ScanView`s (`SAMPLES`); hier ist es das Modell, das der Lauf selbst gebaut
    hat. Der kuerzeste Weg dorthin ist das Szenario aus 14d3 in dieser Datei nachgebaut
    (`_scan_result`) und **nicht** importiert: "ein Test importiert keinen anderen Test"
    (tests/test_step13b_cli.py, `_QueryTransport`). Nachgebaut wird nur der eine
    `ScanResult` - er dient zugleich als Rueckgabe der eingespeisten `pipeline.run_scan`, so
    dass jeder Test dieser Datei mit derselben einen Vorlage auskommt.
E7. Kein Netzwerk, kein `sleep`, kein echter Faden. Was gestartet wird, wird eingespeist:
    `webapp.serve` wird ueber das Modulobjekt gerufen (wie `pipeline.run_scan` in 13b,
    Festlegung I) und im Test ersetzt; `work` und `progress` werden direkt gerufen, nie ueber
    `ScanRunner.start()` mit dem echten `thread_starter`. `webapp.serve` selbst bleibt
    ungetestet (14b Entscheidung 1).
E8. Der geladene Stand muss beim Start sichtbar sein, ohne dass ein Lauf stattfand. Mit Halter
    sagt allein der Halter, was zu sehen ist
    (`test_step14d2_with_a_holder_the_holder_alone_says_what_is_shown`), und die Signatur von
    `ScanRunner.__init__` ist auf `["self", "work", "progress", "starter"]` gepinnt
    (`test_step14d2_holder_work_progress_and_starter_have_the_agreed_shape`). Der geladene
    Stand kann darum weder ueber `AppState.view` noch ueber einen neuen Konstruktorparameter
    hinein. Vorschlag, hier gepinnt: eine neue Methode `ScanRunner.restore(view) -> bool`, die
    **nur** aus `SCAN_IDLE` heraus wirkt (D2: kein Weg zurueck; D4: nie ein neueres Ergebnis
    ueberschreiben). Kein bestehender Test wird dafuer angefasst.

E9. Nachtrag aus Phase 2, `serve` und `:memory:`: der Befehl lehnt die Vorbelegung `--db
    :memory:` ab (Exit 2, `cli.MEMORY_DB_REFUSED`). Mit ihr bekaeme jeder Lauf eine eigene,
    leere Datenbank - kein Cache ueber Laeufe hinweg, und der beim Start geladene Stand waere
    nach jedem Lauf wieder weg. Ein Server, dessen ganzer Zweck das Ueberdauern ist, darf
    nicht in einem Modus laufen, der richtig aussieht und alles vergisst; die Meldung sagt
    darum, **warum**, und nicht nur "geht nicht". Ein eigener Vorbelegungspfad entsteht dabei
    nicht: einen Dateipfad zu erfinden hiesse raten, und eine Vorbelegung, die still eine
    Datei anlegt, ist schlechter als eine Nachfrage. Das Argument `--db` **existiert** mit
    derselben Vorbelegung wie bei `scan` (das pinnt
    `test_step14d5_serve_takes_the_same_scan_arguments_as_scan`); `serve` prueft es nur
    zusaetzlich. Gepinnt von
    `test_step14d5_serve_refuses_a_database_in_memory` und
    `test_step14d5_the_refusal_of_the_memory_database_says_why`.
E10. Nachtrag aus Phase 2, die Namen: `ScanJob`, `build_job` und `ScanWork` sind oeffentlich.
    E1 erhebt den Zusammenbau zur einen Aussage darueber, was ein Scan ist; etwas so
    Zentrales privat zu nennen und dann aus dem Test hineinzugreifen, waere das falsche
    Signal. `cli._job` und `cli._ScanWork` bleiben als dieselben Objekte bestehen - die
    Aufrufstellen in `cli.py` gehen ueber `_job`, damit **eine** Stelle genuegt, um den
    Zusammenbau zu beobachten (`test_step14d5_scan_and_serve_build_the_same_job`). Die
    Auflistung unter "Erwartete Form" ist die von Phase 1 und nennt darum noch `_Job`: die
    Klasse heisst `cli.ScanJob` und hat keinen zweiten Namen, weil kein Test sie beim Namen
    nennt. `_run_job` und `_serve` bleiben privat - sie sind Innenleben des Befehls.

Erwartete Form (Phase 1: hier festgelegt, in Phase 2 gebaut)
============================================================

    cli._Job(schema, collection_ids, request, db_path, deps): frozen dataclass - ein
        zusammengebauter Scan (E1)
    cli._job(args, *, err, deps) -> _Job: der eine Zusammenbau; prueft die Eingaben aus
        Nutzerfluss 1 und schreibt die Bankroll-Warnung (Anhang C)
    cli._run_job(job, now, *, on_budget=None, on_view=None) -> viewmodel.ScanView: ein Lauf;
        oeffnet und schliesst seine eigene Verbindung (E4), meldet sein Budget ueber
        `on_budget` (E2) und reicht das fertige Modell ueber `on_view` weiter, solange die
        Verbindung offen ist (E3)
    cli._ScanWork(job, clock, err): `__call__() -> viewmodel.ScanView` ist die Arbeit des
        Halters, `progress() -> runner.ScanProgress | None` seine Fortschrittsquelle
    cli._serve(args, *, out, err, clock, deps) -> int
    cli.COMMAND_SERVE = "serve"
    runner.ScanRunner.restore(view: object) -> bool (E8)
    params.yaml: `web_host`, `web_port` (E5)

Nicht hier
==========

*   `webapp.serve` selbst (14b Entscheidung 1) und alles, was ein Socket braucht.
*   Die Eingabemaske der Oberflaeche (Nutzerfluss 1 im Browser): das ist 14e.
*   Die Anzeige des Laufs (14d3) und das Format des Speichers (14d4).

Beruehrte Annahmen aus Anhang A: keine.
"""
from __future__ import annotations

import ast
import datetime
import inspect
import io
import sqlite3
from fractions import Fraction
from pathlib import Path

import pytest

from tradeup import (
    cli,
    db,
    params,
    pipeline,
    rules,
    runner,
    scanstore,
    search,
    valuation,
    viewmodel,
    webapp,
)
from tradeup.schema.model import Skin

_P = params.load()
UTC = datetime.UTC
NOW = datetime.datetime(2026, 9, 11, 12, tzinfo=UTC)

FIXTURES = Path(__file__).parent / "fixtures"
SNAPSHOT = FIXTURES / "skins_snapshot_dust2_mini.synthetic.json"

PARAMS_LIMIT = int(_P["steam_rate_limit_per_min"]) * int(_P["scan_interval_min"])
"""3.4: das Anfragebudget je Scan - der Nenner, den jeder Lauf frisch bekommt (E2)."""

# --- Szenario (nachgebaut aus 14d3/14a; ein Test importiert keinen anderen Test) ----------------

COLLECTION = "collection-set-dust-2"
SAFARI = "skin-430436880a99"
SAFARI_NAME = "AK-47 | Safari Mesh"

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

SCAN_LIMIT = 41
"""Der Nenner, den der eingespeiste `ScanResult` traegt (14d1) - frei gewaehlt, nie geraten."""

FIRST_USED = 2
SECOND_USED = 7
"""Zwei Zaehlerstaende, damit die beiden Laeufe unterscheidbar sind (E2)."""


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
    """Ein Kandidat ohne Warnmerkmal: exakt, ein Outcome mit `P(o) = 1` und Preis."""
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


def _scan_result(used: int) -> pipeline.ScanResult:
    """Ein `ScanResult`, wie `pipeline.run_scan` ihn liefert; `used` unterscheidet die Laeufe."""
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


# --- Eingespeiste Teile (E7: kein Netz, kein Faden) ---------------------------------------------

def _no_transport(url):
    """Ein Transport, der nie gerufen werden darf: dieser Schritt stellt keine Anfrage."""
    raise AssertionError(f"kein Netz in diesem Schritt: {url}")


DEPS = cli.Deps(transport=_no_transport, query_transport=_no_transport)
"""Beide Transporte eingespeist - es geht kein Socket auf (tests/conftest.py)."""


class _Run:
    """Eingespeistes `pipeline.run_scan`: merkt sich, was es bekam, und verbraucht Budget.

    `spend` Anfragen je Lauf, damit der Fortschritt eines laufenden Scans etwas zu melden hat;
    `watch` wird **waehrend** des Laufs gerufen - nur dort ist der Fortschritt eine Aussage
    ueber den laufenden Lauf (E2).
    """

    def __init__(self, used=FIRST_USED, spend=0, watch=None, error=None):
        self.used = used
        self.spend = spend
        self.watch = watch
        self.error = error
        self.calls = []

    def __call__(self, schema, collection_ids, request, clients, now):
        self.calls.append(
            {
                "schema": schema,
                "collections": tuple(collection_ids),
                "request": request,
                "clients": clients,
                "budget": clients.budget,
                "now": now,
                "remaining_at_start": clients.budget.remaining,
            }
        )
        for _ in range(self.spend):
            clients.budget.spend()
        if self.watch is not None:
            self.watch()
        if self.error is not None:
            raise self.error
        return _scan_result(self.used)


class _Served:
    """Eingespeistes `webapp.serve`: nimmt Zustand, Host und Port entgegen und kehrt zurueck."""

    def __init__(self):
        self.calls = []

    def __call__(self, state, host, port):
        self.calls.append((state, host, port))

    @property
    def state(self):
        """Der eine Zustand, den der Befehl dem Server gegeben hat."""
        assert len(self.calls) == 1, self.calls
        return self.calls[0][0]


@pytest.fixture
def db_path(tmp_path):
    """Eine DB-Datei: `:memory:` bewiese hier nichts, denn dort stirbt sie mit der Verbindung."""
    return str(tmp_path / "tradeup.sqlite3")


def _scan_argv(db_path, *extra):
    """Die Eingabe aus Nutzerfluss Schritt 1 als Kommandozeile (ohne den Unterbefehl)."""
    return [
        "--schema", str(SNAPSHOT),
        "--db", db_path,
        "--collection", COLLECTION,
        "--c-max", str(C_MAX),
        "--hitrate-min", HR_MIN,
        "--wear", "FN",
        *extra,
    ]


def _main(argv, *, now=NOW):
    """`cli.main` mit abgefangenen Stroemen; gibt `(code, out, err)` zurueck."""
    out, err = io.StringIO(), io.StringIO()
    code = cli.main(list(argv), out=out, err=err, now=now, deps=DEPS)
    return code, out.getvalue(), err.getvalue()


def _parse(argv):
    """Die Argumente eines Befehls, so wie `cli.main` sie liest."""
    return cli._build_parser(params.load()).parse_args(list(argv))


def _job_of(argv, err=None):
    """Der eine Zusammenbau (E1) fuer ein `serve`-Kommando."""
    return cli._job(_parse(argv), err=io.StringIO() if err is None else err, deps=DEPS)


def _work_of(db_path, err=None, clock=None):
    """Arbeit und Fortschrittsquelle eines Servers - ohne Halter, ohne Faden (E7)."""
    return cli._ScanWork(
        _job_of(["serve", *_scan_argv(db_path)], err),
        (lambda: NOW) if clock is None else clock,
        io.StringIO() if err is None else err,
    )


def _stored(db_path):
    """Der gespeicherte Stand, mit einer frischen Verbindung gelesen (14d4)."""
    conn = db.connect(db_path)
    try:
        return scanstore.load(conn)
    finally:
        conn.close()


# --- E1: kein zweiter Ort fuer den Zusammenbau --------------------------------------------------

def test_step14d5_scan_and_serve_build_the_same_job(monkeypatch, db_path):
    """E1: beide Wege gehen durch dieselbe Funktion und bekommen denselben Scan heraus."""
    seen = []
    original = cli._job

    def _spy(args, **kwargs):
        job = original(args, **kwargs)
        seen.append(job)
        return job

    monkeypatch.setattr(cli, "_job", _spy)
    monkeypatch.setattr(cli.pipeline, "run_scan", _Run())
    monkeypatch.setattr(cli.webapp, "serve", _Served())
    assert _main(["scan", *_scan_argv(db_path)])[0] == cli.EXIT_OK
    assert _main(["serve", *_scan_argv(db_path)])[0] == cli.EXIT_OK
    assert len(seen) == 2
    first, second = seen
    assert first.collection_ids == second.collection_ids == (COLLECTION,)
    assert first.request == second.request
    assert first.db_path == second.db_path == db_path
    assert type(first.schema) is type(second.schema)


def test_step14d5_the_scan_is_assembled_in_exactly_one_place():
    """E1: Anfrage, Clients und Budget entstehen je genau einmal im Quelltext von `cli.py`.

    Geprueft wird der Quelltext und nicht nur das Verhalten: ein zweiter Zusammenbau faellt
    sonst erst auf, wenn die beiden Wege auseinandergelaufen sind.
    """
    built = [
        node.func.attr
        for node in ast.walk(ast.parse(inspect.getsource(cli)))
        if isinstance(node, ast.Call) and isinstance(node.func, ast.Attribute)
    ]
    for name in ("SearchRequest", "Clients", "from_params"):
        assert built.count(name) == 1, (name, built.count(name))


def test_step14d5_serve_takes_the_same_scan_arguments_as_scan():
    """E1: dieselben Eingaben aus Nutzerfluss 1 mit denselben Vorbelegungen aus params."""
    shared = ("schema", "db", "collection", "c_max", "hitrate_min", "wear", "gold", "bankroll")
    bare = ["--schema", str(SNAPSHOT), "--collection", COLLECTION]
    scan_args = _parse(["scan", *bare])
    serve_args = _parse(["serve", *bare])
    for name in shared:
        assert getattr(serve_args, name) == getattr(scan_args, name), name


def test_step14d5_the_bankroll_warning_also_reaches_the_server(monkeypatch, db_path):
    """Anhang C: die Warnung haengt am Zusammenbau, also warnt auch `serve` - kein Abbruch."""
    monkeypatch.setattr(cli.webapp, "serve", _Served())
    code, _out, err = _main(["serve", *_scan_argv(db_path, "--bankroll", str(C_MAX))])
    assert code == cli.EXIT_OK
    assert "Anhang C" in err


# --- E5: Host und Port sind Konfiguration -------------------------------------------------------

def test_step14d5_params_carry_host_and_port_as_configuration():
    """E5: die Vorbelegung steht in params.yaml, nicht im Code."""
    p = params.load()
    assert isinstance(p["web_host"], str)
    assert int(p["web_port"]) > 0


def test_step14d5_host_and_port_come_from_params(monkeypatch, db_path):
    """E5: ohne Angabe reicht der Befehl die Vorbelegung aus params an `webapp.serve` weiter."""
    served = _Served()
    monkeypatch.setattr(cli.webapp, "serve", served)
    p = params.load()
    assert _main(["serve", *_scan_argv(db_path)])[0] == cli.EXIT_OK
    _state, host, port = served.calls[0]
    assert host == str(p["web_host"])
    assert port == int(p["web_port"])


def test_step14d5_host_and_port_can_be_given(monkeypatch, db_path):
    """E5: Argumente des Befehls - die Vorbelegung ist eine Vorbelegung, keine Festlegung."""
    served = _Served()
    monkeypatch.setattr(cli.webapp, "serve", served)
    argv = ["serve", *_scan_argv(db_path, "--host", "0.0.0.0", "--port", "8123")]
    assert _main(argv)[0] == cli.EXIT_OK
    _state, host, port = served.calls[0]
    assert (host, port) == ("0.0.0.0", 8123)


def test_step14d5_the_module_still_holds_no_number_of_its_own():
    """E5/CLAUDE.md: jede Zahl kommt aus params.yaml; 0-3 sind die Exit-Codes (13b, H).

    Dieselbe Regel wie `test_step13b_module_holds_no_number_of_its_own`, hier noch einmal
    gepinnt: der Port ist die Versuchung dieses Schritts.
    """
    numbers = {
        node.value
        for node in ast.walk(ast.parse(inspect.getsource(cli)))
        if isinstance(node, ast.Constant)
        and isinstance(node.value, (int, float))
        and not isinstance(node.value, bool)
    }
    assert numbers <= {0, 1, 2, 3}, f"Zahlen im Modul: {sorted(numbers - {0, 1, 2, 3})}"


# --- E2: jeder Lauf bekommt ein frisches Budget -------------------------------------------------

def test_step14d5_every_run_gets_a_fresh_budget(monkeypatch, db_path):
    """E2/3.4: das Budget gilt je Scan - der zweite Lauf hungert nicht am Rest des ersten."""
    run = _Run(spend=FIRST_USED)
    monkeypatch.setattr(cli.pipeline, "run_scan", run)
    work = _work_of(db_path)
    work()
    work()
    first, second = run.calls
    assert first["budget"] is not second["budget"]
    assert first["remaining_at_start"] == second["remaining_at_start"] == PARAMS_LIMIT
    assert first["budget"].limit == second["budget"].limit == PARAMS_LIMIT


def test_step14d5_the_progress_follows_the_running_scan(monkeypatch, db_path):
    """E2: die Quelle zeigt auf das Budget des **laufenden** Laufs, nie auf ein altes.

    Gefragt wird mitten im Lauf: danach ist jede Auskunft ueber "den laufenden Scan" leer, und
    der Halter fragt die Quelle ohnehin nur waehrend eines Laufs (D6).
    """
    seen = []
    work = None
    run = _Run(spend=FIRST_USED, watch=lambda: seen.append(work.progress()))
    monkeypatch.setattr(cli.pipeline, "run_scan", run)
    work = _work_of(db_path)
    work()
    run.spend = SECOND_USED
    work()
    assert [(entry.used, entry.limit) for entry in seen] == [
        (FIRST_USED, PARAMS_LIMIT),
        (SECOND_USED, PARAMS_LIMIT),
    ]


def test_step14d5_progress_is_the_record_the_holder_shows(monkeypatch, db_path):
    """E2: die Quelle liefert genau das, was `runner.ScanStatus.progress` traegt (14d1/14d2)."""
    seen = []
    work = None
    run = _Run(spend=FIRST_USED, watch=lambda: seen.append(work.progress()))
    monkeypatch.setattr(cli.pipeline, "run_scan", run)
    work = _work_of(db_path)
    work()
    assert type(seen[0]) is runner.ScanProgress


def test_step14d5_without_a_running_scan_there_is_no_progress(monkeypatch, db_path):
    """E2/D6: vor dem ersten Lauf ist der Fortschritt unbekannt - nie eine geratene 0."""
    monkeypatch.setattr(cli.pipeline, "run_scan", _Run())
    assert _work_of(db_path).progress() is None


def test_step14d5_between_two_runs_there_is_no_progress(monkeypatch, db_path):
    """E2: zwischen zwei Laeufen laeuft keiner - die Quelle haelt kein altes Budget fest.

    `test_step14d5_without_a_running_scan_there_is_no_progress` deckt nur die Zeit **vor** dem
    ersten Lauf ab. Bleibt das Budget am Ende eines Laufs stehen, zeigt die Quelle in der
    Spanne bis zum naechsten Lauf auf den **vorigen** - genau das Gegenteil von E2. Dass es
    ohne diesen Test nicht auffiele, laege allein daran, dass `runner` den Fortschritt nur bei
    `SCAN_RUNNING` abfragt; die Richtigkeit dieser Quelle haengt nicht an einem anderen Modul.
    Der Blick **waehrend** des Laufs steht mit dabei, damit ein "immer `None`" den Test nicht
    bestuende.
    """
    seen = []
    work = None
    run = _Run(spend=FIRST_USED, watch=lambda: seen.append(work.progress()))
    monkeypatch.setattr(cli.pipeline, "run_scan", run)
    work = _work_of(db_path)
    assert work.progress() is None
    work()
    assert work.progress() is None
    run.spend = SECOND_USED
    work()
    assert work.progress() is None
    assert [(entry.used, entry.limit) for entry in seen] == [
        (FIRST_USED, PARAMS_LIMIT),
        (SECOND_USED, PARAMS_LIMIT),
    ]


# --- E3/E6: speichern nach jedem fertigen Lauf, laden beim Start --------------------------------

def test_step14d5_a_finished_run_is_stored_and_comes_back_exactly(monkeypatch, db_path):
    """E6: ein von `viewmodel.build` wirklich gebautes Modell durch Speichern und Laden.

    Das ist der Rundlauf, den 14d4 nicht leisten konnte: dort standen handgebaute `ScanView`s,
    hier steht das Modell, das der Lauf selbst gebaut hat.
    """
    monkeypatch.setattr(cli.pipeline, "run_scan", _Run(used=FIRST_USED))
    view = _work_of(db_path)()
    assert type(view) is viewmodel.ScanView
    loaded = _stored(db_path)
    assert type(loaded) is viewmodel.ScanView
    assert loaded == view
    assert loaded.requests_used == FIRST_USED


def test_step14d5_the_second_run_replaces_the_first(monkeypatch, db_path):
    """E3: gespeichert wird nach **jedem** fertigen Lauf - der letzte Stand ist der letzte Lauf."""
    run = _Run(used=FIRST_USED)
    monkeypatch.setattr(cli.pipeline, "run_scan", run)
    work = _work_of(db_path)
    work()
    run.used = SECOND_USED
    second = work()
    assert _stored(db_path) == second
    assert _stored(db_path).requests_used == SECOND_USED


def test_step14d5_a_failed_save_does_not_lose_the_run(monkeypatch, db_path):
    """E3: das Ergebnis liegt im Halter und ist gut - nur seine Ablage misslang.

    Der Fehlschlag geht laut nach stderr (wie 14d2/14d3/14d4) und verwirft nichts; ein
    Ausnahmefall beim Speichern darf den fertigen Lauf nicht nachtraeglich zu einem
    gescheiterten machen.
    """
    def _broken(conn, view):
        raise sqlite3.OperationalError("Platte voll")

    monkeypatch.setattr(cli.pipeline, "run_scan", _Run())
    monkeypatch.setattr(cli.scanstore, "save", _broken)
    err = io.StringIO()
    view = _work_of(db_path, err)()
    assert type(view) is viewmodel.ScanView
    assert "Platte voll" in err.getvalue()


def test_step14d5_a_failed_run_stores_nothing(monkeypatch, db_path):
    """E3: ein gescheiterter Lauf speichert nichts - ein halber Stand ist schlimmer als keiner."""
    monkeypatch.setattr(cli.pipeline, "run_scan", _Run(error=RuntimeError("Steam schweigt")))
    work = _work_of(db_path)
    with pytest.raises(RuntimeError):
        work()
    assert _stored(db_path) is None


def test_step14d5_a_failed_run_does_not_even_call_save(monkeypatch, db_path):
    """E3: nach einem gescheiterten Lauf wird `scanstore.save` gar nicht erst gerufen.

    `test_step14d5_a_failed_run_stores_nothing` prueft die Wirkung: in der Datei steht nichts.
    Den Ruf selbst faengt er nicht - `ScanWork._store` fangt `Exception` breit, ein Ruf nach
    einem gescheiterten Lauf koennte also still misslingen und die Suite bliebe gruen. Der
    Spion fordert `calls == []`; der Lauf davor zeigt, dass er ueberhaupt etwas sieht.
    """
    calls = []

    def _save(conn, view):
        calls.append(view)

    monkeypatch.setattr(cli.scanstore, "save", _save)
    run = _Run()
    monkeypatch.setattr(cli.pipeline, "run_scan", run)
    work = _work_of(db_path)
    work()
    assert len(calls) == 1
    calls.clear()
    run.error = RuntimeError("Steam schweigt")
    with pytest.raises(RuntimeError):
        work()
    assert calls == []


def test_step14d5_the_work_uses_the_clock_of_the_command(monkeypatch, db_path):
    """E3: jeder Lauf hat genau einen Zeitpunkt, und der kommt von der Uhr des Befehls."""
    run = _Run()
    monkeypatch.setattr(cli.pipeline, "run_scan", run)
    _work_of(db_path)()
    assert run.calls[0]["now"] == NOW


# --- E8: der geladene Stand ist beim Start sichtbar ---------------------------------------------

def test_step14d5_the_server_starts_with_the_last_scan_in_sight(monkeypatch, db_path):
    """E8/Gate: "laedt den letzten Scan beim Start" - ohne dass ein Lauf stattfand."""
    monkeypatch.setattr(cli.pipeline, "run_scan", _Run(used=SECOND_USED))
    view = _work_of(db_path)()
    served = _Served()
    monkeypatch.setattr(cli.webapp, "serve", served)
    assert _main(["serve", *_scan_argv(db_path)])[0] == cli.EXIT_OK
    status = webapp.scan_status(served.state)
    assert status.state == runner.SCAN_DONE
    assert status.view == view
    assert status.can_start is True
    assert status.progress is None
    assert status.error is None


def test_step14d5_without_a_stored_scan_the_server_starts_empty(monkeypatch, db_path):
    """E8: ohne Stand ist der Anfangszustand "nichts gelaufen" - kein Fehler, kein Ersatz."""
    served = _Served()
    monkeypatch.setattr(cli.webapp, "serve", served)
    assert _main(["serve", *_scan_argv(db_path)])[0] == cli.EXIT_OK
    status = webapp.scan_status(served.state)
    assert status.state == runner.SCAN_IDLE
    assert status.view is None
    assert status.can_start is True


def test_step14d5_the_holder_is_what_the_server_gets(monkeypatch, db_path):
    """E8/14d2 Festlegung E: mit Halter sagt allein der Halter, was zu sehen ist."""
    served = _Served()
    monkeypatch.setattr(cli.webapp, "serve", served)
    assert _main(["serve", *_scan_argv(db_path)])[0] == cli.EXIT_OK
    state = served.state
    assert isinstance(state, webapp.AppState)
    assert isinstance(state.runner, runner.ScanRunner)
    assert state.view is None
    assert state.now() == NOW


def test_step14d5_restore_only_works_before_the_first_run():
    """E8: `restore` wirkt nur aus "nichts gelaufen" heraus (D2: kein Weg zurueck; D4).

    Ein geladener Stand darf ein Ergebnis, das dieser Prozess selbst erarbeitet hat, nie
    ersetzen - er ist per Definition aelter.
    """
    holder = runner.ScanRunner(lambda: "neu", starter=lambda job: job())
    assert holder.restore("alt") is True
    assert holder.snapshot().state == runner.SCAN_DONE
    assert holder.snapshot().view == "alt"
    assert holder.start() is True
    assert holder.snapshot().view == "neu"
    assert holder.restore("alt") is False
    assert holder.snapshot().view == "neu"


def test_step14d5_the_command_starts_no_scan_by_itself(monkeypatch, db_path):
    """E7/Nutzerfluss: der Server startet nichts von selbst - einen Scan loest `POST /scan` aus."""
    run = _Run()
    monkeypatch.setattr(cli.pipeline, "run_scan", run)
    served = _Served()
    monkeypatch.setattr(cli.webapp, "serve", served)
    assert _main(["serve", *_scan_argv(db_path)])[0] == cli.EXIT_OK
    assert run.calls == []
    assert webapp.scan_status(served.state).state != runner.SCAN_RUNNING


def test_step14d5_an_unreadable_snapshot_stops_the_server_before_it_starts(
    monkeypatch, tmp_path, db_path
):
    """Festlegung K aus 13b gilt auch hier: ein unlesbarer Pfad ist Exit 2, kein Server."""
    served = _Served()
    monkeypatch.setattr(cli.webapp, "serve", served)
    missing = tmp_path / "fehlt.json"
    argv = ["serve", "--schema", str(missing), "--db", db_path, "--collection", COLLECTION]
    code, _out, err = _main(argv)
    assert code == cli.EXIT_USER_ERROR
    assert str(missing) in err
    assert served.calls == []


# --- E4: Faeden und die Datenbank ---------------------------------------------------------------

class _Connections:
    """Merkt sich, welche Verbindungen aufgemacht wurden (E4)."""

    def __init__(self, monkeypatch):
        self.opened = []
        original = db.connect

        def _connect(path=":memory:"):
            conn = original(path)
            self.opened.append(conn)
            return conn

        monkeypatch.setattr(db, "connect", _connect)

    @staticmethod
    def closed(conn):
        """Eine geschlossene Verbindung antwortet mit `ProgrammingError` - nicht mit Daten."""
        try:
            conn.execute("SELECT 1")
        except sqlite3.ProgrammingError:
            return True
        return False


def test_step14d5_every_run_opens_and_closes_its_own_connection(monkeypatch, db_path):
    """E4: der Scanfaden bekommt keine fremde Verbindung gereicht, er oeffnet seine eigene.

    `sqlite3` prueft die Fadenzugehoerigkeit (`check_same_thread`), und `db.connect` schaltet
    das nicht ab: eine Verbindung, die der Startfaden geoeffnet hat, waere im Scanfaden ein
    `ProgrammingError`. Also gehoert jede Verbindung dem Faden, der sie oeffnet - und sie wird
    geschlossen, bevor der Lauf endet.
    """
    monkeypatch.setattr(cli.pipeline, "run_scan", _Run())
    connections = _Connections(monkeypatch)
    work = _work_of(db_path)
    assert connections.opened == []
    work()
    work()
    assert len(connections.opened) == 2
    first, second = connections.opened
    assert first is not second
    assert connections.closed(first)
    assert connections.closed(second)


def test_step14d5_no_connection_crosses_from_the_start_into_a_run(monkeypatch, db_path):
    """E4: die Verbindung des Starts (Laden) ist geschlossen, bevor der Server laeuft."""
    monkeypatch.setattr(cli.pipeline, "run_scan", _Run())
    served = _Served()
    monkeypatch.setattr(cli.webapp, "serve", served)
    connections = _Connections(monkeypatch)
    assert _main(["serve", *_scan_argv(db_path)])[0] == cli.EXIT_OK
    assert len(connections.opened) == 1
    assert connections.closed(connections.opened[0])


def test_step14d5_answering_a_request_needs_no_database(monkeypatch, db_path):
    """E4: der Anfragefaden rendert ein fertiges Modell - er fasst keine Verbindung an.

    Geprueft mit einer sabotierten `db.connect`: jede Seite der Oberflaeche muss trotzdem
    antworten. Sonst haenge an jeder Anfrage eine Verbindung, die einem anderen Faden gehoert.
    """
    monkeypatch.setattr(cli.pipeline, "run_scan", _Run())
    _work_of(db_path)()
    served = _Served()
    monkeypatch.setattr(cli.webapp, "serve", served)
    assert _main(["serve", *_scan_argv(db_path)])[0] == cli.EXIT_OK
    state = served.state

    def _forbidden(*args, **kwargs):
        raise AssertionError("eine Anfrage oeffnet keine Datenbank (E4)")

    monkeypatch.setattr(db, "connect", _forbidden)
    monkeypatch.setattr(sqlite3, "connect", _forbidden)
    for path in (
        webapp.OVERVIEW_PATH,
        webapp.CANDIDATES_PATH,
        webapp.detail_path(1),
        webapp.STYLESHEET_PATH,
    ):
        response = webapp.route(path, {}, state)
        assert response.status == webapp.STATUS_OK, path
        assert response.body


def test_step14d5_the_request_side_does_not_import_the_database():
    """E4: `webapp` und `tradeup.web.*` kennen `db` nicht - darum kann dort keine aufgehen."""
    webapp_file = Path(inspect.getfile(webapp))
    for path in [webapp_file, *sorted(webapp_file.parent.joinpath("web").glob("*.py"))]:
        imported = set()
        for node in ast.walk(ast.parse(path.read_text(encoding="utf-8"))):
            if isinstance(node, ast.Import):
                imported.update(alias.name for alias in node.names)
            elif isinstance(node, ast.ImportFrom):
                imported.add(node.module or "")
                imported.update(f"{node.module or ''}.{alias.name}" for alias in node.names)
        forbidden = {"db", "sqlite3", "scanstore"}
        assert not any(part.split(".")[-1] in forbidden for part in imported), path


# --- E9: `serve` besteht auf einer Datei --------------------------------------------------------

def test_step14d5_serve_refuses_a_database_in_memory(monkeypatch):
    """E9: ein Server, dessen Zweck das Ueberdauern ist, laeuft nicht im Arbeitsspeicher.

    Geprueft werden beide Wege zur Vorbelegung: ausdruecklich `--db :memory:` und gar kein
    `--db`. Beide enden vor dem Server - ein Lauf, den niemand wiederfindet, ist schlimmer als
    eine Nachfrage.
    """
    served = _Served()
    monkeypatch.setattr(cli.webapp, "serve", served)
    monkeypatch.setattr(cli.pipeline, "run_scan", _Run())
    bare = ["serve", "--schema", str(SNAPSHOT), "--collection", COLLECTION]
    for argv in ([*bare, "--db", cli.MEMORY_DB], bare):
        code, out, err = _main(argv)
        assert code == cli.EXIT_USER_ERROR, argv
        assert out == ""
        assert err.strip() == cli.MEMORY_DB_REFUSED
    assert served.calls == []


def test_step14d5_the_refusal_of_the_memory_database_says_why():
    """E9: die Meldung nennt den Grund - kein Ueberdauern, kein Cache -, nicht nur "geht nicht"."""
    assert cli.MEMORY_DB in cli.MEMORY_DB_REFUSED
    assert "Cache" in cli.MEMORY_DB_REFUSED
    assert "Ueberdauern" in cli.MEMORY_DB_REFUSED
