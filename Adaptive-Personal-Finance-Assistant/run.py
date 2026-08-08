"""Entry point — run with: python run.py"""

import os
from app import create_app
from app.ml.classifier import train_if_models_missing

# Auto-train NLP models if missing (handles fresh clones)
train_if_models_missing(verbose=True)

app = create_app(os.environ.get("FLASK_ENV", "development"))

if __name__ == "__main__":
    app.run(host="0.0.0.0", port=5000, debug=app.config["DEBUG"])
