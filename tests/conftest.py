import runpy

import pytest


@pytest.fixture(scope="session")
def app():
    """
    Load the Flask application from root app.py.
    """
    module = runpy.run_path(
        "app.py"
    )

    flask_app = module["app"]

    flask_app.config.update(
        TESTING=True,
        WTF_CSRF_ENABLED=False,
    )

    yield flask_app


@pytest.fixture()
def client(app):
    """
    Return the Flask test client.
    """
    return app.test_client()