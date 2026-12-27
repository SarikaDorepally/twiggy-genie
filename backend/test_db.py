from dotenv import load_dotenv
load_dotenv()

from backend.app.db.mongo import check_database_connection, db

if __name__ == "__main__":
    check_database_connection()
    print("MongoDB connected successfully!")
    print(f"Database selected: {db.name}")
