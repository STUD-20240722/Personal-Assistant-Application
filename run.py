"""Development entry point. Run with: python run.py"""

from app.factory import create_app

app = create_app()

if __name__ == "__main__":
    # The local scheduler persists due event reminders and rechecks budget alerts.
    app.extensions["time_scheduler"].start()
    try:
        # Keep one scheduler thread in debug mode (the Flask reloader would spawn two).
        app.run(host="127.0.0.1", port=5000, debug=True, use_reloader=False)
    finally:
        app.extensions["time_scheduler"].stop()
