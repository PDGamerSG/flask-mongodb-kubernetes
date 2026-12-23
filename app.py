from flask import Flask, request, jsonify
from pymongo import MongoClient
from datetime import datetime
import os

app = Flask(__name__)

# Username and password are empty when running locally without authentication
client = MongoClient(
    os.environ.get("MONGODB_URI", "mongodb://localhost:27017/"),
    username=os.environ.get("MONGO_USERNAME"),
    password=os.environ.get("MONGO_PASSWORD"),
    authSource="flask_db",
    serverSelectionTimeoutMS=5000,
)
db = client.flask_db
collection = db.data


@app.route("/")
def index():
    return f"Welcome to the Flask app! The current time is: {datetime.now()}"


@app.route("/data", methods=["GET", "POST"])
def data():
    if request.method == "POST":
        new_data = request.get_json()
        if not isinstance(new_data, dict):
            return jsonify({"error": "Please send a JSON object"}), 400
        collection.insert_one(new_data)
        return jsonify({"status": "Data inserted"}), 201

    all_data = list(collection.find({}, {"_id": 0}))
    return jsonify(all_data), 200


if __name__ == "__main__":
    app.run(host="0.0.0.0", port=5000)
