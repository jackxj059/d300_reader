from django.urls import include, path
from rest_framework.routers import SimpleRouter

from .views import StatusViewSet


router = SimpleRouter()
router.register("status", StatusViewSet, basename="status")

urlpatterns = [
    path("d300_reader/", include(router.urls)),
]
