"""Managed process entry point; every session opens the same product database."""
from api import create_app
app = create_app()
