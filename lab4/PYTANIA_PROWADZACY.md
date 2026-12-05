# Pytania kontrolne prowadzącego przy oddawaniu Projektu 4 (próg 4 punkty)

Poniżej zestawiono najczęstsze pytania merytoryczne i implementacyjne dotyczące Zadań 1–4 na zestawie `zestawy/k21` wraz z gotowymi, zwięzłymi odpowiedziami.

---

### Zadanie 1 – Dane i walidacja

1. **Dlaczego przed logarytmowaniem zastępujemy pomiary mniejsze od `min_value = 0.1` wartością `0.1`?**
   W danych występują pomiary równe `0.0` (w `k21` są 3 takie pomiary w `dane.csv`), dla których $\log(0) = -\infty$. Zastąpienie przez próg detekcji `0.1` pCi/L pozwala bezpiecznie pracować w skali logarytmicznej bez utraty obserwacji.

2. **Dlaczego hrabstwa bez pomiarów w `dane.csv` (10 obecnych tylko w `test.csv` + 2 bez żadnych pomiarów) muszą być w wymiarze `county` od razu przy budowie modeli?**
   Hrabstwa bez pomiarów w `dane.csv` nie występują w funkcji wiarygodności, więc ich rozkład a posteriori $a_j$ jest równy rozkładowi predykcyjnemu z modelu hierarchicznego ($\mathcal{N}(\mu_a, \sigma_a^2)$ w M2 lub $\mathcal{N}(\gamma_0 + \gamma_1 u_j, \sigma_a^2)$ w M3). Dzięki temu predykcję dla nowych hrabstw dostajemy wprost z `idata.posterior["a"]`.

3. **Dlaczego na wykresie $\bar{y}_j$ względem $n_j$ wszystkie skrajne średnie pojawiają się przy małych $n_j$?**
   Średnia z próby w hrabstwie ma wariancję szumu równą $\sigma_y^2 / n_j$. Przy $n_j = 1$ lub $n_j = 2$ pojedynczy nietypowy pomiar silnie przesuwa $\bar{y}_j$ (np. Lac qui Parle $n=2$, Murray $n=1$ czy Rock $n=1$), podczas gdy przy dużych $n_j$ (np. St. Louis $n=100$) błąd losowy próby jest mały i średnie są blisko średniej stanu.

4. **Jak program wykrywa powtórzone `id` między `dane.csv` i `test.csv` oraz odwrotne duplikaty sąsiedztwa?**
   W `dane.py` obiekt `ZestawDanych` tworzy jeden wspólny zbiór `uzyte_id` i przekazuje go przy tworzeniu `Pomiary` kolejno dla `dane.csv` i `test.csv`. W `_wczytaj_sasiedztwo` każda para `(c1, c2)` jest normalizowana do `(min(c1, c2), max(c1, c2))`, dzięki czemu para `(B, A)` po wcześniejszym `(A, B)` jest wykrywana jako duplikat.

---

### Zadanie 2 – Priory, parametryzacja i częściowe łączenie

5. **Dlaczego rozkłady a priori $\mathcal{N}(0, 10^2)$ i $\mathcal{N}^+(0, 10^2)$ nie są w tym modelu „nieinformacyjne”?**
   Modelujemy logarytm stężenia radonu, więc odchylenie standardowe $10$ w skali logarytmicznej przekłada się po eksponencjacji na czynnik $e^{10} \approx 22\,000$. W kontroli predykcyjnej a priori daje to średnie geometryczne od $10^{-10}$ do $10^{9}$ pCi/L i rozpiętość między hrabstwami rzędu $10^{40}$ — to skrajnie nierealistyczne wartości fizyczne.

6. **Skąd bierze się problem „lejka” (funnel) w modelu hierarchicznym i dlaczego pojawia się w wersji scentrowanej?**
   W parametryzacji scentrowanej $a_j \sim \mathcal{N}(\mu_a, \sigma_a^2)$ przy małym $\sigma_a$ wszystkie $a_j$ muszą leżeć bardzo blisko $\mu_a$, więc obszar o dużym zagęszczeniu prawdopodobieństwa ma kształt wąskiej szyjki przy małych $\sigma_a$ i szerokiej czary przy dużych $\sigma_a$. Algorytm NUTS używa jednego globalnego rozmiaru kroku — krok dobrany do szerokiej części jest za duży w wąskiej szyjce i wywołuje rozbieżności.

7. **Dlaczego w Twoim zestawie w M2 wersja scentrowana nie dawała rozbieżności, a w M3 już tak (i nawet `target_accept=0.95` nie pomogło)?**
   W M2 oszacowane $\sigma_a \approx 0.34$ nie jest bardzo małe, a $n^* = \sigma_y^2 / \sigma_a^2 \approx 5.0$ jest zbliżone do mediany liczebności hrabstw ($n_j = 4$). W M3 po dodaniu uranu niewyjaśnione zróżnicowanie między hrabstwami spada do $\sigma_a \approx 0.13$, przez co $n^*$ rośnie do ok. $34.9$ ($n_j \ll n^*$) i szyjka lejka robi się znacznie węższa — w efekcie w M3 scentrowanym przy `ta=0.95` pojawia się 462 rozbieżności i $\hat{R} = 1.31$.

8. **Kiedy parametryzacja scentrowana może być lepsza od niescentrowanej?**
   Wtedy, gdy dane mocno wyznaczają $a_j$ w większości grup, czyli $n_j \gg n^* = \sigma_y^2 / \sigma_a^2$ (waga danych bliska $1$). Wtedy w wersji niescentrowanej $z_j = (a_j - \mu_a)/\sigma_a$ staje się silnie nieliniowo zależne od $\sigma_a$ („odwrócony lejek”), podczas gdy rozkład $a_j$ w wersji scentrowanej jest niemal gaussowski i dobrze wyznaczony.

9. **Jak zinterpretować parametry $\text{ICC}$, $n^*$ oraz $e^\beta$ w modelu M2?**
   - $\text{ICC} = \sigma_a^2 / (\sigma_a^2 + \sigma_y^2) \approx 0.166$: ok. 16.6% całkowitej wariancji resztowej log-stężeń (po uwzględnieniu piętra) przypada na różnice między hrabstwami; jest to też korelacja dwóch domów z tego samego hrabstwa na tym samym piętrze.
   - $n^* = \sigma_y^2 / \sigma_a^2 \approx 5.0$: liczba pomiarów w hrabstwie, przy której waga danych hrabstwa w średniej ważonej a posteriori wynosi dokładnie $1/2$.
   - $e^\beta \approx 0.49$: przy ustalonym hrabstwie mediana (średnia geometryczna) stężenia na parterze stanowi ok. 49% stężenia w piwnicy (w piwnicy stężenie jest ok. 2-krotnie wyższe).

10. **Które hrabstwa są ściągane najsilniej między M1 a M2 i dlaczego?**
    Te, które mają jednocześnie bardzo małą liczbę pomiarów $n_j$ (waga $n_j / (n_j + n^*)$ jest mała) oraz średnią próby daleko od średniej stanu $\mu_a \approx 1.44$: w `k21` są to m.in. Lac qui Parle ($n=2$, zmiana $0.637$), Rock ($n=1$, $0.589$), Watonwan ($n=3$, $0.495$) i Cook ($n=2$, $0.472$).

---

### Zadanie 3 – Uran, zmienne nachylenia i LOO

11. **Jak interpretujemy $2^{\gamma_1}$ w modelu M3 i dlaczego $2^{\gamma_1}$, a nie $e^{\gamma_1}$?**
    Ponieważ $u_j = \log(\text{uran}_j)$, wzrost uranu 2-krotny zwiększa $u_j$ o $\log 2$, więc $\log R$ rośnie o $\gamma_1 \log 2$, a średnia geometryczna $e^{a_j}$ mnoży się przez $e^{\gamma_1 \log 2} = 2^{\gamma_1}$. W `k21` wynosi ono $1.69$ ($[1.50; 1.88]$), czyli dwukrotnie wyższy uran w glebie odpowiada ok. 69% wyższej medianie radonu w domach. (Dla porównania $e^{\gamma_1}$ odpowiadałoby $e$-krotnemu, czyli ~2.72-krotnemu wzrostowi uranu, co trudniej intuicyjnie interpretować).

12. **Jak oszacowałeś, jaką część wariancji między hrabstwami wyjaśnia uran?**
    Porównując wariancję między hrabstwami $\sigma_a^2$ w M2 (bez uranu) i M3 (z uranem): $1 - \sigma_{a,\text{M3}}^2 / \sigma_{a,\text{M2}}^2$. W `k21` daje to medianę $85.8\%$ ($89\%$ przedział $[48.2\%; 99.1\%]$; $\sigma_a$ spada z $0.340$ do $0.130$).

13. **Jak działa parametryzacja niescentrowana w modelu M4 z rozkładem LKJ i czy dane wspierają zmienne nachylenia?**
    `pm.LKJCholeskyCov` zwraca dolnotrójkątny czynnik Cholesky’ego $L$ taki, że $\Sigma = L L^\top$. Mnożąc standaryzowaną macierz $Z \sim \mathcal{N}(0, I)$ przez $L^\top$ (`pt.dot(z, chol.T)`), każdy wiersz otrzymuje korelowane odchylenia $(a_j, \beta_j)$ o kowariancji $\Sigma$. W `k21` parametry wynoszą $\sigma_\beta \approx 0.294$ i $r_{a\beta} \approx 0.055$ z bardzo szerokim przedziałem $[-0.611; 0.714]$ obejmującym zero, a w LOO M4 jest gorszy od M3 ($\Delta\text{ELPD} = -2.96$, prawie $2\times$ większe $p_{\text{LOO}}$). Dane nie wspierają więc zmiennych nachyleń.

14. **Na jakiej podstawie wybrałeś M3, a nie M4, i dlaczego w LOO nie wolno zaglądać do `test.csv`?**
    `test.csv` służy wyłącznie do końcowej, bezstronnej oceny generalizacji — wybór modelu na jego podstawie prowadziłby do przeuczenia wyboru do zbioru testowego. Wyboru dokonano wyłącznie przez PSIS-LOO na danych uczących: M3 ma najwyższe $\text{ELPD} = -850.80$, zerową liczbę obserwacji z $\hat{k} > 0.7$ i najwyższą wagę stackingu ($0.828$).

---

### Zadanie 4 – Kontrola a posteriori, predykcja i `test.csv`

15. **Jak czytać bayesowskie $p$-value w kontroli predykcyjnej a posteriori ($p_{\text{Bayes}} = 0.291$ dla piwnicy i $0.278$ dla parteru)?**
    $p_{\text{Bayes}} = P(T(y_{\text{rep}}) \ge T(y_{\text{obs}}) \mid y_{\text{obs}})$. Wartości bliskie $0.5$ (i dalekie od $0$ czy $1$, np. z przedziału $[0.05, 0.95]$) oznaczają, że replikacje wygenerowane z modelu naturalnie odtwarzają obserwowane odsetki domów powyżej 4 pCi/L — model dobrze opisuje tę własność danych.

16. **Czym różni się średnia geometryczna w piwnicy od średniej arytmetycznej i jak je liczyć w tym modelu?**
    Ponieważ $y = \log R \sim \mathcal{N}(\mu, \sigma_y^2)$, zmienna $R$ ma rozkład lognormalny: średnia geometryczna (i zarazem mediana rozkładu w hrabstwie) wynosi $e^{a_j}$, natomiast średnia arytmetyczna jest większa i wynosi $e^{a_j + \sigma_y^2/2}$ (z powodu skośności prawostronnej rozkładu lognormalnego).

17. **Dlaczego prawdopodobieństwa przekroczenia 4 pCi/L przez nowy dom nie wolno mylić z prawdopodobieństwem, że średnia geometryczna hrabstwa przekracza 4 pCi/L?**
    Średnia geometryczna dotyczy poziomu typowego dla całego hrabstwa i jej niepewność maleje z liczbą pomiarów (wariancja wynika tylko z niepewności $a_j$). Nowy dom ma dodatkowo dużą zmienność między domami $\sigma_y \approx 0.77$: nawet w hrabstwie ze średnią geometryczną poniżej $4$ pCi/L (np. Red Lake lub Wright w tabeli nowych hrabstw) pojedynczy nowy dom w piwnicy ma ok. 49–54% szans na przekroczenie $4$ pCi/L.

18. **Dlaczego prawdopodobieństwo przekroczenia $4$ pCi/L liczy się jako średnią po próbkach z $1 - \Phi((\log 4 - a_j - \beta x)/\sigma_y)$, a z kolei dla średniej geometrycznej podajemy medianę i 89% CI?**
    $P(R_{\text{nowy}} > 4 \mid \text{dane}) = \int P(R_{\text{nowy}} > 4 \mid \theta)\, p(\theta \mid \text{dane})\, d\theta$, czyli jest to z definicji wartość oczekiwana (średnia po próbkach a posteriori) prawdopodobieństwa warunkowego. Z kolei średnia geometryczna w hrabstwie $e^{a_j}$ jest parametrem hrabstwa o skośnym rozkładzie a posteriori, który podsumowujemy medianą i 89% przedziałem kwantylowym (liczonymi po wcześniejszym wykonaniu $\exp(a_j^{(s)})$ dla każdej próbki z osobna).

19. **Dlaczego na `test.csv` model M1 wypada tak źle dla nowych hrabstw (gorzej niż M0 i predykcja naiwna)?**
    W modelu bez łączenia (M1) każde hrabstwo ma niezależny prior $\mathcal{N}(1, 1)$. Hrabstwa z `test.csv` nieobecne w `dane.csv` nie dostają żadnych obserwacji, więc ich $a_j$ pozostaje na tym szerokim, nieinformacyjnym poziomie ze środkiem $1.0$ i odchyleniem $1.0$, zamiast nauczyć się poziomu stanu ($\approx 1.44$) i jego rozrzutu z pozostałych 75 hrabstw.

20. **Dlaczego M3 przewyższa M2 głównie dla nowych hrabstw, a dla znanych różnica jest mała?**
    W znanych hrabstwach wariancja wewnętrzna danych ($n_j$ pomiarów) dostarcza informacji bezpośrednio o $a_j$, więc korekta z uranu niewiele już zmienia (RMSE $0.8034 \to 0.7985$). Dla nowych hrabstw bez pomiarów M2 ma tylko jedną wspólną średnią stanu $\mu_a$ dla wszystkich hrabstw, podczas gdy M3 przewiduje $a_j \approx \gamma_0 + \gamma_1 u_j$ z lokalnego stężenia uranu w glebie, co wyraźnie obniża błąd (RMSE $0.6666 \to 0.6387$, log-gęstość $-1.0600 \to -1.0071$).
