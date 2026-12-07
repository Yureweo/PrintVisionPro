from app import create_app

app = create_app()

if __name__ == "__main__":
    # Debug is controlled by FLASK_DEBUG and remains off by default.
    app.run(host="127.0.0.1", port=5000, debug=app.config["DEBUG"])
