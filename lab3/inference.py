import re
from pgmpy.inference import VariableElimination

class QueryEngine:
    def __init__(self, model):
        self.infer = VariableElimination(model)

    def process_queries_from_file(self, filepath):
        with open(filepath, 'r') as f:
            for line in f:
                line = line.strip()

                if not line or line.startswith('#'):
                    continue
                print(f"\nZapytanie: {line}")
                self._answer_query(line)

    def _answer_query(self, line):
        match = re.fullmatch(r" *(P|MAP)\((.*?)(?:\|(.*))?\)", line)
        if not match:
            print("Niepoprawny format zapytania.")
            return

        kind, targets_str, condition_str = match.groups()

        targets = [t.strip() for t in targets_str.split(',')]

        evidence = {}
        if condition_str:
            conditions = condition_str.split(',')
            for condition in conditions:
                if '==' in condition:
                    var, state = condition.split('==')
                    evidence[var.strip()] = state.strip()

        try:
            if kind == "P":
                result = self.infer.query(variables=targets, evidence=evidence, show_progress=False)
                print(result)
            elif kind == "MAP":
                result = self.infer.map_query(variables=targets, evidence=evidence, show_progress=False)
                map_str = ", ".join([f"{k}={v}" for k, v in result.items()])
                print(f"Najbardziej prawdopodobna konfiguracja: {map_str}")
        except Exception as e:
            print(f"Błąd podczas wnioskowania: {e}")

