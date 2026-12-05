from decimal import Decimal
from django.contrib.auth import authenticate
from django.contrib.auth.models import User
from django.db import transaction
from rest_framework import generics, permissions, status, viewsets
from rest_framework.authtoken.models import Token
from rest_framework.decorators import api_view, permission_classes, action
from rest_framework.permissions import AllowAny, IsAuthenticated, IsAdminUser
from rest_framework.response import Response
from .models import Category, FoodItem, Order, OrderItem, Reservation, Review
from .serializers import (RegisterSerializer, UserSerializer, CategorySerializer,
    FoodSerializer, OrderSerializer, ReservationSerializer, ReviewSerializer)

class RegisterView(generics.CreateAPIView):
    queryset = User.objects.all()
    serializer_class = RegisterSerializer
    permission_classes = [AllowAny]

@api_view(["POST"])
@permission_classes([AllowAny])
def login_view(request):
    user = authenticate(username=request.data.get("username"), password=request.data.get("password"))
    if not user:
        return Response({"detail": "Invalid username or password."}, status=400)
    token, _ = Token.objects.get_or_create(user=user)
    return Response({"token": token.key, "user": UserSerializer(user).data, "is_staff": user.is_staff})

class CategoryViewSet(viewsets.ReadOnlyModelViewSet):
    queryset = Category.objects.all().order_by("name")
    serializer_class = CategorySerializer

class FoodViewSet(viewsets.ModelViewSet):
    queryset = FoodItem.objects.select_related("category").all().order_by("-is_featured", "name")
    serializer_class = FoodSerializer
    def get_permissions(self):
        if self.action in ["list", "retrieve"]:
            return [AllowAny()]
        return [IsAdminUser()]

class OrderViewSet(viewsets.ModelViewSet):
    serializer_class = OrderSerializer
    permission_classes = [IsAuthenticated]
    http_method_names = ["get", "post", "patch", "head", "options"]

    def get_queryset(self):
        if self.request.user.is_staff:
            return Order.objects.prefetch_related("items").all().order_by("-created_at")
        return Order.objects.filter(customer=self.request.user).prefetch_related("items").order_by("-created_at")

    @transaction.atomic
    def create(self, request, *args, **kwargs):
        lines = request.data.get("items", [])
        if not lines:
            return Response({"detail": "Your cart is empty."}, status=400)
        order = Order.objects.create(
            customer=request.user,
            full_name=request.data.get("full_name", request.user.username),
            phone=request.data.get("phone", ""),
            delivery_address=request.data.get("delivery_address", ""),
            fulfilment=request.data.get("fulfilment", "PICKUP"),
            payment_method=request.data.get("payment_method", "CASH"),
        )
        total = Decimal("0.00")
        for line in lines:
            try:
                food = FoodItem.objects.get(pk=line["food_id"], is_available=True)
                quantity = max(1, int(line.get("quantity", 1)))
            except (FoodItem.DoesNotExist, KeyError, ValueError, TypeError):
                raise ValueError("One of the selected food items is unavailable.")
            price = food.price
            OrderItem.objects.create(order=order, food=food, quantity=quantity,
                unit_price=price, customizations=line.get("customizations", ""))
            total += price * quantity
        order.total = total
        order.save()
        return Response(OrderSerializer(order).data, status=201)

    def get_permissions(self):
        if self.action in ["partial_update", "update", "destroy"] and not self.request.user.is_staff:
            return [IsAdminUser()]
        return [IsAuthenticated()]

class ReservationViewSet(viewsets.ModelViewSet):
    serializer_class = ReservationSerializer
    permission_classes = [IsAuthenticated]
    http_method_names = ["get", "post", "patch", "head", "options"]
    def get_queryset(self):
        qs = Reservation.objects.all().order_by("-created_at")
        return qs if self.request.user.is_staff else qs.filter(customer=self.request.user)
    def perform_create(self, serializer):
        serializer.save(customer=self.request.user)

class ReviewViewSet(viewsets.ModelViewSet):
    serializer_class = ReviewSerializer
    permission_classes = [IsAuthenticated]
    http_method_names = ["get", "post", "head", "options"]
    def get_queryset(self):
        return Review.objects.select_related("food", "customer").all().order_by("-created_at")
    def perform_create(self, serializer):
        rating = serializer.validated_data["rating"]
        if rating < 1 or rating > 5:
            raise ValueError("Rating must be between 1 and 5.")
        serializer.save(customer=self.request.user)

@api_view(["GET"])
@permission_classes([IsAuthenticated])
def dashboard_stats(request):
    if not request.user.is_staff:
        return Response({"detail": "Admin access required."}, status=403)
    orders = Order.objects.all()
    return Response({
        "orders": orders.count(),
        "pending": orders.filter(status="PENDING").count(),
        "revenue": str(sum((o.total for o in orders.filter(payment_status="PAID")), Decimal("0.00"))),
        "reservations": Reservation.objects.count(),
        "customers": User.objects.filter(is_staff=False).count(),
    })
