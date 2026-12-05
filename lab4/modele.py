import os

os.environ.setdefault("PYTENSOR_FLAGS", "cxx=")
os.environ.setdefault("OMP_NUM_THREADS", "1")

import time

import arviz as az
import matplotlib.pyplot as plt
import numpy as np
import pymc as pm
import pytensor.tensor as pt


def _baza_danych(zestaw):
    """Wyciąga wektory i współrzędne potrzebne do budowy modeli PyMC."""
    coords = {
        "county": zestaw.hrabstwa.kody,
        "house": np.arange(len(zestaw.dane.y)),
    }
    return (
        coords,
        zestaw.dane.county_idx,
        zestaw.dane.floor_idx,
        zestaw.dane.y,
        zestaw.hrabstwa.u,
    )


def zbuduj_m0(zestaw):
    """M0: pełne łączenie (complete pooling)."""
    coords, _, floor, y, _ = _baza_danych(zestaw)
    with pm.Model(coords=coords) as model:
        a = pm.Normal("a", 1, 1)
        beta = pm.Normal("beta", 0, 1)
        sigma_y = pm.HalfNormal("sigma_y", 1)
        pm.Normal("y", a + beta * floor, sigma_y, observed=y, dims="house")
    return model


def zbuduj_m1(zestaw):
    """M1: brak łączenia (no pooling)."""
    coords, county, floor, y, _ = _baza_danych(zestaw)
    with pm.Model(coords=coords) as model:
        a = pm.Normal("a", 1, 1, dims="county")
        beta = pm.Normal("beta", 0, 1)
        sigma_y = pm.HalfNormal("sigma_y", 1)
        pm.Normal("y", a[county] + beta * floor, sigma_y, observed=y, dims="house")
    return model


def zbuduj_m2(zestaw, scentrowany=False, nieinformacyjne=False):
    """M2: częściowe łączenie (partial pooling) w wersji scentrowanej lub niescentrowanej."""
    coords, county, floor, y, _ = _baza_danych(zestaw)
    with pm.Model(coords=coords) as model:
        if nieinformacyjne:
            mu_a = pm.Normal("mu_a", 0, 10)
            beta = pm.Normal("beta", 0, 10)
            sigma_a = pm.HalfNormal("sigma_a", 10)
            sigma_y = pm.HalfNormal("sigma_y", 10)
        else:
            mu_a = pm.Normal("mu_a", 1, 1)
            beta = pm.Normal("beta", 0, 1)
            sigma_a = pm.HalfNormal("sigma_a", 0.5)
            sigma_y = pm.HalfNormal("sigma_y", 1)

        if scentrowany:
            a = pm.Normal("a", mu_a, sigma_a, dims="county")
        else:
            z = pm.Normal("z", 0, 1, dims="county")
            a = pm.Deterministic("a", mu_a + sigma_a * z, dims="county")

        pm.Normal("y", a[county] + beta * floor, sigma_y, observed=y, dims="house")
    return model


def zbuduj_m3(zestaw, scentrowany=False):
    """M3: częściowe łączenie z logarytmem stężenia uranu w glebie jako predyktorem poziomu grupy."""
    coords, county, floor, y, u = _baza_danych(zestaw)
    with pm.Model(coords=coords) as model:
        g0 = pm.Normal("g0", 1, 1)
        g1 = pm.Normal("g1", 0, 1)
        beta = pm.Normal("beta", 0, 1)
        sigma_a = pm.HalfNormal("sigma_a", 0.5)
        sigma_y = pm.HalfNormal("sigma_y", 1)

        if scentrowany:
            a = pm.Normal("a", g0 + g1 * u, sigma_a, dims="county")
        else:
            z = pm.Normal("z", 0, 1, dims="county")
            a = pm.Deterministic("a", g0 + g1 * u + sigma_a * z, dims="county")

        pm.Normal("y", a[county] + beta * floor, sigma_y, observed=y, dims="house")
    return model


def zbuduj_m4(zestaw):
    """M4: M3 ze zmiennym efektem piętra beta_j skorelowanym z a_j (rozkład LKJ, niescentrowana)."""
    coords, county, floor, y, u = _baza_danych(zestaw)
    with pm.Model(coords=coords | {"effect": ["a", "beta"]}) as model:
        g0 = pm.Normal("g0", 1, 1)
        g1 = pm.Normal("g1", 0, 1)
        beta = pm.Normal("beta", 0, 1)
        sigma_y = pm.HalfNormal("sigma_y", 1)

        chol, corr, sds = pm.LKJCholeskyCov(
            "chol",
            n=2,
            eta=2,
            sd_dist=pm.HalfNormal.dist(0.5, shape=2),
            compute_corr=True,
        )
        z = pm.Normal("z", 0, 1, dims=("county", "effect"))
        dev = pt.dot(z, chol.T)
        a = pm.Deterministic("a", g0 + g1 * u + dev[:, 0], dims="county")
        b = pm.Deterministic("b", beta + dev[:, 1], dims="county")

        pm.Normal("y", a[county] + b[county] * floor, sigma_y, observed=y, dims="house")
    return model


def dopasuj_model(model, seed=2026, draws=1000, tune=1000, target_accept=0.8, log_lik=True):
    """Próbkuje model metodą NUTS, mierzy czas i opcjonalnie liczy log-wiarygodność."""
    t0 = time.perf_counter()
    with model:
        idata = pm.sample(
            draws=draws,
            tune=tune,
            chains=4,
            cores=4,
            target_accept=target_accept,
            random_seed=seed,
            progressbar=False,
        )
        if log_lik:
            pm.compute_log_likelihood(idata, progressbar=False)
    czas = time.perf_counter() - t0
    return idata, czas


def diagnostyki_nuts(idata, var_names=None):
    """Zwraca słownik z diagnostykami NUTS: rozbieżności, max R-hat, min ESS (bulk i tail)."""
    rozbieznosci = int(idata.sample_stats["diverging"].sum().item())
    podsumowanie = az.summary(idata, var_names=var_names, kind="diagnostics", round_to="none")

    rhat_vals = podsumowanie["r_hat"].dropna()
    ess_bulk_vals = podsumowanie["ess_bulk"].dropna()
    ess_tail_vals = podsumowanie["ess_tail"].dropna()

    wynik = {
        "divergences": rozbieznosci,
        "max_rhat": float(rhat_vals.max()),
        "min_ess_bulk": float(ess_bulk_vals.min()),
        "min_ess_tail": float(ess_tail_vals.min()),
    }

    if "sigma_a" in podsumowanie.index:
        wynik["sigma_a_rhat"] = float(podsumowanie.loc["sigma_a", "r_hat"])
        wynik["sigma_a_ess_bulk"] = float(podsumowanie.loc["sigma_a", "ess_bulk"])
        wynik["sigma_a_ess_tail"] = float(podsumowanie.loc["sigma_a", "ess_tail"])

    wiersze_a = [idx for idx in podsumowanie.index if str(idx).startswith("a[")]
    if wiersze_a:
        wynik["min_a_ess_bulk"] = float(podsumowanie.loc[wiersze_a, "ess_bulk"].dropna().min())
        wynik["min_a_ess_tail"] = float(podsumowanie.loc[wiersze_a, "ess_tail"].dropna().min())

    return wynik


def _kwantyle_89(x):
    """Zwraca medianę i 89% przedział kwantylowy (5.5% - 94.5%)."""
    arr = np.asarray(x, dtype=float).ravel()
    q055, q50, q945 = np.quantile(arr, [0.055, 0.5, 0.945])
    return {"mediana": float(q50), "ci89_low": float(q055), "ci89_high": float(q945)}


def kontrola_a_priori(zestaw, katalog_wykresow, seed=2026):
    """Kontrola predykcyjna a priori dla dobranych priorów i 'nieinformacyjnych' N(0,10^2)/N+(0,10^2)."""
    os.makedirs(katalog_wykresow, exist_ok=True)
    prog_log = np.log(zestaw.opis.action_level)

    warianty = {}
    for nazwa, flaga_nieinf in [("dobrane", False), ("nieinformacyjne", True)]:
        model = zbuduj_m2(zestaw, scentrowany=False, nieinformacyjne=flaga_nieinf)
        with model:
            pp = pm.sample_prior_predictive(draws=2000, random_seed=seed)

        a = pp.prior["a"].to_numpy().reshape(-1, len(zestaw.hrabstwa.kody))
        beta = pp.prior["beta"].to_numpy().ravel()
        y_rep = pp.prior_predictive["y"].to_numpy().reshape(-1, len(zestaw.dane.y))

        geom_hrabstwo = np.exp(a)
        odsetek_powyzej_4 = (y_rep > prog_log).mean(axis=1) * 100.0
        stosunek_hrabstw = np.exp(a.max(axis=1) - a.min(axis=1))
        stosunek_pieter = np.exp(beta)

        warianty[nazwa] = {
            "geom_hrabstwo": _kwantyle_89(geom_hrabstwo),
            "odsetek_powyzej_4": _kwantyle_89(odsetek_powyzej_4),
            "stosunek_hrabstw": _kwantyle_89(stosunek_hrabstw),
            "stosunek_pieter": _kwantyle_89(stosunek_pieter),
            "_probki": {
                "log10_geom": a.ravel() / np.log(10.0),
                "odsetek_4": odsetek_powyzej_4,
                "log10_stos_hr": (a.max(axis=1) - a.min(axis=1)) / np.log(10.0),
                "log10_stos_pieter": beta / np.log(10.0),
            },
        }

    # Wykres porównawczy obu wariantów
    fig, axes = plt.subplots(2, 2, figsize=(12.2, 8.2))
    panele = [
        ("log10_geom", r"$\log_{10}$ średniej geom. w hrabstwie $e^{a_j}$ [pCi/L]", "Średnia geometryczna w hrabstwie"),
        ("odsetek_4", "Odsetek domów > 4 pCi/L [%]", "Odsetek domów powyżej 4 pCi/L"),
        ("log10_stos_hr", r"$\log_{10}(\max_j e^{a_j} / \min_j e^{a_j})$", "Rozpiętość między hrabstwami w stanie"),
        ("log10_stos_pieter", r"$\log_{10}$ stosunku parter/piwnica ($e^{\beta}$)", "Stosunek stężeń parter / piwnica"),
    ]

    for ax, (klucz, xlabel, tytul) in zip(axes.ravel(), panele):
        d_ok = warianty["dobrane"]["_probki"][klucz]
        d_ni = warianty["nieinformacyjne"]["_probki"][klucz]
        zakres_lo = float(min(np.quantile(d_ok, 0.005), np.quantile(d_ni, 0.005)))
        zakres_hi = float(max(np.quantile(d_ok, 0.995), np.quantile(d_ni, 0.995)))
        if klucz == "odsetek_4":
            zakres_lo, zakres_hi = 0.0, 100.0
        bins = np.linspace(zakres_lo, zakres_hi, 36)

        ax.hist(d_ni, bins=bins, density=True, alpha=0.45, color="#c53030", label=r"Nieinformacyjne $\mathcal{N}(0, 10^2)$")
        ax.hist(d_ok, bins=bins, density=True, alpha=0.72, color="#2b6cb0", label="Dobrane priory")

        if klucz == "log10_geom":
            ax.axvline(np.log10(4.0), color="#1a202c", linestyle="--", linewidth=1.2, label=r"4 pCi/L ($\log_{10} 4$)")
        elif klucz == "log10_stos_pieter":
            ax.axvline(0.0, color="#1a202c", linestyle="--", linewidth=1.2, label="brak różnicy (1:1)")

        ax.set_xlabel(xlabel)
        ax.set_ylabel("Gęstość")
        ax.set_title(tytul)
        ax.legend(fontsize=8.5, frameon=True)
        ax.grid(alpha=0.25)

    fig.tight_layout()
    sciezka = os.path.join(katalog_wykresow, "zad2_prior_predictive.png")
    fig.savefig(sciezka, dpi=180, bbox_inches="tight")
    plt.close(fig)

    # Usunięcie surowych próbek ze słownika wyników
    for v in warianty.values():
        v.pop("_probki", None)

    return warianty, sciezka
