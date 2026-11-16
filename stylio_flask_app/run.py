from __init__ import create_app
from queue_manager import start_queue_manager

app = create_app()
queue_thread = start_queue_manager(app)

if __name__ == "__main__":
    app.run(debug=True)