import os

import arviz as az
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
import pymc as pm
from scipy.special import logsumexp
from scipy.stats import gaussian_kde, norm

from modele import zbuduj_m2, zbuduj_m3, dopasuj_model, diagnostyki_nuts


def podsumuj_probki(x):
    """Zwraca medianę, przedział 89% (kwantyle 5.5% i 94.5%) oraz średnią po próbkach."""
    arr = np.asarray(x, dtype=float).ravel()
    q055, q50, q945 = np.quantile(arr, [0.055, 0.5, 0.945])
    return {
        "mediana": float(q50),
        "ci89_low": float(q055),
        "ci89_high": float(q945),
        "srednia": float(np.mean(arr)),
    }


def _splaszcz(da):
    """Spłaszcza wymiary (chain, draw, ...) do (S, ...)."""
    arr = da.to_numpy()
    return arr.reshape((-1,) + arr.shape[2:])


def porownaj_parametryzacje(zestaw, katalog_wykresow, seeds=(2026, 2027, 2028)):
    """Porównuje parametryzację scentrowaną i niescentrowaną dla M2 i M3 (Zadanie 2)."""
    os.makedirs(katalog_wykresow, exist_ok=True)
    wyniki = []
    wybrane_idata = {}

    konfiguracje = [
        ("M2", "scentrowana", lambda: zbuduj_m2(zestaw, scentrowany=True), 0.8),
        ("M2", "niescentrowana", lambda: zbuduj_m2(zestaw, scentrowany=False), 0.8),
        ("M3", "scentrowana", lambda: zbuduj_m3(zestaw, scentrowany=True), 0.8),
        ("M3", "niescentrowana", lambda: zbuduj_m3(zestaw, scentrowany=False), 0.8),
    ]

    for model_nazwa, param, konstruktor, ta in konfiguracje:
        for seed in seeds:
            model = konstruktor()
            idata, czas = dopasuj_model(model, seed=seed, draws=1000, tune=1000, target_accept=ta, log_lik=False)
            diag = diagnostyki_nuts(idata, var_names=["sigma_a", "a"])
            ess_b = diag.get("sigma_a_ess_bulk", np.nan)
            ess_t = diag.get("sigma_a_ess_tail", np.nan)
            wyniki.append({
                "model": model_nazwa,
                "parametryzacja": param,
                "target_accept": ta,
                "seed": seed,
                "czas_s": round(czas, 2),
                "divergences": diag["divergences"],
                "sigma_a_rhat": diag.get("sigma_a_rhat", np.nan),
                "sigma_a_ess_bulk": ess_b,
                "sigma_a_ess_tail": ess_t,
                "min_a_ess_bulk": diag.get("min_a_ess_bulk", np.nan),
                "ess_na_sekunde": ess_b / czas if czas > 0 else np.nan,
            })
            if seed == seeds[0]:
                wybrane_idata[(model_nazwa, param)] = idata

    # Sprawdzenie M3 scentrowanego po podniesieniu target_accept do 0.95
    model_ta95 = zbuduj_m3(zestaw, scentrowany=True)
    idata_ta95, czas_ta95 = dopasuj_model(model_ta95, seed=seeds[0], draws=1000, tune=1000, target_accept=0.95, log_lik=False)
    diag_ta95 = diagnostyki_nuts(idata_ta95, var_names=["sigma_a", "a"])
    wyniki.append({
        "model": "M3",
        "parametryzacja": "scentrowana (ta=0.95)",
        "target_accept": 0.95,
        "seed": seeds[0],
        "czas_s": round(czas_ta95, 2),
        "divergences": diag_ta95["divergences"],
        "sigma_a_rhat": diag_ta95.get("sigma_a_rhat", np.nan),
        "sigma_a_ess_bulk": diag_ta95.get("sigma_a_ess_bulk", np.nan),
        "sigma_a_ess_tail": diag_ta95.get("sigma_a_ess_tail", np.nan),
        "min_a_ess_bulk": diag_ta95.get("min_a_ess_bulk", np.nan),
        "ess_na_sekunde": diag_ta95.get("sigma_a_ess_bulk", np.nan) / czas_ta95,
    })

    # Wykres lejka dla M3 (gdzie sigma_a jest mniejsze i lejek wyraźniejszy)
    licznosci = zestaw.dane.tabela.groupby("county").size()
    kod_maly = licznosci.idxmin()
    kod_duzy = licznosci.idxmax()
    idx_maly = zestaw.hrabstwa.indeks[kod_maly]
    idx_duzy = zestaw.hrabstwa.indeks[kod_duzy]
    nazwa_maly = zestaw.hrabstwa.lista[idx_maly].name
    nazwa_duzy = zestaw.hrabstwa.lista[idx_duzy].name
    n_maly = int(licznosci[kod_maly])
    n_duzy = int(licznosci[kod_duzy])

    fig, axes = plt.subplots(2, 2, figsize=(11.5, 8.2), sharey=True)
    for wiersz, param in enumerate(["scentrowana", "niescentrowana"]):
        idata = wybrane_idata[("M3", param)]
        log_sigma = np.log(_splaszcz(idata.posterior["sigma_a"]))
        div = _splaszcz(idata.sample_stats["diverging"]).astype(bool)
        zmienna = "a" if param == "scentrowana" else "z"
        wart = _splaszcz(idata.posterior[zmienna])

        for kol, (idx, nazwa, n_j) in enumerate([(idx_maly, nazwa_maly, n_maly), (idx_duzy, nazwa_duzy, n_duzy)]):
            ax = axes[wiersz, kol]
            x = wart[:, idx]
            ax.scatter(x[~div], log_sigma[~div], s=8, alpha=0.35, color="#2b6cb0", label="Próbki zwykłe")
            if div.any():
                ax.scatter(x[div], log_sigma[div], s=22, alpha=0.95, color="#e53e3e", marker="x", label=f"Rozbieżności ({div.sum()})")
            ax.set_xlabel(rf"${zmienna}_{{\mathrm{{{nazwa}}}}}$")
            if kol == 0:
                ax.set_ylabel(r"$\log \sigma_a$")
            ax.set_title(f"M3 ({param}): {nazwa} (n={n_j})")
            ax.grid(alpha=0.25)
            ax.legend(fontsize=8, frameon=True)

    fig.tight_layout()
    sciezka_lejek = os.path.join(katalog_wykresow, "zad2_lejek.png")
    fig.savefig(sciezka_lejek, dpi=180, bbox_inches="tight")
    plt.close(fig)

    return wyniki, sciezka_lejek


def analiza_sciagania_m2(zestaw, idata_m1, idata_m2, katalog_wykresow):
    """Oblicza parametry M2 (sigma_a, sigma_y, ICC, n*, e^beta) i rysuje wykres ściągania."""
    os.makedirs(katalog_wykresow, exist_ok=True)

    sigma_a = _splaszcz(idata_m2.posterior["sigma_a"])
    sigma_y = _splaszcz(idata_m2.posterior["sigma_y"])
    beta = _splaszcz(idata_m2.posterior["beta"])
    mu_a = _splaszcz(idata_m2.posterior["mu_a"])

    icc = (sigma_a ** 2) / (sigma_a ** 2 + sigma_y ** 2)
    n_star = (sigma_y ** 2) / (sigma_a ** 2)
    e_beta = np.exp(beta)

    parametry = {
        "mu_a": podsumuj_probki(mu_a),
        "beta": podsumuj_probki(beta),
        "e_beta": podsumuj_probki(e_beta),
        "sigma_a": podsumuj_probki(sigma_a),
        "sigma_y": podsumuj_probki(sigma_y),
        "ICC": podsumuj_probki(icc),
        "n_star": podsumuj_probki(n_star),
    }

    med_m1 = idata_m1.posterior["a"].median(("chain", "draw")).to_numpy()
    med_m2 = idata_m2.posterior["a"].median(("chain", "draw")).to_numpy()
    licznosci_map = zestaw.dane.tabela.groupby("county").size().to_dict()

    wiersze = []
    for i, h in enumerate(zestaw.hrabstwa.lista):
        n_j = int(licznosci_map.get(h.county, 0))
        if n_j > 0:
            wiersze.append({
                "county": h.county,
                "name": h.name,
                "n": n_j,
                "a_m1": float(med_m1[i]),
                "a_m2": float(med_m2[i]),
                "roznica": float(abs(med_m1[i] - med_m2[i])),
            })
    df_sc = pd.DataFrame(wiersze).sort_values("roznica", ascending=False)

    # Wykres ściągania: M1 vs M2 względem n_j
    fig, ax = plt.subplots(figsize=(9.5, 5.2))
    for _, row in df_sc.iterrows():
        ax.plot([row["n"], row["n"]], [row["a_m1"], row["a_m2"]], color="#a0aec0", linewidth=0.9, zorder=1)
    ax.scatter(df_sc["n"], df_sc["a_m1"], facecolors="none", edgecolors="#c53030", s=45, linewidths=1.3, label="M1 (brak łączenia)", zorder=2)
    ax.scatter(df_sc["n"], df_sc["a_m2"], color="#2b6cb0", s=34, label="M2 (częściowe łączenie)", zorder=3)
    ax.axhline(parametry["mu_a"]["mediana"], color="#2d3748", linestyle="--", linewidth=1.3, label=rf"Mediana $\mu_a = {parametry['mu_a']['mediana']:.2f}$")

    for _, row in df_sc.head(4).iterrows():
        ax.annotate(
            f"{row['name']} (n={int(row['n'])})",
            (row["n"], row["a_m1"]),
            xytext=(5, 4 if row["a_m1"] >= parametry["mu_a"]["mediana"] else -10),
            textcoords="offset points",
            fontsize=8,
        )

    ax.set_xscale("log")
    ax.set_xlabel(r"Liczba pomiarów w hrabstwie $n_j$ (skala log)")
    ax.set_ylabel(r"Mediana a posteriori $a_j$")
    ax.set_title("Efekt ściągania: porównanie median $a_j$ z modeli M1 i M2")
    ax.legend(frameon=True, fontsize=9)
    ax.grid(alpha=0.25, which="both")

    fig.tight_layout()
    sciezka = os.path.join(katalog_wykresow, "zad2_sciaganie.png")
    fig.savefig(sciezka, dpi=180, bbox_inches="tight")
    plt.close(fig)

    return parametry, df_sc.head(6).to_dict(orient="records"), sciezka


def analiza_uranu_i_m4(zestaw, idata_m2, idata_m3, idata_m4, katalog_wykresow):
    """Analizuje wpływ uranu (M3) oraz zmienne nachylenia (M4) (Zadanie 3)."""
    os.makedirs(katalog_wykresow, exist_ok=True)

    g0 = _splaszcz(idata_m3.posterior["g0"])
    g1 = _splaszcz(idata_m3.posterior["g1"])
    beta_m3 = _splaszcz(idata_m3.posterior["beta"])
    sigma_a_m3 = _splaszcz(idata_m3.posterior["sigma_a"])
    sigma_y_m3 = _splaszcz(idata_m3.posterior["sigma_y"])
    sigma_a_m2 = _splaszcz(idata_m2.posterior["sigma_a"])

    wyjasniona_war = 1.0 - (sigma_a_m3 ** 2) / (sigma_a_m2 ** 2)
    m3_stats = {
        "g0": podsumuj_probki(g0),
        "g1": podsumuj_probki(g1),
        "2_do_g1": podsumuj_probki(2.0 ** g1),
        "beta": podsumuj_probki(beta_m3),
        "e_beta": podsumuj_probki(np.exp(beta_m3)),
        "sigma_a": podsumuj_probki(sigma_a_m3),
        "sigma_y": podsumuj_probki(sigma_y_m3),
        "n_star": podsumuj_probki((sigma_y_m3 ** 2) / (sigma_a_m3 ** 2)),
        "wyjasniona_wariancja": podsumuj_probki(wyjasniona_war),
    }

    # Wykres a_j względem u_j w M3 z wyróżnieniem hrabstw bez danych uczących
    a_m3 = _splaszcz(idata_m3.posterior["a"])
    a_med = np.median(a_m3, axis=0)
    a_lo = np.quantile(a_m3, 0.055, axis=0)
    a_hi = np.quantile(a_m3, 0.945, axis=0)

    u = zestaw.hrabstwa.u
    kody_tr = set(zestaw.dane.tabela["county"])
    ma_dane = np.array([c in kody_tr for c in zestaw.hrabstwa.kody])

    siatka_u = np.linspace(u.min() - 0.08, u.max() + 0.08, 120)
    prosta_probki = g0[:, None] + g1[:, None] * siatka_u[None, :]
    prosta_med = np.median(prosta_probki, axis=0)
    prosta_lo = np.quantile(prosta_probki, 0.055, axis=0)
    prosta_hi = np.quantile(prosta_probki, 0.945, axis=0)

    fig, ax = plt.subplots(figsize=(9.5, 5.4))
    ax.fill_between(siatka_u, prosta_lo, prosta_hi, color="#cbd5e0", alpha=0.55, label="Pasmo 89% regresji")
    ax.plot(siatka_u, prosta_med, color="#1a202c", linewidth=1.8, label=r"Prosta $\gamma_0 + \gamma_1 u$")

    ax.errorbar(
        u[ma_dane], a_med[ma_dane],
        yerr=[a_med[ma_dane] - a_lo[ma_dane], a_hi[ma_dane] - a_med[ma_dane]],
        fmt="o", color="#2b6cb0", ecolor="#90cdf4", elinewidth=1.2, markersize=5,
        label=f"Hrabstwa z danymi uczącymi ({ma_dane.sum()})",
    )
    ax.errorbar(
        u[~ma_dane], a_med[~ma_dane],
        yerr=[a_med[~ma_dane] - a_lo[~ma_dane], a_hi[~ma_dane] - a_med[~ma_dane]],
        fmt="s", color="#dd6b20", ecolor="#fbd38d", elinewidth=1.4, markersize=5.5,
        label=f"Hrabstwa bez danych uczących ({(~ma_dane).sum()})",
    )

    ax.set_xlabel(r"$u_j = \log(\mathrm{uran}_j)$")
    ax.set_ylabel(r"$a_j$ (mediana i przedział 89%)")
    ax.set_title("Model M3: wyrazy wolne $a_j$ względem stężenia uranu w glebie")
    ax.legend(frameon=True, fontsize=9)
    ax.grid(alpha=0.25)

    fig.tight_layout()
    sciezka_uran = os.path.join(katalog_wykresow, "zad3_uran.png")
    fig.savefig(sciezka_uran, dpi=180, bbox_inches="tight")
    plt.close(fig)

    # M4: zmienne nachylenia
    chol_stds = _splaszcz(idata_m4.posterior["chol_stds"])
    chol_corr = _splaszcz(idata_m4.posterior["chol_corr"])
    m4_stats = {
        "g0": podsumuj_probki(_splaszcz(idata_m4.posterior["g0"])),
        "g1": podsumuj_probki(_splaszcz(idata_m4.posterior["g1"])),
        "beta": podsumuj_probki(_splaszcz(idata_m4.posterior["beta"])),
        "sigma_y": podsumuj_probki(_splaszcz(idata_m4.posterior["sigma_y"])),
        "sigma_a": podsumuj_probki(chol_stds[:, 0]),
        "sigma_beta": podsumuj_probki(chol_stds[:, 1]),
        "r_abeta": podsumuj_probki(chol_corr[:, 0, 1]),
    }

    return m3_stats, m4_stats, sciezka_uran


def porownaj_loo(modele_idata):
    """Porównuje modele M0-M4 przez LOO po domach."""
    tabela = az.compare(modele_idata, round_to="none")
    szczegoly = {}
    for nazwa, idata in modele_idata.items():
        loo_res = az.loo(idata, pointwise=True)
        pk = np.asarray(loo_res.pareto_k, dtype=float)
        szczegoly[nazwa] = {
            "elpd": float(loo_res.elpd),
            "se": float(loo_res.se),
            "p": float(loo_res.p),
            "pareto_k_max": float(np.max(pk)),
            "pareto_k_powyzej_07": int(np.sum(pk > 0.7)),
        }
    return tabela, szczegoly


def kontrola_a_posteriori(zestaw, model_wybrany, idata_wybrany, katalog_wykresow, seed=2026):
    """Kontrola predykcyjna a posteriori: rozkład y i odsetek > 4 pCi/L dla piwnicy i parteru."""
    os.makedirs(katalog_wykresow, exist_ok=True)
    with model_wybrany:
        ppc = pm.sample_posterior_predictive(idata_wybrany, random_seed=seed, progressbar=False)

    y_obs = zestaw.dane.y
    y_rep = _splaszcz(ppc.posterior_predictive["y"])
    prog_log = np.log(zestaw.opis.action_level)

    piw_mask = zestaw.dane.floor_idx == 0
    par_mask = zestaw.dane.floor_idx == 1

    obs_piw = float((y_obs[piw_mask] > prog_log).mean() * 100.0)
    obs_par = float((y_obs[par_mask] > prog_log).mean() * 100.0)
    rep_piw = (y_rep[:, piw_mask] > prog_log).mean(axis=1) * 100.0
    rep_par = (y_rep[:, par_mask] > prog_log).mean(axis=1) * 100.0

    statystyki = {
        "piwnica": {
            "obserwowany_procent": obs_piw,
            "pred_procent": podsumuj_probki(rep_piw),
            "bayes_p": float(np.mean(rep_piw >= obs_piw)),
        },
        "parter": {
            "obserwowany_procent": obs_par,
            "pred_procent": podsumuj_probki(rep_par),
            "bayes_p": float(np.mean(rep_par >= obs_par)),
        },
    }

    fig, axes = plt.subplots(1, 3, figsize=(13.5, 4.3))

    # Panel (a): gęstość y vs 100 replikacji
    ax = axes[0]
    siatka = np.linspace(y_obs.min() - 0.5, y_obs.max() + 0.5, 200)
    rng = np.random.default_rng(seed)
    idx_rep = rng.choice(len(y_rep), size=min(100, len(y_rep)), replace=False)
    for i, idx in enumerate(idx_rep):
        kde = gaussian_kde(y_rep[idx])
        ax.plot(siatka, kde(siatka), color="#90cdf4", alpha=0.25, linewidth=0.8, label="Replikacje a posteriori" if i == 0 else None)
    ax.plot(siatka, gaussian_kde(y_obs)(siatka), color="#1a202c", linewidth=2.0, label="Dane obserwowane")
    ax.set_xlabel(r"$y = \log\max(R,\ 0.1)$")
    ax.set_ylabel("Gęstość")
    ax.set_title("Rozkład $y$ (dane vs replikacje)")
    ax.legend(fontsize=8.5, frameon=True)
    ax.grid(alpha=0.25)

    # Panele (b) i (c): odsetek > 4 pCi/L osobno dla piwnicy i parteru
    for ax, nazwa, rep, obs, p_val in [
        (axes[1], "Piwnica", rep_piw, obs_piw, statystyki["piwnica"]["bayes_p"]),
        (axes[2], "Parter", rep_par, obs_par, statystyki["parter"]["bayes_p"]),
    ]:
        ax.hist(rep, bins=25, density=True, color="#2b6cb0", alpha=0.72, edgecolor="white")
        ax.axvline(obs, color="#c53030", linestyle="--", linewidth=2.0, label=f"Obserwacja: {obs:.1f}%")
        ax.set_xlabel("Odsetek domów > 4 pCi/L [%]")
        ax.set_ylabel("Gęstość")
        ax.set_title(f"{nazwa} ($p_{{Bayes}} = {p_val:.3f}$)")
        ax.legend(fontsize=8.5, frameon=True)
        ax.grid(alpha=0.25)

    fig.tight_layout()
    sciezka = os.path.join(katalog_wykresow, "zad4_ppc.png")
    fig.savefig(sciezka, dpi=180, bbox_inches="tight")
    plt.close(fig)

    return statystyki, sciezka


def predykcje_hrabstw(zestaw, idata_wybrany):
    """Oblicza średnią geometryczną w piwnicy oraz P(R_nowy > 4) w piwnicy i na parterze."""
    a_s = _splaszcz(idata_wybrany.posterior["a"])
    sigma_y_s = _splaszcz(idata_wybrany.posterior["sigma_y"])[:, None]
    if "b" in idata_wybrany.posterior:
        beta_s = _splaszcz(idata_wybrany.posterior["b"])
    else:
        beta_s = _splaszcz(idata_wybrany.posterior["beta"])[:, None]

    prog_log = np.log(zestaw.opis.action_level)
    geom_piw_s = np.exp(a_s)
    p_piw_s = 1.0 - norm.cdf((prog_log - a_s) / sigma_y_s)
    p_par_s = 1.0 - norm.cdf((prog_log - a_s - beta_s) / sigma_y_s)

    kody_tr = set(zestaw.dane.tabela["county"])
    kody_te = set(zestaw.test.tabela["county"])
    licznosci = zestaw.dane.tabela.groupby("county").size().to_dict()

    wiersze = []
    for j, h in enumerate(zestaw.hrabstwa.lista):
        if h.county in kody_tr:
            status = "dane uczące"
        elif h.county in kody_te:
            status = "tylko test.csv"
        else:
            status = "brak pomiarów"

        g_stat = podsumuj_probki(geom_piw_s[:, j])
        wiersze.append({
            "county": h.county,
            "name": h.name,
            "uranium": h.uranium,
            "n_train": int(licznosci.get(h.county, 0)),
            "status": status,
            "geom_piw_med": g_stat["mediana"],
            "geom_piw_lo": g_stat["ci89_low"],
            "geom_piw_hi": g_stat["ci89_high"],
            "p_przekr_piwnica": float(np.mean(p_piw_s[:, j])),
            "p_przekr_parter": float(np.mean(p_par_s[:, j])),
        })

    df = pd.DataFrame(wiersze)
    top5 = df.sort_values("p_przekr_piwnica", ascending=False).head(5).to_dict(orient="records")
    bez_danych = df[df["status"] != "dane uczące"].sort_values("county").to_dict(orient="records")
    return df, top5, bez_danych


def ocen_na_tescie(zestaw, modele_idata):
    """Ocenia M0-M4 oraz predykcję naiwną na test.csv (znane vs nowe hrabstwa)."""
    y_test = zestaw.test.y
    floor_test = zestaw.test.floor_idx
    county_test = zestaw.test.county_idx

    kody_tr = set(zestaw.dane.tabela["county"])
    maska_znane = zestaw.test.tabela["county"].isin(kody_tr).to_numpy()
    maska_nowe = ~maska_znane

    wyniki = []
    for nazwa, idata in modele_idata.items():
        sigma_y_s = _splaszcz(idata.posterior["sigma_y"])[:, None]
        if nazwa == "M0":
            a_s = _splaszcz(idata.posterior["a"])[:, None]
            beta_s = _splaszcz(idata.posterior["beta"])[:, None]
            mu_s = a_s + beta_s * floor_test[None, :]
        elif "b" in idata.posterior:
            a_s = _splaszcz(idata.posterior["a"])[:, county_test]
            b_s = _splaszcz(idata.posterior["b"])[:, county_test]
            mu_s = a_s + b_s * floor_test[None, :]
        else:
            a_s = _splaszcz(idata.posterior["a"])[:, county_test]
            beta_s = _splaszcz(idata.posterior["beta"])[:, None]
            mu_s = a_s + beta_s * floor_test[None, :]

        n_probek = mu_s.shape[0]
        log_dens_i = logsumexp(norm.logpdf(y_test[None, :], loc=mu_s, scale=sigma_y_s), axis=0) - np.log(n_probek)
        y_pred_i = mu_s.mean(axis=0)

        wyniki.append({
            "model": nazwa,
            "log_dens_znane": float(np.mean(log_dens_i[maska_znane])),
            "log_dens_nowe": float(np.mean(log_dens_i[maska_nowe])),
            "rmse_znane": float(np.sqrt(np.mean((y_test[maska_znane] - y_pred_i[maska_znane]) ** 2))),
            "rmse_nowe": float(np.sqrt(np.mean((y_test[maska_nowe] - y_pred_i[maska_nowe]) ** 2))),
        })

    # Predykcja naiwna: średnia w (hrabstwo, piętro) z danych uczących, a gdy jej brak - średnia stanu
    df_tr = zestaw.dane.tabela.assign(y=zestaw.dane.y)
    srednia_stanu = float(zestaw.dane.y.mean())
    sigma_stanu = float(np.std(zestaw.dane.y, ddof=1))
    srednie_grupy = df_tr.groupby(["county", "floor"])["y"].mean().to_dict()

    pred_naiwna = np.array([
        srednie_grupy.get((row["county"], row["floor"]), srednia_stanu)
        for _, row in zestaw.test.tabela.iterrows()
    ])
    log_dens_naiwna = norm.logpdf(y_test, loc=pred_naiwna, scale=sigma_stanu)

    wyniki.append({
        "model": "Naiwna",
        "log_dens_znane": float(np.mean(log_dens_naiwna[maska_znane])),
        "log_dens_nowe": float(np.mean(log_dens_naiwna[maska_nowe])),
        "rmse_znane": float(np.sqrt(np.mean((y_test[maska_znane] - pred_naiwna[maska_znane]) ** 2))),
        "rmse_nowe": float(np.sqrt(np.mean((y_test[maska_nowe] - pred_naiwna[maska_nowe]) ** 2))),
    })

    return wyniki
