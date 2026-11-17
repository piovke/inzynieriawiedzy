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