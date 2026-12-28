import certifi

from pymongo import MongoClient
from app.config import get_settings

settings = get_settings()


client = MongoClient(
    settings.mongodb_uri.get_secret_value(),
    serverSelectionTimeoutMS=10000,
    connectTimeoutMS=10000,
    tlsCAFile=certifi.where(),
)


db = client[settings.mongodb_database]


def get_collection(name: str):
    return db[name]


def test_connection():
    result = client.admin.command("ping")
    return result.get("ok") == 1


def close_connection():
    client.close()
