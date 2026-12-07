"""Repository-root Flask entry point.

Run: python run.py
CLI: flask --app run.py db ...
"""
from backend.run import app

if __name__ == "__main__":
    app.run(host="127.0.0.1", port=5000, debug=app.config["DEBUG"])
