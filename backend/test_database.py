import os
from dotenv import load_dotenv
from pymongo import MongoClient

load_dotenv()

uri = os.getenv("MONGODB_URI")
database_name = os.getenv("DATABASE_NAME")

client = MongoClient(uri, serverSelectionTimeoutMS=10000)

try:
    client.admin.command("ping")
    print("MongoDB connected successfully!")

    db = client[database_name]
    print("Database:", db.name)

except Exception as e:
    print("MongoDB connection failed:", e)

finally:
    client.close()