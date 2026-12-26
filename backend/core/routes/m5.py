from django.urls import path

from ..views import manage as a

urlpatterns = [
    # Administrator
    path("manage/", a.dashboard, name="admin_dashboard"),
    path("manage/hubs/", a.hubs, name="admin_hubs"),
    path("manage/hubs/<int:hub_id>/respond/", a.respond_hub, name="admin_respond_hub"),
    path("manage/users/", a.users, name="admin_users"),
    path("manage/users/<int:user_id>/toggle/", a.toggle_user, name="admin_toggle_user"),
    path("manage/materials/", a.materials, name="admin_materials"),
    path("manage/materials/save/", a.material_save, name="admin_material_add"),
    path("manage/materials/<int:pk>/save/", a.material_save, name="admin_material_edit"),
    path("manage/materials/<int:pk>/delete/", a.material_delete, name="admin_material_delete"),
    path("manage/requests/", a.requests_list, name="admin_requests"),
    path("manage/requests/<int:pk>/", a.request_detail, name="admin_request_detail"),
]
