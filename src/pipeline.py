"""Run every step in order: python -m src.pipeline"""
from src import ab_test, export_tableau, forecast, generate_data, load

if __name__ == "__main__":
    print("1/5 Generating events and check-ins...")
    generate_data.main()
    print("\n2/5 Loading into SQLite and checking the data...")
    load.main()
    print("\n3/5 Training the turnout forecast...")
    forecast.main()
    print("\n4/5 Analyzing the promo A/B test...")
    ab_test.main()
    print("\n5/5 Exporting CSVs for Tableau...")
    export_tableau.main()
