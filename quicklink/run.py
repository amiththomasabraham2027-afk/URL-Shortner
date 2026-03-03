"""
QuickLink – Entry point
Run with:
  python run.py
  flask run --debug
  gunicorn "run:app" (production)
"""
import os
from app import create_app

app = create_app(os.getenv("FLASK_ENV", "development"))

if __name__ == "__main__":
    app.run(
        host=os.getenv("HOST", "127.0.0.1"),
        port=int(os.getenv("PORT", 5000)),
        debug=app.config.get("DEBUG", False),
    )
