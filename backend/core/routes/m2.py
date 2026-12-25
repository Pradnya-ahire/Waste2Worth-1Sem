from django.urls import include, path

from ..views import customer as cu

urlpatterns = [
    # Customer
    path("customer/", cu.dashboard, name="customer_dashboard"),
    path("customer/rates/", cu.rates, name="customer_rates"),
    path("customer/new/", cu.new_request, name="customer_new_request"),
    path("customer/requests/", cu.my_requests, name="customer_requests"),
    path("customer/requests/<int:pk>/", cu.request_detail, name="customer_request_detail"),

    # Read-only API used by the new-request page
    path("api/", include("core.api_urls")),
]
