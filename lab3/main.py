import sys
from dataset import NetworkDescription, ProjectData
from model import BayesianModelBuilder
from inference import QueryEngine

def main():
    json_path = "przyklad/opis.json"
    csv_path = "przyklad/dane.csv"
    test_csv_path = "przyklad/test.csv"
    queries_path = "przyklad/zapytania.txt"

    try:
        print(f"Wczytywawnie opisu z: {json_path}...")
        desc = NetworkDescription(json_path)
        print("Opis wczytany poprawnie.")

        print(f"\nWczytywanie danycch z: {csv_path}...")
        dataset = ProjectData(csv_path, desc)
        print("Dane wczytane poprawnie.\n")
        dataset.print_statistics()

        test_dataset = ProjectData(test_csv_path, desc, allow_missing=False)

        print("\n--- BUDOWA I TRENING SIECI ---")
        builder = BayesianModelBuilder(desc, dataset)
        builder.build_structure()  # Krok 1: Struktura
        builder.train_parameters_mle()  # Krok 2: Uczenie MLE
        builder.analyze_largest_cpd()  # Krok 3: Analiza raportowa

        print("\n--- WNIOSKOWANIE Z PLIKU ZAPYTANIA.TXT ---")
        engine = QueryEngine(builder.model)
        engine.process_queries_from_file(queries_path)

        print("\n--- OCENA MODELU NA TEST.CSV (ZADANIE 4.4) ---")
        builder.evaluate_models(test_dataset)

        print("\n--- PRZYKŁADY ROZUMOWANIA (ZADANIE 4.4) ---")
        engine.show_reasoning_examples()

        print("\n--- BADANIE D-SEPARACJI (ZADANIE 4.4) ---")
        engine.check_d_separation()


    except ValueError as e:
        print(f"Błąd: {e}.")
        sys.exit(1)



if __name__ == "__main__":
    main()