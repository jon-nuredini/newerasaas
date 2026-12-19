"""Explicit test composition root. Never packaged for production."""
from fastapi import FastAPI

from s02.api import install_context_route


def create_test_app(engine, identity):
    app = FastAPI(title="Isolated S02 validation")
    install_context_route(app, engine, identity)
    return app
