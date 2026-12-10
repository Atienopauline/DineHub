from django.urls import include, path
from rest_framework.routers import DefaultRouter
from .views import (
    CategoryViewSet,
    FoodViewSet,
    OrderViewSet,
    RegisterView,
    ReservationViewSet,
    ReviewViewSet,
    dashboard_stats,
    login_view,
    mpesa_callback,
)

router = DefaultRouter()
router.register("categories", CategoryViewSet)
router.register("foods", FoodViewSet)
router.register("orders", OrderViewSet, basename="orders")
router.register("reservations", ReservationViewSet, basename="reservations")
router.register("reviews", ReviewViewSet, basename="reviews")

urlpatterns = [
    path("register/", RegisterView.as_view()),
    path("login/", login_view),
    path("dashboard-stats/", dashboard_stats),
    path("payments/mpesa/callback/", mpesa_callback, name="mpesa-callback"),
    path("", include(router.urls)),
]