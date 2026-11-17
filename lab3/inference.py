import re
from pgmpy.inference import VariableElimination

class QueryEngine:
    def __init__(self, model):
        self.model = model
        self.infer = VariableElimination(model)

    def process_queries_from_file(self, filepath):
        with open(filepath, 'r') as f:
            for line in f:
                line = line.split('#')[0].strip()

                if not line or line.startswith('#'):
                    continue
                print(f"\nZapytanie: {line}")
                self._answer_query(line)

    def _answer_query(self, line):
        match = re.fullmatch(r" *(P|MAP)\((.*?)(?:\|(.*))?\)", line)
        if not match:
            raise ValueError(f"Niepoprawny format zapytania: {line}")

        kind, targets_str, condition_str = match.groups()

        targets = [t.strip() for t in targets_str.split(',')]
        for t in targets:
            if t not in self.model.nodes():
                raise ValueError(f"Błąd w zapytaniu: nieznana zmienna '{t}'")

        evidence = {}
        if condition_str:
            conditions = condition_str.split(',')
            for condition in conditions:
                if '==' not in condition:
                    raise ValueError(f"Błąd w zapytaniu: niepoprawny warunek '{condition.strip()}'")
                var, state = condition.split('==')
                var, state = var.strip(), state.strip()

                if var not in self.model.nodes():
                    raise ValueError(f"Błąd w zapytaniu: nieznana zmienna '{var}'")
                if state not in self.model.states[var]:
                    raise ValueError(f"Błąd w zapytaniu: nieznany stan '{state}' zmiennej '{var}'")
                if var in targets:
                    raise ValueError(f"Błąd w zapytaniu: zmienna '{var}' jest jednocześnie celem i warunkiem")

                evidence[var] = state

        try:
            if kind == "P":
                result = self.infer.query(variables=targets, evidence=evidence, show_progress=False)
                print(result)
            elif kind == "MAP":
                dist = self.infer.query(variables=targets, evidence=evidence, show_progress=False)
                result = self.infer.map_query(variables=targets, evidence=evidence, show_progress=False)
                prob = dist.get_value(**result)
                map_str = ", ".join([f"{k}={v}" for k, v in result.items()])
                print(f"Najbardziej prawdopodobna konfiguracja: {map_str} (P={prob:.3f})")
        except Exception as e:
            print(f"Błąd podczas wnioskowania: {e}")

    def show_reasoning_examples(self):
        print("\n1. Rozumowanie przyczynowe (od przyczyn D, I do skutku G):")
        print("P(G) bez obserwacji:")
        print(self.infer.query(["G"], show_progress=False))
        print("P(G | D=Hard):")
        print(self.infer.query(["G"], evidence={"D": "Hard"}, show_progress=False))
        print("P(G | D=Easy, I=Intelligent):")
        print(self.infer.query(["G"], evidence={"D": "Easy", "I": "Intelligent"}, show_progress=False))

        print("\n2. Rozumowanie diagnostyczne (od skutku G do przyczyny I):")
        print("P(I) bez obserwacji:")
        print(self.infer.query(["I"], show_progress=False))
        print("P(I | G=C):")
        print(self.infer.query(["I"], evidence={"G": "C"}, show_progress=False))
        print("P(I | G=A):")
        print(self.infer.query(["I"], evidence={"G": "A"}, show_progress=False))

        print("\n3. Explaining away (wspólny skutek D -> G <- I):")
        print("P(I | G=C) [sama słaba ocena obniża szansę na wysokie zdolności]:")
        print(self.infer.query(["I"], evidence={"G": "C"}, show_progress=False))
        print("P(I | G=C, D=Hard) [trudny kurs wyjaśnia ocenę C, więc szansa na I=Intelligent rośnie]:")
        print(self.infer.query(["I"], evidence={"G": "C", "D": "Hard"}, show_progress=False))

    def check_d_separation(self):
        triples = [
            ("L", "D", "G", "Easy", "A", "Łańcuch D -> G -> L"),
            ("S", "G", "I", "Good", "Intelligent", "Rozwidlenie G <- I -> S"),
            ("I", "D", "G", "Hard", "C", "V-struktura (kolider) D -> G <- I"),
        ]

        for target, other, cond, other_val, cond_val, desc in triples:
            print(f"\n--- {desc}: badanie pary ({target}, {other}) względem {cond} ---")

            dconn_empty = self.model.is_dconnected(target, other)
            print(f"is_dconnected('{target}', '{other}', observed=[]) = {dconn_empty}")
            p_base = self.infer.query([target], show_progress=False).values
            p_given_other = self.infer.query([target], evidence={other: other_val}, show_progress=False).values
            print(f"  P({target}) = {np.round(p_base, 4)}")
            print(f"  P({target} | {other}={other_val}) = {np.round(p_given_other, 4)}")

            dconn_cond = self.model.is_dconnected(target, other, observed=[cond])
            print(f"is_dconnected('{target}', '{other}', observed=['{cond}']) = {dconn_cond}")
            p_cond = self.infer.query([target], evidence={cond: cond_val}, show_progress=False).values
            p_cond_other = self.infer.query(
                [target], evidence={cond: cond_val, other: other_val}, show_progress=False
            ).values
            print(f"  P({target} | {cond}={cond_val}) = {np.round(p_cond, 4)}")
            print(f"  P({target} | {cond}={cond_val}, {other}={other_val}) = {np.round(p_cond_other, 4)}")