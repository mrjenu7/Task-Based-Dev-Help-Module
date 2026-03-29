from pymongo import MongoClient

# MongoDB connection (local test)
client = MongoClient("mongodb+srv://jenish_db_user:Jenish%40007@cluster0.mfmi6gz.mongodb.net/")

db = client["test_db"]

# Example collection
test_collection = db["test_collection"]

def test_connection():
    try:
        client.admin.command('ping')
        return "MongoDB connected successfully"
    except Exception as e:
        return f"MongoDB connection failed: {e}"