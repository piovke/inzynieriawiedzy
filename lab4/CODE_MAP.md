# Code Map – powiązanie instrukcji `projekt4.pdf` (próg 4 pkt) z kodem

Wszystkie numery linii odpowiadają aktualnym plikom w `lab4/`.

## 1. Zasady ogólne (str. 7, 10, 14 instrukcji)

| Wymaganie z instrukcji | Plik i symbol | Linie | Jak jest zrealizowane |
|---|---|---|---|
| Ograniczenie wątków BLAS i flagi PyTensor przed importem `numpy`/`pymc` | `modele.py`, `main.py` | `modele.py`: L1–L4, `main.py`: L1–L4 | `os.environ.setdefault("PYTENSOR_FLAGS", "cxx=")` i `"OMP_NUM_THREADS": "1"` na początku pliku. |
| Sprawdzanie diagnostyk NUTS (rozbieżności, $\hat{R}$, ESS) i poprawianie złych modeli | `modele.py: diagnostyki_nuts`, `main.py: _dopasuj_z_czystymi_diagnostykami` | `modele.py`: L141–L167, `main.py`: L31–L49 | Liczy rozbieżności, `max_rhat`, `min_ess_bulk/tail` z `az.summary(..., kind="diagnostics", round_to="none")` (odfiltrowując `NaN` ze stałych elementów jak przekątna macierzy korelacji); w razie rozbieżności lub $\hat{R} > 1.01$ podnosi `target_accept` i `draws`. |
| Wielkości pochodne liczone dla każdej próbki a posteriori osobno, potem mediana i 89% CI | `analiza.py: podsumuj_probki`, `analiza_sciagania_m2`, `analiza_uranu_i_m4`, `predykcje_hrabstw` | `analiza.py`: L14–L23, L126–L151, L199–L218, L369–L408 | Kwantyle `[0.055, 0.5, 0.945]` obliczane są na spłaszczonym wektorze próbek po wyliczeniu wielkości ($e^\beta$, $2^{\gamma_1}$, $\text{ICC}$, $n^*$, $e^{a_j}$, $1 - \sigma_{a,\text{M3}}^2/\sigma_{a,\text{M2}}^2$). |
| `test.csv` wyłącznie do końcowej oceny (nie do uczenia ani wyboru modelu) | `main.py: main`, `analiza.py: ocen_na_tescie` | `main.py`: L115–L141, `analiza.py`: L416–L474 | Modele są trenowane tylko na `zestaw.dane`, wybór modelu następuje wyłącznie z `porownaj_loo` na danych uczących, a `zestaw.test` jest używane dopiero w `ocen_na_tescie`. |

---

## 2. Zadanie 1 – Dane (str. 5, 7 instrukcji)

| Wymaganie z instrukcji | Plik i symbol | Linie | Jak jest zrealizowane |
|---|---|---|---|
| Wyodrębnione klasy dla opisu, hrabstw i pomiarów | `dane.py`: `Opis`, `Hrabstwo`, `Hrabstwa`, `Pomiar`, `Pomiary`, `ZestawDanych` | L84–L345 | Dataclassy `Hrabstwo`, `Pomiar` oraz klasy ładująco-walidujące `Opis`, `Hrabstwa`, `Pomiary` spięte w `ZestawDanych`. |
| Czytelne odrzucanie niepoprawnego JSON-a (linia, kolumna) | `dane.py: _wczytaj_json` | L42–L49 | Łapie `FileNotFoundError` i `json.JSONDecodeError`, podając `e.lineno` i `e.colno`. |
| Walidacja `opis.json`: nieznane/brakujące pole, `state`, `min_value`, `action_level`, `< 2` poziomy `floor_levels` | `dane.py: Opis.__init__` | L90–L140 | Sprawdza `DOZWOLONE_POLA`, `WYMAGANE_POLA`, strukturę `state` (2-cyfrowy `fips`), dodatniość `min_value`/`action_level` i `len(floor_levels) >= 2` ze ścieżką JSON (np. `$.floor_levels`). |
| Walidacja `hrabstwa.csv`: kolumny, zła liczba pól, braki, powtórzone hrabstwo, kod spoza stanu, niedodatni uran/area | `dane.py: _wczytaj_csv_naglowek`, `Hrabstwa.__init__` | L52–L81, L159–L205 | Błędy wskazują plik, numer linii i kolumnę; sprawdza prefiks `fips`, unikalność `county`, `area > 0` i `uranium > 0`. |
| Walidacja `dane.csv` i `test.csv`: kolumny, zła liczba pól, braki, powtórzone `id` (także między plikami), nieznane hrabstwo/piętro, ujemne/nieliczbowe stężenie | `dane.py: Pomiary.__init__` | L222–L266 | Wspólny zbiór `uzyte_id` przekazywany najpierw do `dane.csv`, potem do `test.csv`; walidacja `id > 0`, `county in hrabstwa.indeks`, `floor in opis.floor_levels`, `radon >= 0`. |
| Transformacja zmiennych do modeli ($y$, piętro, indeks hrabstwa) | `dane.py: Pomiary.__init__`, `Hrabstwa.__init__` | L203, L264–L266 | `y = log(max(radon, min_value))`, `floor_idx` (`0`=piwnica, `1`=parter), `county_idx` w kolejności z `hrabstwa.csv`, `u = log(uranium)`. |
| Walidacja `sasiedztwo.csv` (sąsiadowanie z samym sobą, duplikaty także odwrotne) | `dane.py: _wczytaj_sasiedztwo` | L269–L301 | Sprawdza `c1 != c2`, istnienie obu kodów i unikalność pary `(min(c1,c2), max(c1,c2))`. |
| Walidacja `granice.geojson` (brak granic dla hrabstwa) | `dane.py: _waliduj_granice` | L304–L331 | Weryfikuje `FeatureCollection`, geometrię `Polygon`/`MultiPolygon` i obecność każdego kodu z `hrabstwa.csv`. |
| Statystyki do raportu (domy, hrabstwa, rozkład $n_j$, piwnica/parter, skrajne średnie) | `dane.py: statystyki_danych` | L348–L403 | Zlicza wszystkie wymagane liczności, średnią geometryczną `exp(mean(y))`, odsetek `radon >= 4` osobno dla piwnicy i parteru oraz top 5 najwyższych/najniższych $\bar{y}_j$. |
| Histogram $y$ oraz $\bar{y}_j$ względem $n_j$ (oś log) | `dane.py: wykresy_danych` | L406–L475 | Tworzy dwupanelowy wykres `wykresy/zad1_dane.png` z podpisaniem skrajnych hrabstw. |

---

## 3. Zadanie 2 – Strategie łączenia (str. 7, 10–11 instrukcji)

| Wymaganie z instrukcji | Plik i symbol | Linie | Jak jest zrealizowane |
|---|---|---|---|
| Modele M0 (pełne łączenie), M1 (brak łączenia), M2 (częściowe łączenie) z wymiarem `county` obejmującym wszystkie hrabstwa | `modele.py`: `_baza_danych`, `zbuduj_m0`, `zbuduj_m1`, `zbuduj_m2` | L15–L74 | `coords["county"]` zawiera wszystkie 87 hrabstw z `hrabstwa.csv` (także te bez pomiarów w `dane.csv`). |
| Kontrola predykcyjna a priori: dobrane priory vs $\mathcal{N}(0, 10^2)/\mathcal{N}^+(0, 10^2)$ | `modele.py: kontrola_a_priori` | L177–L251 | Losuje 2000 próbek a priori dla obu wariantów i porównuje 4 metryki ($e^{a_j}$, % > 4 pCi/L, $\max/\min e^{a_j}$, $e^\beta$) oraz rysuje `wykresy/zad2_prior_predictive.png`. |
| Dopasowanie M2 (i M3) w parametryzacji scentrowanej i niescentrowanej, porównanie rozbieżności, ESS, $\hat{R}$, ESS/s, wykres lejka | `modele.py: zbuduj_m2`, `zbuduj_m3`, `analiza.py: porownaj_parametryzacje` | `modele.py`: L52–L94, `analiza.py`: L32–L123 | Dopasowuje oba warianty dla 3 ziaren (`2026, 2027, 2028`) + test `target_accept=0.95` dla M3 scentrowanego; rysuje wykres lejka $\log\sigma_a$ vs $a_j / z_j$ dla najmniejszego i największego hrabstwa (`wykresy/zad2_lejek.png`). |
| Wykres ściągania M1 vs M2, $\sigma_a$, $\sigma_y$, $\text{ICC}$, $n^*$, $e^\beta$ z 89% CI | `analiza.py: analiza_sciagania_m2` | L126–L196 | Wyznacza wielkości dla każdej próbki, znajduje najsilniej ściągane hrabstwa i rysuje `wykresy/zad2_sciaganie.png`. |

---

## 4. Zadanie 3 – Uran i zmienne nachylenia (str. 7, 10–11 instrukcji)

| Wymaganie z instrukcji | Plik i symbol | Linie | Jak jest zrealizowane |
|---|---|---|---|
| Model M3 ($a_j \sim \mathcal{N}(\gamma_0 + \gamma_1 u_j, \sigma_a^2)$), interpretacja $2^{\gamma_1}$, udział wyjaśnionej wariancji i wykres z wyróżnieniem nowych hrabstw | `modele.py: zbuduj_m3`, `analiza.py: analiza_uranu_i_m4` | `modele.py`: L77–L94, `analiza.py`: L199–L266 | Liczy $2^{\gamma_1}$ i $1 - \sigma_{a,\text{M3}}^2/\sigma_{a,\text{M2}}^2$ po próbkach; rysuje `wykresy/zad3_uran.png` z innym kolorem/markerem dla 12 hrabstw bez danych uczących. |
| Model M4 (zmienne nachylenia $\beta_j$ skorelowane z $a_j$, LKJ, niescentrowana), $\sigma_\beta$ i $r_{a\beta}$ | `modele.py: zbuduj_m4`, `analiza.py: analiza_uranu_i_m4` | `modele.py`: L97–L119, `analiza.py`: L268–L280 | `pm.LKJCholeskyCov("chol", n=2, eta=2, sd_dist=pm.HalfNormal.dist(0.5, shape=2), compute_corr=True)`, wyciąga `chol_stds[:, 1]` i `chol_corr[:, 0, 1]`. |
| Porównanie M0–M4 przez LOO po domach i wybór modelu | `analiza.py: porownaj_loo`, `main.py: main` | `analiza.py`: L283–L297, `main.py`: L115–L130 | Wywołuje `az.compare(modele_idata, round_to="none")` oraz `az.loo(..., pointwise=True)` dla $\hat{k}$; w `main.py` wybiera M3 jako model o najwyższym ELPD. |

---

## 5. Zadanie 4 – Predykcja i ocena (str. 7–8 instrukcji)

| Wymaganie z instrukcji | Plik i symbol | Linie | Jak jest zrealizowane |
|---|---|---|---|
| Kontrola predykcyjna a posteriori (rozkład $y$ + odsetek > 4 pCi/L osobno dla piwnicy i parteru) | `analiza.py: kontrola_a_posteriori` | L300–L366 | Wywołuje `pm.sample_posterior_predictive`, liczy bayesowskie $p$-value i rysuje `wykresy/zad4_ppc.png`. |
| Średnia geometryczna w piwnicy oraz $P(R_{\text{nowy}} > 4)$ (piwnica, parter), top 5 ryzyka i hrabstwa bez danych uczących | `analiza.py: predykcje_hrabstw` | L369–L413 | Liczy $\exp(a_j)$ (mediana i 89% CI) oraz średnią po próbkach z $1 - \Phi((\log 4 - a_j - \beta x)/\sigma_y)$; zwraca `top5_ryzyko` i `bez_danych_tabela`. |
| Ocena na `test.csv` (średnia log-gęstość predykcyjna i RMSE osobno dla znanych i nowych hrabstw, M0–M4 + predykcja naiwna) | `analiza.py: ocen_na_tescie` | L416–L474 | Używa `scipy.special.logsumexp` na `norm.logpdf` dla mieszaniny a posteriori oraz `mu_s.mean(axis=0)` dla RMSE; porównuje z predykcją naiwną dla `(county, floor)` / średniej stanu. |
