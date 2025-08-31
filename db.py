from pymongo import MongoClient
import os

# MongoDB connection
MONGO_URI = os.getenv("MONGO_URI", "mongodb://localhost:27017")
DB_NAME = os.getenv("DB_NAME", "resume_shortlister")

client = MongoClient(MONGO_URI)
db = client[DB_NAME]
collection = db["results"]

def save_result(record: dict):
    """Save processed resume results to MongoDB"""
    result = collection.insert_one(record)
    return str(result.inserted_id)

def get_all_results():
    """Fetch all saved results (history) from MongoDB"""
    results = list(collection.find({}, {"_id": 0}))  # Exclude internal Mongo _id
    return results