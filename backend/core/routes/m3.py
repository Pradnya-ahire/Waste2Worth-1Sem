from django.urls import path

from ..views import hub as h

urlpatterns = [
    # Collection hub
    path("hub/", h.dashboard, name="hub_dashboard"),
    path("hub/requests/", h.requests_list, name="hub_requests"),
    path("hub/requests/<int:pk>/", h.request_detail, name="hub_request_detail"),
    path("hub/requests/<int:pk>/approve/", h.approve_request, name="hub_approve"),
    path("hub/requests/<int:pk>/reject/", h.reject_request, name="hub_reject"),
    path("hub/collectors/", h.collectors, name="hub_collectors"),
    path("hub/collectors/association/<int:assoc_id>/", h.respond_collector, name="hub_respond_collector"),
    path("hub/collectors/<int:user_id>/availability/", h.toggle_availability, name="hub_toggle_availability"),
    path("hub/assignments/", h.assignments, name="hub_assignments"),
    path("hub/assignments/assign/", h.assign_now, name="hub_assign_all"),
    path("hub/assignments/<int:pk>/assign/", h.assign_now, name="hub_assign_one"),
    path("hub/assignments/<int:pk>/reassign/", h.reassign, name="hub_reassign"),
    path("hub/verify/", h.verify, name="hub_verify"),
    path("hub/verify/<int:pk>/complete/", h.complete, name="hub_complete"),
    path("hub/inventory/", h.inventory, name="hub_inventory"),
]
