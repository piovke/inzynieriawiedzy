import numpy as np
from pgmpy.models import DiscreteBayesianNetwork
from pgmpy.parameter_estimator import DiscreteMLE

class BayesianModelBuilder:
    def __init__(self, network_desc, project_data):
        self.network_desc = network_desc
        self.data = project_data.data
        self.states = {var: data["states"] for var, data in self.network_desc.variables.items()}
        self.model = DiscreteBayesianNetwork()

    def build_structure(self):
        self.model.add_nodes_from(self.states.keys())
        self.model.add_edges_from(self.network_desc.expert_edges)
        print("Struktura sieci została zbudowana.")

    def train_parameters_mle(self):
        mle_estimator = DiscreteMLE(state_names=self.states)

        self.model.fit(
            self.data,
            estimator=mle_estimator
        )
        print("Parametry MLE zostały wytrenowane.")

    def analyze_largest_cpd(self):
        cpds = self.model.get_cpds()

        largest_cpd = cpds[0]
        max_size = np.prod(cpds[0].cardinality)

        for cpd in cpds:
            size = np.prod(cpd.cardinality)
            if size > max_size:
                max_size = size
                largest_cpd = cpd

        print(f"\nNajwiększa tablica CPD należy do zmiennej: '{largest_cpd.variable}'.")
        print(f"Liczba komórek w tej tablicy: {max_size}")
        print("Podgląd tablicy:")
        print(largest_cpd)

        parents = largest_cpd.variables[1:]
        if not parents:
            print("Zmienna nie posiada rodziców.")
            return

        family = [largest_cpd.variable] + parents
        family_data = self.data.dropna(subset=family)

        total_parent_configs = np.prod(largest_cpd.cardinality[1:])
        observed_parent_configs = len(family_data.drop_duplicates(subset=parents))
        unobserved = total_parent_configs - observed_parent_configs

        print(f"\nLiczba konfiguracji rodziców bez ani jednego wiersza w danych: {unobserved}")
        num_states = largest_cpd.cardinality[0]
        print(f"Gdy brakuje danych dla konfiguracji rodziców, biblioteka wpisuje rozkład jednostajny (1/{num_states} = {1/num_states:.4f}).")

    def _evaluate_single_model(self, model, test_df):
        num_rows = len(test_df)
        row_probs = np.ones(num_rows, dtype=float)

        for cpd in model.get_cpds():
            indices = tuple(
                test_df[v].map({s: i for i, s in enumerate(cpd.state_names[v])}).to_numpy()
                for v in cpd.variables
            )
            row_probs *= cpd.values[indices]

        zero_prob_rows = int(np.sum(row_probs == 0))
        mean_log_prob = float(np.mean(np.log(np.maximum(row_probs, 1e-10))))

        g_states = self.states["G"]
        g_cpds = [cpd for cpd in model.get_cpds() if "G" in cpd.variables]
        scores = np.zeros((len(g_states), num_rows), dtype=float)

        for idx, g_state in enumerate(g_states):
            temp_df = test_df.copy()
            temp_df["G"] = g_state
            prob_g = np.ones(num_rows, dtype=float)
            for cpd in g_cpds:
                indices = tuple(
                    temp_df[v].map({s: i for i, s in enumerate(cpd.state_names[v])}).to_numpy()
                    for v in cpd.variables
                )
                prob_g *= cpd.values[indices]
            scores[idx] = prob_g

        predicted_g = [g_states[i] for i in np.argmax(scores, axis=0)]
        accuracy = float(np.mean(test_df["G"].to_numpy() == predicted_g))

        return mean_log_prob, zero_prob_rows, accuracy

    def evaluate_models(self, test_dataset):
        test_df = test_dataset.data

        # 1. Model z grafem eksperckim
        mle_log_p, mle_zeros, mle_acc = self._evaluate_single_model(self.model, test_df)

        # 2. Model bez krawędzi (zmienne niezależne)
        empty_model = DiscreteBayesianNetwork()
        empty_model.add_nodes_from(self.states.keys())
        empty_model.fit(self.data, estimator=DiscreteMLE(state_names=self.states))
        empty_log_p, empty_zeros, empty_acc = self._evaluate_single_model(empty_model, test_df)

        # 3. Klasyfikator zawsze wskazujący najczęstszą ocenę w danych uczących
        most_frequent_g = self.data["G"].dropna().mode()[0]
        majority_acc = float(np.mean(test_df["G"] == most_frequent_g))

        print(
            f"Model ekspercki (MLE): średni log P = {mle_log_p:.4f}, wiersze z P=0: {mle_zeros}, trafność G = {mle_acc:.3f}")
        print(
            f"Model bez krawędzi:    średni log P = {empty_log_p:.4f}, wiersze z P=0: {empty_zeros}, trafność G = {empty_acc:.3f}")
        print(f"Klasyfikator większościowy (zawsze G='{most_frequent_g}'): trafność G = {majority_acc:.3f}")