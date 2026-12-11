import json
from collections import Counter
from types import SimpleNamespace

import pytest

from wstegi import korekty
from wstegi.llm import BrakOdpowiedzi, Klient, Zapytanie
from wstegi.modele import OdpowiedzDuplikaty, OdpowiedzSceny, schemat
from wstegi.sceny import normalizuj
from wstegi.tekst import Rozdzial, podziel_tom, z_rzymskiej

TOM = """Bolesław Prus

Lalka

Tom I

I. Pierwszy

Akapit *jeden*.

— Drugi akapit.

II. Drugi rozdział

Trzeci akapit.

-----
Stopka licencyjna.
"""


def test_rzymskie():
    assert [z_rzymskiej(x) for x in ["I", "IV", "IX", "XIV", "XVIII", "XX"]] == [1, 4, 9, 14, 18, 20]


def test_podzial_tomu_usuwa_naglowek_stopke_i_kursywe():
    r = podziel_tom(TOM, "T1", "Tom I", r"^([IVXLC]+)\. (.+)$", r"^-----$")
    assert [x.id for x in r] == ["T1-01", "T1-02"]
    assert r[0].akapity == ["Akapit jeden.", "— Drugi akapit."]
    assert r[1].akapity == ["Trzeci akapit."]


def _rozdzial(n):
    return Rozdzial("T1-01", "T1", "Tom I", 1, "I", "Test", [f"akapit {i}" for i in range(1, n + 1)])


def _scena(od, do):
    return {"od_akapitu": od, "do_akapitu": do, "tytul": "t", "streszczenie": "s", "miejsce": "m",
            "powod_podzialu": "p", "konflikt": 1.4, "waznosc": 0.5, "nastroj": -2, "postacie": [],
            "najwazniejsza_dlaczego": "", "motywy": []}


def test_normalizacja_granic_scen():
    odp = OdpowiedzSceny.model_validate({"sceny": [_scena(5, 8), _scena(2, 3), _scena(12, 30)]})
    sceny, p = normalizuj(odp, _rozdzial(20))
    assert [(s.od_akapitu, s.do_akapitu) for s in sceny] == [(1, 4), (5, 11), (12, 20)]
    assert sceny[0].konflikt == 1 and sceny[0].nastroj == -1
    assert p.zmienione_granice == 3


def test_status_cytatu():
    rozdzial = "— Dochodzi dziewiąta… — odparł pan Ignacy. Potem wyszedł na ulicę."
    scena = korekty.normalizuj_tekst(rozdzial).lower()
    tri = korekty.trigramy_tekstu(scena)
    assert korekty.status_cytatu("„Dochodzi dziewiąta...”", scena, scena, tri) == "scena"
    assert korekty.status_cytatu("potem wyszedł na ulicę", scena, scena, tri) == "scena"
    assert korekty.status_cytatu("", scena, scena, tri) == "pusty"
    assert korekty.status_cytatu("Dochodzi dziewiąta — odparł pan Rzecki", scena, scena, tri) == "zmieniony"
    assert korekty.status_cytatu("Kocham ją nad życie", scena, scena, tri) == "zmyslony"


def test_mapa_duplikatow_uzupelnia_pominiete():
    odp = OdpowiedzDuplikaty.model_validate({"grupy": [
        {"nazwa": "Ignacy Rzecki", "warianty": ["pan Ignacy", "Rzecki", "nie było mnie"]},
        {"nazwa": "Rzecki 2", "warianty": ["Rzecki"]},
    ]})
    mapa, slad = korekty.mapa_z_grup(odp, Counter({"pan Ignacy": 3, "Rzecki": 2, "Wokulski": 9}))
    assert mapa == {"pan Ignacy": "Ignacy Rzecki", "Rzecki": "Ignacy Rzecki", "Wokulski": "Wokulski"}
    assert slad == {"wariant spoza wejścia": 1, "wariant w dwóch grupach": 1, "nazwa pominięta przez model": 1}


def test_schemat_bez_ref_i_z_zakazem_dodatkowych_pol():
    s = json.dumps(schemat(OdpowiedzSceny))
    assert "$ref" not in s and "title" not in s
    assert schemat(OdpowiedzSceny)["additionalProperties"] is False


def test_tryb_pliki(tmp_path):
    kl = Klient(tmp_path, "pliki", "m", "m")
    z = Zapytanie("duplikaty-test", "system", "treść", OdpowiedzDuplikaty)
    with pytest.raises(BrakOdpowiedzi) as e:
        kl.jedno(z)
    assert e.value.ids == ["duplikaty-test"]
    assert "## Schemat odpowiedzi" in (tmp_path / "zapytania" / "duplikaty-test.txt").read_text("utf-8")
    (tmp_path / "odpowiedzi" / "duplikaty-test.json").write_text('{"grupy": []}', "utf-8")
    assert kl.jedno(z).grupy == []


class _Strumien:
    def __init__(self, odp, wywolania, **kw):
        self.odp = odp
        wywolania.append(kw)

    def __enter__(self):
        return self

    def __exit__(self, *a):
        return False

    def get_final_message(self):
        return self.odp


def test_tryb_api_z_atrapa_sdk(tmp_path):
    wywolania = []
    odp = SimpleNamespace(
        stop_reason="end_turn", model="claude-opus-5-5",
        content=[SimpleNamespace(type="thinking"), SimpleNamespace(type="text", text='{"grupy": []}')],
        usage=SimpleNamespace(input_tokens=10, output_tokens=5),
    )
    kl = Klient(tmp_path, "api", "claude-opus-5-5", "claude-opus-5-5")
    kl._api = SimpleNamespace(beta=SimpleNamespace(messages=SimpleNamespace(
        stream=lambda **kw: _Strumien(odp, wywolania, **kw))))
    wynik = kl.jedno(Zapytanie("duplikaty-api", "system", "treść", OdpowiedzDuplikaty, korekta=True))
    assert wynik.grupy == []
    kw = wywolania[0]
    assert kw["output_config"]["format"]["type"] == "json_schema"
    assert kw["fallbacks"] == "default" and kw["betas"] == ["server-side-fallback-2026-07-01"]
    # odpowiedź zapisana: drugie wywołanie nie pyta API
    kl.jedno(Zapytanie("duplikaty-api", "system", "treść", OdpowiedzDuplikaty))
    assert len(wywolania) == 1
    assert json.loads((tmp_path / "zuzycie.jsonl").read_text("utf-8"))["wejscie"] == 10
