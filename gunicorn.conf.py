"""gunicorn settings that are not worth putting on the command line (picked up automatically from this directory)."""


def post_fork(server, worker):
    """Start building the application in the worker, right after the fork (see wsgi.py for why not earlier)."""
    from wsgi import app

    app.start()
