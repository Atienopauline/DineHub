from django.urls import path, include
from rest_framework.routers import DefaultRouter
from .views import RegisterView, login_view, CategoryViewSet, FoodViewSet, OrderViewSet, ReservationViewSet, ReviewViewSet, dashboard_stats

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
    path("", include(router.urls)),
]
