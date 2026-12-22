from django.contrib import admin

from . import models

for m in (models.User, models.Customer, models.ScrapCollector, models.CollectionHub, models.AdminProfile, models.HubCollector,
          models.PickupRequest, models.CollectorAssignment, models.Payment, models.RequestStatusLog, models.RequestItem,
          models.RequestPhoto, models.ScrapMaterial, models.HubInventory, models.MaterialRate):
    admin.site.register(m)
