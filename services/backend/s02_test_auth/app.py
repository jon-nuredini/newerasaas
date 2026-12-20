"""Explicit test composition root. Never packaged for production."""
from fastapi import FastAPI

from s02.api import install_context_route, install_record_routes
from s04.observability import install_observability
from .entitlements import MockEntitlementEvaluator


def create_test_app(engine, identity, entitlements=None, *, lifespan=None):
    app = FastAPI(title="Isolated S02 validation", lifespan=lifespan)
    install_observability(app)
    install_context_route(app, engine, identity)
    install_record_routes(app, engine, identity, entitlements or MockEntitlementEvaluator())
    return app
