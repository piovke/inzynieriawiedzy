import csv
import json
import keyword
import re
import pandas as pd

class NetworkDescription:
    def __init__(self, file_path):
        self.file_path = file_path
        self.data = self._load_json()

        self.variables = self.data.get("variables", {})
        self.expert_edges = self.data.get("expert_edges", [])
        self.required_edges = self.data.get("required_edges", [])
        self.forbidden_edges = self.data.get("forbidden_edges", [])
        self.tiers = self.data.get("tiers", [])

        self._validate()


    def _load_json(self):
        try:
            with open(self.file_path, 'r') as f:
                return json.load(f)
        except json.JSONDecodeError as e:
            raise ValueError(f"Niepoprawny plik JSON w linii {e.lineno}: {e.msg}")

    def _validate(self):
        allowed_fields = {"variables", "expert_edges", "required_edges", "forbidden_edges", "tiers"}
        for key in self.data.keys():
            if key == "meta":
                continue
            if key not in allowed_fields:
                raise ValueError(f"Nieznane pole w pliku JSON: '{key}'")

        for var_name, var_data in self.variables.items():
            if not self._is_valid_name(var_name):
                raise ValueError(f"Błąd w 'variables/{var_name}': niepoprawna nazwa zmiennej.")

            states = var_data.get("states", [])
            if len(states) < 2:
                raise ValueError(f"Błąd w 'variables/{var_name}': zmienna z jednym stanem.")

            if len(states) != len(set(states)):
                raise ValueError(f"Błąd w 'variables/{var_name}': powtórzony stan.")

            for state in states:
                if not self._is_valid_name(state):
                    raise ValueError(f"Błąd w 'variables/{var_name}/states': niepoprawna nazwa stanu '{state}'.")

        if self._has_cycle(self.expert_edges):
            raise ValueError("Błąd w 'expert_edges': wykryto cykl.")

    def _is_valid_name(self, name):
        """Sprawdza czy nazwa składa się z liter, cyfr i znaku _, zaczyna się literą i nie jest zakazanym słowem."""

        # Reguła znakowa i początkowa litera
        if not re.match(r"^[a-zA-Z][a-zA-Z0-9_]*$", name):
            return False

        # Nie może być słowem kluczowym Pythona
        if keyword.iskeyword(name):
            return False

        # Nie może być słowem zakazanym
        if name in {"P", "MAP", "atleast", "atmost"}:
            return False

        return True

    def _has_cycle(self, edges):
        """Wykrywa cykle w grafie za pomocą DFS."""

        adj_list = {}
        for u, v in edges:
            if u not in adj_list:
                adj_list[u] = []
            adj_list[u].append(v)

        # 0 = nieodwiedzony, 1 = w trakcie odwiedzania, 2 = odwiedzony
        state = {}

        def dfs(node):
            if state.get(node, 0) == 1:
                return True  # Znaleziony cykl
            if state.get(node, 0) == 2:
                return False

            state[node] = 1
            for neighbor in adj_list.get(node, []):
                if dfs(neighbor):
                    return True
            state[node] = 2
            return False

        for node in list(adj_list.keys()):
            if state.get(node, 0) == 0:
                if dfs(node):
                    return True

        return False


class ProjectData:
    def __init__(self, file_path, network_desc, allow_missing=True):
        self.file_path = file_path
        self.network_desc = network_desc
        self.allow_missing = allow_missing

        self.data = self._load_csv()

        self._validate_data()

    def _load_csv(self):
        with open(self.file_path, 'r') as f:
            reader = csv.reader(f, skipinitialspace=True)
            header = next(reader, None)
            for line_num, row in enumerate(reader, start=2):
                if len(row) != len(header):
                    raise ValueError(f"Błąd w CSV (linia {line_num}): zła liczba pól w wierszu.")

        try:
            return pd.read_csv(self.file_path, skipinitialspace=True)
        except pd.errors.ParserError as e:
            raise ValueError(f"Błąd w formacie pliku CSV: {e}")

    def _validate_data(self):
        expected_columns = set(self.network_desc.variables.keys())
        actual_columns = set(self.data.columns)

        missing_cols = expected_columns - actual_columns
        if missing_cols:
            raise ValueError(f"Błąd w CSV: Brakująca kolumna {missing_cols}.")

        unknown_cols = actual_columns - expected_columns
        if unknown_cols:
            raise ValueError(f"Bląd w CSV: Nieznana kolumna {unknown_cols}.")

        if not self.allow_missing and self.data.isna().any().any():
            raise ValueError("Błąd w CSV: Brak wartości w pliku test.csv.")

        for col in self.data.columns:
            valid_states = set(self.network_desc.variables[col]["states"])
            unique_values = self.data[col].dropna().unique()

            for val in unique_values:
                if val not in valid_states:
                    raise ValueError(f"Błąd w CSV: Nieznany stan '{val}' w zmiennej '{col}'")

    def print_statistics(self):
        """
        Oblicza i wypisuje statystyki (liczbę wierszy, liczbę wierszy w pełni
        obserwowanych i odsetek braków dla każdej zmiennej) do raportu.
        """

        total_rows = len(self.data)
        fully_observed_rows = len(self.data.dropna())

        print(f"Całkowita liczba wierszy: {total_rows}")
        print(f"Liczba wierszy w pełni obserwowanych: {fully_observed_rows}")
        print("Odsetek braków dla każdej zmiennej:")

        for col in self.data.columns:
            missing_count = self.data[col].isna().sum()
            missing_percentage = (missing_count / total_rows) * 100 if total_rows > 0 else 0
            print(f"- {col}: {missing_percentage:.2f}%")