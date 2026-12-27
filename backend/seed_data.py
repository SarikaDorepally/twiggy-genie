
import json
from pathlib import Path

from pymongo import ReplaceOne
from backend.app.db.mongo import db


PROJECT_ROOT = Path(__file__).resolve().parent.parent
DATASET_DIR = PROJECT_ROOT / "dataset"


def load_json(filename):
    file_path = DATASET_DIR / filename

    with open(file_path, "r", encoding="utf-8") as file:
        return json.load(file)


def import_collection(collection_name, filename):
    records = load_json(filename)

    if not records:
        print(f"No records found in {filename}")
        return

    collection = db[collection_name]

    operations = [
        ReplaceOne({"id": record["id"]}, record, upsert=True)
        for record in records
    ]

    result = collection.bulk_write(operations)

    print(f"{collection_name}:")
    print(f"  Records in dataset: {len(records)}")
    print(f"  Inserted: {result.upserted_count}")
    print(f"  Updated: {result.modified_count}")


def main():
    print("Starting Twiggy Genie dataset import...")

    import_collection("restaurants", "restaurants.json")
    import_collection("dishes", "dishes.json")

    print("\nDataset import completed!")

    print("Total restaurants:", db["restaurants"].count_documents({}))
    print("Total dishes:", db["dishes"].count_documents({}))


if __name__ == "__main__":
    main()
