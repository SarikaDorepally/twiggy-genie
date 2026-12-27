
import certifi
from pymongo import MongoClient

from backend.app.core.config import settings

client = MongoClient(
    settings.mongodb_url,
    tls=True,
    tlsCAFile=certifi.where(),
    serverSelectionTimeoutMS=20000,
    connectTimeoutMS=20000,
    socketTimeoutMS=20000,
)

db = client[settings.database_name]


def check_database_connection():
    client.admin.command("ping")
    return True
