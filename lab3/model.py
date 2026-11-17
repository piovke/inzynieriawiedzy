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