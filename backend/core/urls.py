"""Loads the URL file of every module that is present (core/routes/m1.py ... m5.py)."""
from importlib import import_module
from importlib.util import find_spec

urlpatterns = []
for name in ("m1", "m2", "m3", "m4", "m5"):
    if find_spec(f"core.routes.{name}"):
        urlpatterns += import_module(f"core.routes.{name}").urlpatterns
