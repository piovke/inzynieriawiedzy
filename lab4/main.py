import os

os.environ.setdefault("PYTENSOR_FLAGS", "cxx=")
os.environ.setdefault("OMP_NUM_THREADS", "1")

import json
import sys

from analiza import (
    analiza_sciagania_m2,
    analiza_uranu_i_m4,
    kontrola_a_posteriori,
    ocen_na_tescie,
    porownaj_loo,
    porownaj_parametryzacje,
    predykcje_hrabstw,
)
from dane import ZestawDanych, statystyki_danych, wykresy_danych
from modele import (
    diagnostyki_nuts,
    dopasuj_model,
    kontrola_a_priori,
    zbuduj_m0,
    zbuduj_m1,
    zbuduj_m2,
    zbuduj_m3,
    zbuduj_m4,
)


def _dopasuj_z_czystymi_diagnostykami(nazwa, konstruktor, start_ta=0.85):
    """Dopasowuje model, a w razie rozbieżności lub R-hat > 1.01 zwiększa target_accept/draws."""
    proby = [(start_ta, 1000), (0.95, 1500), (0.99, 2000)]
    if start_ta >= 0.95:
        proby = [(start_ta, 1500), (0.99, 2000)]

    ostatni = None
    for ta, draws in proby:
        model = konstruktor()
        idata, czas = dopasuj_model(model, seed=2026, draws=draws, tune=1000, target_accept=ta, log_lik=True)
        diag = diagnostyki_nuts(idata)
        diag["czas_s"] = round(czas, 2)
        diag["target_accept"] = ta
        diag["draws"] = draws
        ostatni = (model, idata, diag)
        if diag["divergences"] == 0 and diag["max_rhat"] <= 1.01:
            return ostatni
        print(f"  [Uwaga] {nazwa} (ta={ta}): div={diag['divergences']}, max_rhat={diag['max_rhat']:.4f} -> ponawiam...")
    return ostatni


def main():
    katalog = sys.argv[1] if len(sys.argv) > 1 else "zestawy/k21"
    katalog_wykresow = "wykresy"
    os.makedirs(katalog_wykresow, exist_ok=True)

    # Zadanie 1: wczytanie i walidacja zestawu danych
    try:
        zestaw = ZestawDanych(katalog)
    except ValueError as e:
        print(f"Błąd danych: {e}", file=sys.stderr)
        sys.exit(1)

    stat_danych = statystyki_danych(zestaw)
    wykres_dane = wykresy_danych(zestaw, stat_danych, katalog_wykresow)
    nazwa_zestawu = stat_danych["zestaw"]
    print(f"=== Zestaw {nazwa_zestawu} ({stat_danych['stan']['name']}) ===")
    print(
        f"Domy: {stat_danych['domy_uczace']} uczące, {stat_danych['domy_testowe']} testowe "
        f"({stat_danych['domy_testowe_nowe_hrabstwa']} z nowych hrabstw)"
    )
    print(
        f"Hrabstwa: {stat_danych['hrabstwa_w_stanie']} w stanie, {stat_danych['hrabstwa_uczace']} z danymi uczącymi, "
        f"{stat_danych['hrabstwa_tylko_test']} tylko w test.csv, {stat_danych['hrabstwa_bez_pomiarow']} bez pomiarów"
    )

    # Zadanie 2a: kontrola predykcyjna a priori
    print("\n=== Zadanie 2: Kontrola predykcyjna a priori ===")
    prior_ppc, wykres_prior = kontrola_a_priori(zestaw, katalog_wykresow)

    # Zadanie 2b: porównanie parametryzacji scentrowanej i niescentrowanej
    print("=== Zadanie 2: Porównanie parametryzacji (M2, M3 x 3 ziarna) ===")
    param_tabela, wykres_lejek = porownaj_parametryzacje(zestaw, katalog_wykresow)

    # Dopasowanie modeli produkcyjnych M0-M4 (parametryzacja niescentrowana)
    print("\n=== Dopasowanie modeli produkcyjnych M0-M4 ===")
    konstruktory = [
        ("M0", lambda: zbuduj_m0(zestaw), 0.85),
        ("M1", lambda: zbuduj_m1(zestaw), 0.85),
        ("M2", lambda: zbuduj_m2(zestaw, scentrowany=False), 0.85),
        ("M3", lambda: zbuduj_m3(zestaw, scentrowany=False), 0.90),
        ("M4", lambda: zbuduj_m4(zestaw), 0.95),
    ]
    modele_obj = {}
    modele_idata = {}
    diagnostyki = {}
    for nazwa, konst, ta in konstruktory:
        model, idata, diag = _dopasuj_z_czystymi_diagnostykami(nazwa, konst, start_ta=ta)
        modele_obj[nazwa] = model
        modele_idata[nazwa] = idata
        diagnostyki[nazwa] = diag
        print(
            f"  {nazwa}: div={diag['divergences']}, max_rhat={diag['max_rhat']:.4f}, "
            f"min_ess_bulk={diag['min_ess_bulk']:.1f}, min_ess_tail={diag['min_ess_tail']:.1f}, czas={diag['czas_s']}s"
        )

    # Zadanie 2c: ściąganie i parametry M2
    m2_param, najsilniej_sciagane, wykres_sciaganie = analiza_sciagania_m2(
        zestaw, modele_idata["M1"], modele_idata["M2"], katalog_wykresow
    )

    # Zadanie 3: uran (M3), zmienne nachylenia (M4) i LOO
    print("\n=== Zadanie 3: Uran (M3), zmienne nachylenia (M4) i LOO ===")
    m3_stats, m4_stats, wykres_uran = analiza_uranu_i_m4(
        zestaw, modele_idata["M2"], modele_idata["M3"], modele_idata["M4"], katalog_wykresow
    )
    tabela_loo, szczegoly_loo = porownaj_loo(modele_idata)
    print(tabela_loo[["rank", "elpd", "elpd_diff", "dse", "p", "weight"]])

    # Wybór modelu do Zadania 4 wyłącznie na podstawie LOO po domach:
    # Jeśli M4 nie daje istotnej poprawy względem M3 (elpd_diff < 2 * dse lub najlepszy to M3), wybieramy M3 jako oszczędniejszy.
    najlepszy_loo = tabela_loo.index[0]
    if najlepszy_loo == "M4" and "M3" in tabela_loo.index:
        roznica_m3 = float(tabela_loo.loc["M3", "elpd_diff"])
        dse_m3 = float(tabela_loo.loc["M3", "dse"])
        wybrany_nazwa = "M3" if roznica_m3 < 2.0 * dse_m3 else "M4"
    else:
        wybrany_nazwa = najlepszy_loo
    print(f"Wybrany model do Zadania 4 (wg LOO): {wybrany_nazwa}")

    # Zadanie 4: kontrola a posteriori, predykcje dla hrabstw i ocena na test.csv
    print("\n=== Zadanie 4: PPC, predykcje dla hrabstw i ocena na test.csv ===")
    ppc_stats, wykres_ppc = kontrola_a_posteriori(
        zestaw, modele_obj[wybrany_nazwa], modele_idata[wybrany_nazwa], katalog_wykresow
    )
    _, top5_ryzyko, bez_danych_tabela = predykcje_hrabstw(zestaw, modele_idata[wybrany_nazwa])
    wyniki_test = ocen_na_tescie(zestaw, modele_idata)
    for w in wyniki_test:
        print(
            f"  {w['model']:6s} | log_dens znane={w['log_dens_znane']:.4f}, nowe={w['log_dens_nowe']:.4f} | "
            f"RMSE znane={w['rmse_znane']:.4f}, nowe={w['rmse_nowe']:.4f}"
        )

    # Zapis kompletnych wyników do JSON (dla raportu PDF)
    stat_danych_json = {k: v for k, v in stat_danych.items() if k != "hrabstwa_stat"}
    loo_records = tabela_loo.reset_index().rename(columns={"index": "model"}).to_dict(orient="records")

    raport_json = {
        "katalog": katalog,
        "dane": stat_danych_json,
        "prior_ppc": prior_ppc,
        "parametryzacje": param_tabela,
        "diagnostyki": diagnostyki,
        "m2_parametry": m2_param,
        "najsilniej_sciagane": najsilniej_sciagane,
        "m3_parametry": m3_stats,
        "m4_parametry": m4_stats,
        "loo_tabela": loo_records,
        "loo_szczegoly": szczegoly_loo,
        "wybrany_model": wybrany_nazwa,
        "ppc": ppc_stats,
        "top5_ryzyko": top5_ryzyko,
        "bez_danych_tabela": bez_danych_tabela,
        "test_ocena": wyniki_test,
        "wykresy": {
            "dane": wykres_dane,
            "prior": wykres_prior,
            "lejek": wykres_lejek,
            "sciaganie": wykres_sciaganie,
            "uran": wykres_uran,
            "ppc": wykres_ppc,
        },
    }

    plik_wynikow = f"wyniki_{nazwa_zestawu}.json"
    with open(plik_wynikow, "w", encoding="utf-8") as f:
        json.dump(raport_json, f, ensure_ascii=False, indent=2)
    print(f"\nZapisano wyniki do {plik_wynikow} oraz wykresy w {katalog_wykresow}/")


if __name__ == "__main__":
    main()
