from django.urls import path

from ..views import collector as c

urlpatterns = [
    # Scrap collector
    path("collector/", c.dashboard, name="collector_dashboard"),
    path("collector/pickups/", c.pickups, name="collector_pickups"),
    path("collector/pickups/<int:pk>/", c.pickup_detail, name="collector_pickup_detail"),
    path("collector/pickups/<int:pk>/on-the-way/", c.on_the_way, name="collector_on_the_way"),
    path("collector/pickups/<int:pk>/collected/", c.collected, name="collector_collected"),
    path("collector/pickups/<int:pk>/done/", c.mark_done, name="collector_done"),
    path("collector/pickups/<int:pk>/submit/", c.submit_to_hub, name="collector_submit"),
    path("collector/availability/", c.toggle_availability, name="collector_availability"),
    path("collector/history/", c.history, name="collector_history"),
]
