"""Development entry point. Run with: python run.py"""

from app.factory import create_app

app = create_app()

if __name__ == "__main__":
    # Local-only development server. Do not expose Flask's development server publicly.
    app.run(host="127.0.0.1", port=5000, debug=True)
