import csv
import json
import math
import os
from dataclasses import dataclass

import matplotlib.pyplot as plt
import numpy as np
import pandas as pd


def _jest_liczba(wartosc):
    """Sprawdza, czy wartość jest skończoną liczbą (nie bool)."""
    return (
        isinstance(wartosc, (int, float))
        and not isinstance(wartosc, bool)
        and math.isfinite(wartosc)
    )


def _parsuj_float(tekst, plik, linia, kolumna):
    try:
        val = float(tekst)
    except ValueError:
        raise ValueError(f"{plik}, linia {linia}, kolumna '{kolumna}': oczekiwano liczby, otrzymano '{tekst}'")
    if not math.isfinite(val):
        raise ValueError(f"{plik}, linia {linia}, kolumna '{kolumna}': wartość musi być skończona ('{tekst}')")
    return val


def _parsuj_dodatni_int(tekst, plik, linia, kolumna):
    try:
        val = int(tekst)
    except ValueError:
        raise ValueError(f"{plik}, linia {linia}, kolumna '{kolumna}': oczekiwano liczby całkowitej, otrzymano '{tekst}'")
    if val <= 0 or str(val) != tekst.lstrip("+"):
        if val <= 0:
            raise ValueError(f"{plik}, linia {linia}, kolumna '{kolumna}': identyfikator musi być dodatni ({val})")
    return val


def _wczytaj_json(sciezka):
    try:
        with open(sciezka, encoding="utf-8") as f:
            return json.load(f)
    except FileNotFoundError:
        raise ValueError(f"Brak pliku {sciezka}")
    except json.JSONDecodeError as e:
        raise ValueError(f"{sciezka}, linia {e.lineno}, kolumna {e.colno}: niepoprawny JSON ({e.msg})")


def _wczytaj_csv_naglowek(sciezka, wymagane_kolumny):
    """Otwiera CSV i waliduje nagłówek; zwraca (otwarty_plik, reader, naglowek)."""
    try:
        f = open(sciezka, newline="", encoding="utf-8")
    except FileNotFoundError:
        raise ValueError(f"Brak pliku {sciezka}")

    czytnik = csv.reader(f)
    naglowek = next(czytnik, None)
    if naglowek is None:
        f.close()
        raise ValueError(f"{sciezka}, linia 1: plik jest pusty")

    naglowek = [k.strip() for k in naglowek]
    widziane = set()
    for nr_kol, kol in enumerate(naglowek, start=1):
        if kol not in wymagane_kolumny:
            f.close()
            raise ValueError(f"{sciezka}, linia 1, kolumna {nr_kol}: nieznana kolumna '{kol}'")
        if kol in widziane:
            f.close()
            raise ValueError(f"{sciezka}, linia 1, kolumna {nr_kol}: powtórzona kolumna '{kol}'")
        widziane.add(kol)

    brakujace = sorted(wymagane_kolumny - widziane)
    if brakujace:
        f.close()
        raise ValueError(f"{sciezka}, linia 1: brakuje kolumny '{brakujace[0]}'")

    return f, czytnik, naglowek


class Opis:
    """Opis zestawu danych z pliku opis.json."""

    DOZWOLONE_POLA = {"meta", "state", "unit", "min_value", "action_level", "floor_levels"}
    WYMAGANE_POLA = {"state", "unit", "min_value", "action_level", "floor_levels"}

    def __init__(self, sciezka):
        self.sciezka = sciezka
        dane = _wczytaj_json(sciezka)
        if not isinstance(dane, dict):
            raise ValueError(f"{sciezka} ($): korzeń dokumentu JSON musi być obiektem")

        for pole in dane:
            if pole not in self.DOZWOLONE_POLA:
                raise ValueError(f"{sciezka} ($.{pole}): nieznane pole '{pole}'")
        for pole in sorted(self.WYMAGANE_POLA):
            if pole not in dane:
                raise ValueError(f"{sciezka} ($.{pole}): brakujące pole '{pole}'")

        state = dane["state"]
        if not isinstance(state, dict):
            raise ValueError(f"{sciezka} ($.state): pole 'state' musi być obiektem")
        for pole in state:
            if pole not in {"code", "name", "fips"}:
                raise ValueError(f"{sciezka} ($.state.{pole}): nieznane pole '{pole}'")
        for pole in ("code", "name", "fips"):
            if pole not in state:
                raise ValueError(f"{sciezka} ($.state.{pole}): brakujące pole '{pole}'")
            if not isinstance(state[pole], str) or not state[pole].strip():
                raise ValueError(f"{sciezka} ($.state.{pole}): oczekiwano niepustego napisu")
        if not (len(state["fips"]) == 2 and state["fips"].isdigit()):
            raise ValueError(f"{sciezka} ($.state.fips): kod FIPS musi składać się z 2 cyfr")

        if not isinstance(dane["unit"], str) or not dane["unit"].strip():
            raise ValueError(f"{sciezka} ($.unit): oczekiwano niepustego napisu")

        for pole in ("min_value", "action_level"):
            if not _jest_liczba(dane[pole]) or dane[pole] <= 0:
                raise ValueError(f"{sciezka} ($.{pole}): oczekiwano dodatniej liczby")

        poziomy = dane["floor_levels"]
        if not isinstance(poziomy, list) or len(poziomy) < 2:
            raise ValueError(f"{sciezka} ($.floor_levels): wymagane co najmniej dwa poziomy")
        widziane = set()
        for i, p in enumerate(poziomy):
            if not isinstance(p, str) or not p.strip():
                raise ValueError(f"{sciezka} ($.floor_levels[{i}]): poziom musi być niepustym napisem")
            if p in widziane:
                raise ValueError(f"{sciezka} ($.floor_levels[{i}]): powtórzony poziom '{p}'")
            widziane.add(p)

        self.meta = dane.get("meta", {})
        self.state = dict(state)
        self.unit = dane["unit"]
        self.min_value = float(dane["min_value"])
        self.action_level = float(dane["action_level"])
        self.floor_levels = list(poziomy)


@dataclass(frozen=True)
class Hrabstwo:
    """Pojedyncze hrabstwo z pliku hrabstwa.csv."""
    county: str
    name: str
    lon: float
    lat: float
    area: float
    uranium: float


class Hrabstwa:
    """Wszystkie hrabstwa stanu w kolejności z hrabstwa.csv."""

    WYMAGANE_KOLUMNY = {"county", "name", "lon", "lat", "area", "uranium"}

    def __init__(self, sciezka, opis):
        self.sciezka = sciezka
        f, czytnik, naglowek = _wczytaj_csv_naglowek(sciezka, self.WYMAGANE_KOLUMNY)
        lista = []
        indeks = {}
        try:
            for wiersz in czytnik:
                nr = czytnik.line_num
                if len(wiersz) != len(naglowek):
                    raise ValueError(f"{sciezka}, linia {nr}: zła liczba pól ({len(wiersz)} zamiast {len(naglowek)})")
                pola = {}
                for kol, val in zip(naglowek, wiersz):
                    val = val.strip()
                    if val == "":
                        raise ValueError(f"{sciezka}, linia {nr}, kolumna '{kol}': brak wartości")
                    pola[kol] = val

                kod = pola["county"]
                if not (len(kod) == 5 and kod.isdigit() and kod.startswith(opis.state["fips"])):
                    raise ValueError(
                        f"{sciezka}, linia {nr}, kolumna 'county': kod '{kod}' nie należy do stanu FIPS {opis.state['fips']}"
                    )
                if kod in indeks:
                    raise ValueError(f"{sciezka}, linia {nr}, kolumna 'county': powtórzone hrabstwo '{kod}'")

                lon = _parsuj_float(pola["lon"], sciezka, nr, "lon")
                lat = _parsuj_float(pola["lat"], sciezka, nr, "lat")
                area = _parsuj_float(pola["area"], sciezka, nr, "area")
                uranium = _parsuj_float(pola["uranium"], sciezka, nr, "uranium")
                if area <= 0:
                    raise ValueError(f"{sciezka}, linia {nr}, kolumna 'area': powierzchnia musi być dodatnia ({area})")
                if uranium <= 0:
                    raise ValueError(f"{sciezka}, linia {nr}, kolumna 'uranium': stężenie uranu musi być dodatnie ({uranium})")

                indeks[kod] = len(lista)
                lista.append(Hrabstwo(kod, pola["name"], lon, lat, area, uranium))
        finally:
            f.close()

        if not lista:
            raise ValueError(f"{sciezka}: brak wierszy z hrabstwami")

        self.lista = lista
        self.indeks = indeks
        self.kody = [h.county for h in lista]
        self.u = np.log(np.array([h.uranium for h in lista], dtype=float))
        self.tabela = pd.DataFrame([h.__dict__ for h in lista])


@dataclass(frozen=True)
class Pomiar:
    """Pojedynczy pomiar stężenia radonu w domu."""
    id: int
    county: str
    floor: str
    radon: float


class Pomiary:
    """Pomiary z pliku dane.csv lub test.csv."""

    WYMAGANE_KOLUMNY = {"id", "county", "floor", "radon"}

    def __init__(self, sciezka, opis, hrabstwa, uzyte_id=None):
        self.sciezka = sciezka
        if uzyte_id is None:
            uzyte_id = set()

        f, czytnik, naglowek = _wczytaj_csv_naglowek(sciezka, self.WYMAGANE_KOLUMNY)
        lista = []
        try:
            for wiersz in czytnik:
                nr = czytnik.line_num
                if len(wiersz) != len(naglowek):
                    raise ValueError(f"{sciezka}, linia {nr}: zła liczba pól ({len(wiersz)} zamiast {len(naglowek)})")
                pola = {}
                for kol, val in zip(naglowek, wiersz):
                    val = val.strip()
                    if val == "":
                        raise ValueError(f"{sciezka}, linia {nr}, kolumna '{kol}': brak wartości")
                    pola[kol] = val

                id_domu = _parsuj_dodatni_int(pola["id"], sciezka, nr, "id")
                if id_domu in uzyte_id:
                    raise ValueError(f"{sciezka}, linia {nr}, kolumna 'id': powtórzony identyfikator domu {id_domu}")
                uzyte_id.add(id_domu)

                kod = pola["county"]
                if kod not in hrabstwa.indeks:
                    raise ValueError(f"{sciezka}, linia {nr}, kolumna 'county': nieznane hrabstwo '{kod}'")

                pietro = pola["floor"]
                if pietro not in opis.floor_levels:
                    raise ValueError(f"{sciezka}, linia {nr}, kolumna 'floor': nieznany poziom piętra '{pietro}'")

                radon = _parsuj_float(pola["radon"], sciezka, nr, "radon")
                if radon < 0:
                    raise ValueError(f"{sciezka}, linia {nr}, kolumna 'radon': ujemne stężenie ({radon})")

                lista.append(Pomiar(id_domu, kod, pietro, radon))
        finally:
            f.close()

        self.lista = lista
        self.tabela = pd.DataFrame([p.__dict__ for p in lista])
        self.y = np.log(np.maximum(self.tabela["radon"].to_numpy(float), opis.min_value))
        self.floor_idx = (self.tabela["floor"] == opis.floor_levels[1]).to_numpy(int)
        self.county_idx = np.array([hrabstwa.indeks[c] for c in self.tabela["county"]], dtype=int)


def _wczytaj_sasiedztwo(sciezka, hrabstwa):
    """Wczytuje i waliduje plik sasiedztwo.csv."""
    f, czytnik, naglowek = _wczytaj_csv_naglowek(sciezka, {"county1", "county2"})
    pary = set()
    lista = []
    try:
        for wiersz in czytnik:
            nr = czytnik.line_num
            if len(wiersz) != len(naglowek):
                raise ValueError(f"{sciezka}, linia {nr}: zła liczba pól ({len(wiersz)} zamiast {len(naglowek)})")
            pola = {}
            for kol, val in zip(naglowek, wiersz):
                val = val.strip()
                if val == "":
                    raise ValueError(f"{sciezka}, linia {nr}, kolumna '{kol}': brak wartości")
                pola[kol] = val

            c1, c2 = pola["county1"], pola["county2"]
            if c1 not in hrabstwa.indeks:
                raise ValueError(f"{sciezka}, linia {nr}, kolumna 'county1': nieznane hrabstwo '{c1}'")
            if c2 not in hrabstwa.indeks:
                raise ValueError(f"{sciezka}, linia {nr}, kolumna 'county2': nieznane hrabstwo '{c2}'")
            if c1 == c2:
                raise ValueError(f"{sciezka}, linia {nr}: hrabstwo '{c1}' sąsiaduje z samym sobą")

            klucz = (min(c1, c2), max(c1, c2))
            if klucz in pary:
                raise ValueError(f"{sciezka}, linia {nr}: powtórzona para sąsiadów ({c1}, {c2})")
            pary.add(klucz)
            lista.append((c1, c2))
    finally:
        f.close()
    return lista


def _waliduj_granice(sciezka, hrabstwa):
    """Wczytuje i waliduje plik granice.geojson."""
    dane = _wczytaj_json(sciezka)
    if not isinstance(dane, dict) or dane.get("type") != "FeatureCollection":
        raise ValueError(f"{sciezka} ($.type): oczekiwano FeatureCollection")
    features = dane.get("features")
    if not isinstance(features, list):
        raise ValueError(f"{sciezka} ($.features): oczekiwano listy obiektów")

    kody_w_geojson = set()
    for i, feat in enumerate(features):
        if not isinstance(feat, dict):
            raise ValueError(f"{sciezka} ($.features[{i}]): obiekt nie jest słownikiem")
        fid = feat.get("id")
        if fid is None or not isinstance(fid, str) or not fid.strip():
            raise ValueError(f"{sciezka} ($.features[{i}].id): brak poprawnego identyfikatora hrabstwa")
        geom = feat.get("geometry")
        if not isinstance(geom, dict) or geom.get("type") not in ("Polygon", "MultiPolygon"):
            raise ValueError(f"{sciezka} ($.features[{i}].geometry): wymagana geometria Polygon lub MultiPolygon")
        coords = geom.get("coordinates")
        if not isinstance(coords, list) or not coords:
            raise ValueError(f"{sciezka} ($.features[{i}].geometry.coordinates): brak współrzędnych")
        kody_w_geojson.add(fid)

    brakujace = [c for c in hrabstwa.kody if c not in kody_w_geojson]
    if brakujace:
        raise ValueError(f"{sciezka} ($.features): brak granic dla hrabstwa '{brakujace[0]}'")
    return kody_w_geojson


class ZestawDanych:
    """Kompletny, zwalidowany zestaw danych z katalogu."""

    def __init__(self, katalog):
        self.katalog = katalog
        self.opis = Opis(os.path.join(katalog, "opis.json"))
        self.hrabstwa = Hrabstwa(os.path.join(katalog, "hrabstwa.csv"), self.opis)
        uzyte_id = set()
        self.dane = Pomiary(os.path.join(katalog, "dane.csv"), self.opis, self.hrabstwa, uzyte_id)
        self.test = Pomiary(os.path.join(katalog, "test.csv"), self.opis, self.hrabstwa, uzyte_id)
        self.sasiedztwo = _wczytaj_sasiedztwo(os.path.join(katalog, "sasiedztwo.csv"), self.hrabstwa)
        self.granice_kody = _waliduj_granice(os.path.join(katalog, "granice.geojson"), self.hrabstwa)


def statystyki_danych(zestaw):
    """Oblicza statystyki opisowe wymagane w Zadaniu 1."""
    df_tr = zestaw.dane.tabela
    df_te = zestaw.test.tabela
    kody_wszystkie = set(zestaw.hrabstwa.kody)
    kody_tr = set(df_tr["county"])
    kody_te = set(df_te["county"])
    kody_tylko_test = kody_te - kody_tr
    kody_bez_pomiarow = kody_wszystkie - kody_tr - kody_te

    licznosci = df_tr.groupby("county").size()
    poziom_piwnica, poziom_parter = zestaw.opis.floor_levels[0], zestaw.opis.floor_levels[1]
    prog = zestaw.opis.action_level

    df_tr_z_y = df_tr.assign(y=zestaw.dane.y)
    stat_pietra = {}
    for poziom in (poziom_piwnica, poziom_parter):
        podzbior = df_tr_z_y[df_tr_z_y["floor"] == poziom]
        stat_pietra[poziom] = {
            "n": int(len(podzbior)),
            "srednia_geom": float(np.exp(podzbior["y"].mean())),
            "odsetek_powyzej_4": float((podzbior["radon"] >= prog).mean() * 100.0),
        }

    hrab_stat = (
        df_tr_z_y.groupby("county")["y"]
        .agg(n="count", y_srednia="mean")
        .reset_index()
        .merge(zestaw.hrabstwa.tabela[["county", "name"]], on="county", how="left")
        .sort_values("y_srednia")
    )

    return {
        "zestaw": zestaw.opis.meta.get("set", os.path.basename(os.path.normpath(zestaw.katalog))),
        "stan": zestaw.opis.state,
        "domy_uczace": int(len(df_tr)),
        "domy_testowe": int(len(df_te)),
        "domy_testowe_nowe_hrabstwa": int((~df_te["county"].isin(kody_tr)).sum()),
        "hrabstwa_w_stanie": int(len(kody_wszystkie)),
        "hrabstwa_uczace": int(len(kody_tr)),
        "hrabstwa_tylko_test": int(len(kody_tylko_test)),
        "hrabstwa_bez_pomiarow": int(len(kody_bez_pomiarow)),
        "kody_tylko_test": sorted(kody_tylko_test),
        "kody_bez_pomiarow": sorted(kody_bez_pomiarow),
        "nj_min": int(licznosci.min()),
        "nj_mediana": float(licznosci.median()),
        "nj_maks": int(licznosci.max()),
        "nj_1_dom": int((licznosci == 1).sum()),
        "nj_do_3_domow": int((licznosci <= 3).sum()),
        "odsetek_piwnica": float((df_tr["floor"] == poziom_piwnica).mean() * 100.0),
        "pietra": stat_pietra,
        "srednia_y_stan": float(zestaw.dane.y.mean()),
        "najwyzsze_y": hrab_stat.tail(5).iloc[::-1].to_dict(orient="records"),
        "najnizsze_y": hrab_stat.head(5).to_dict(orient="records"),
        "hrabstwa_stat": hrab_stat,
    }


def wykresy_danych(zestaw, statystyki, katalog_wykresow):
    """Rysuje histogram y oraz średnie y_j względem liczby domów n_j (Zadanie 1)."""
    os.makedirs(katalog_wykresow, exist_ok=True)
    y = zestaw.dane.y
    df_hr = statystyki["hrabstwa_stat"]

    fig, axes = plt.subplots(1, 2, figsize=(12.5, 4.8))

    # Panel (a): histogram y z podziałem lub oznaczeniem progu EPA
    ax = axes[0]
    piwnica_mask = zestaw.dane.floor_idx == 0
    ax.hist(
        [y[piwnica_mask], y[~piwnica_mask]],
        bins=24,
        stacked=True,
        label=[zestaw.opis.floor_levels[0], zestaw.opis.floor_levels[1]],
        color=["#2b6cb0", "#ed8936"],
        edgecolor="white",
        alpha=0.9,
    )
    ax.axvline(np.log(zestaw.opis.action_level), color="#c53030", linestyle="--", linewidth=1.8, label=r"$\log(4)$ pCi/L (EPA)")
    ax.set_xlabel(r"$y = \log\max(R,\ 0.1)$")
    ax.set_ylabel("Liczba domów")
    ax.set_title("Rozkład logarytmu stężenia radonu (dane uczące)")
    ax.legend(frameon=True, fontsize=9)
    ax.grid(alpha=0.25)

    # Panel (b): średnie y_j w hrabstwach względem n_j (oś logarytmiczna)
    ax = axes[1]
    ax.scatter(df_hr["n"], df_hr["y_srednia"], s=36, color="#2b6cb0", alpha=0.82, edgecolors="white", linewidth=0.5)
    ax.axhline(statystyki["srednia_y_stan"], color="#4a5568", linestyle="--", linewidth=1.3, label=f"Średnia stanu ({statystyki['srednia_y_stan']:.2f})")
    ax.axhline(np.log(zestaw.opis.action_level), color="#c53030", linestyle=":", linewidth=1.5, label=r"$\log(4)$ pCi/L")
    ax.set_xscale("log")
    ax.set_xlabel(r"Liczba pomiarów w hrabstwie $n_j$ (skala log)")
    ax.set_ylabel(r"Średnia $\bar{y}_j$ w hrabstwie")
    ax.set_title(r"Średnie $\bar{y}_j$ w hrabstwach względem liczebności próby")
    ax.grid(alpha=0.25, which="both")

    # Podpisanie 3 najwyższych i 3 najniższych hrabstw z czytelnym rozmieszczeniem
    y_min, y_max = df_hr["y_srednia"].min(), df_hr["y_srednia"].max()
    ax.set_ylim(y_min - 0.22, y_max + 0.22)
    najnizsze = df_hr.head(3)
    najwyzsze = df_hr.tail(3)
    for k, (_, row) in enumerate(najnizsze.iterrows()):
        dy = -13 if k % 2 == 0 else 6
        ax.annotate(
            f"{row['name']} (n={int(row['n'])})",
            (row["n"], row["y_srednia"]),
            xytext=(5, dy),
            textcoords="offset points",
            fontsize=8,
            color="#1a202c",
        )
    for k, (_, row) in enumerate(najwyzsze.iterrows()):
        dy = -5 if k == 0 else (4 if k == 1 else 6)
        ax.annotate(
            f"{row['name']} (n={int(row['n'])})",
            (row["n"], row["y_srednia"]),
            xytext=(5, dy),
            textcoords="offset points",
            fontsize=8,
            color="#1a202c",
        )
    ax.legend(frameon=True, fontsize=9, loc="lower right")

    fig.tight_layout()
    sciezka = os.path.join(katalog_wykresow, "zad1_dane.png")
    fig.savefig(sciezka, dpi=180, bbox_inches="tight")
    plt.close(fig)
    return sciezka
