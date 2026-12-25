from django.urls import path

from . import api

urlpatterns = [
    path("rates/", api.rates, name="api_rates"),
    path("hubs/", api.hubs, name="api_hubs"),
]
