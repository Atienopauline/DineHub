import base64
import json
import re
from datetime import datetime
from decimal import Decimal

import requests
from django.conf import settings
from django.contrib.auth import authenticate
from django.contrib.auth.models import User
from django.db import transaction
from django.views.decorators.csrf import csrf_exempt
from rest_framework import generics, viewsets
from rest_framework.authtoken.models import Token
from rest_framework.decorators import action, api_view, permission_classes
from rest_framework.permissions import AllowAny, IsAdminUser, IsAuthenticated
from rest_framework.response import Response

from .models import Category, FoodItem, Order, OrderItem, Reservation, Review
from .serializers import (
    CategorySerializer,
    FoodSerializer,
    OrderSerializer,
    RegisterSerializer,
    ReservationSerializer,
    ReviewSerializer,
    UserSerializer,
)


def normalize_kenyan_phone(phone: str) -> str | None:
    """Normalize 07..., 01..., +254..., or 254... to 2547XXXXXXXX / 2541XXXXXXXX."""
    digits = re.sub(r"\D", "", phone or "")
    if digits.startswith("254") and len(digits) == 12:
        return digits
    if digits.startswith("0") and len(digits) == 10:
        return "254" + digits[1:]
    if len(digits) == 9 and digits.startswith(("7", "1")):
        return "254" + digits
    return None


def _mpesa_base_url() -> str:
    env = getattr(settings, "MPESA_ENVIRONMENT", "sandbox").lower()
    if env == "production":
        return "https://api.safaricom.co.ke"
    return "https://sandbox.safaricom.co.ke"


def get_mpesa_access_token() -> str:
    """Fetch a fresh OAuth bearer token directly from Daraja."""
    auth_url = f"{_mpesa_base_url()}/oauth/v1/generate?grant_type=client_credentials"
    res = requests.get(
        auth_url,
        auth=(settings.MPESA_CONSUMER_KEY, settings.MPESA_CONSUMER_SECRET),
        timeout=15,
    )
    res.raise_for_status()
    token = res.json().get("access_token")
    if not token:
        raise RuntimeError(f"Failed to obtain M-Pesa access token: {res.text}")
    return token


def stk_push_direct(phone: str, amount: int, account_reference: str, transaction_desc: str) -> dict:
    """Initiate M-Pesa Express (STK Push) directly against Daraja."""
    access_token = get_mpesa_access_token()
    shortcode = str(getattr(settings, "MPESA_EXPRESS_SHORTCODE", settings.MPESA_SHORTCODE))
    passkey = settings.MPESA_PASSKEY
    timestamp = datetime.now().strftime("%Y%m%d%H%M%S")
    password = base64.b64encode(f"{shortcode}{passkey}{timestamp}".encode("utf-8")).decode("utf-8")

    transaction_type = getattr(settings, "MPESA_TRANSACTION_TYPE", "CustomerPayBillOnline")
    callback_url = getattr(
        settings,
        "MPESA_CALLBACK_URL",
        "https://name-train-diffusion.ngrok-free.dev/payments/mpesa/callback/",
    )

    stk_url = f"{_mpesa_base_url()}/mpesa/stkpush/v1/processrequest"
    payload = {
        "BusinessShortCode": shortcode,
        "Password": password,
        "Timestamp": timestamp,
        "TransactionType": transaction_type,
        "Amount": amount,
        "PartyA": phone,
        "PartyB": shortcode,
        "PhoneNumber": phone,
        "CallBackURL": callback_url,
        "AccountReference": account_reference,
        "TransactionDesc": transaction_desc,
    }
    headers = {
        "Authorization": f"Bearer {access_token}",
        "Content-Type": "application/json",
    }

    res = requests.post(stk_url, json=payload, headers=headers, timeout=15)
    res.raise_for_status()
    return res.json()


class RegisterView(generics.CreateAPIView):
    queryset = User.objects.all()
    serializer_class = RegisterSerializer
    permission_classes = [AllowAny]


@api_view(["POST"])
@permission_classes([AllowAny])
def login_view(request):
    user = authenticate(
        username=request.data.get("username"),
        password=request.data.get("password"),
    )
    if not user:
        return Response({"detail": "Invalid username or password."}, status=400)
    token, _ = Token.objects.get_or_create(user=user)
    return Response({
        "token": token.key,
        "user": UserSerializer(user).data,
        "is_staff": user.is_staff,
    })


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

        payment_method = request.data.get("payment_method", "CASH")
        phone = normalize_kenyan_phone(request.data.get("phone", ""))
        if payment_method == "MPESA" and not phone:
            return Response({"detail": "Valid Kenyan phone number is required for M-Pesa."}, status=400)

        order = Order.objects.create(
            customer=request.user,
            full_name=request.data.get("full_name", request.user.username),
            phone=phone or request.data.get("phone", ""),
            delivery_address=request.data.get("delivery_address", ""),
            fulfilment=request.data.get("fulfilment", "PICKUP"),
            payment_method=payment_method,
            payment_status="PENDING",
        )
        total = Decimal("0.00")
        for line in lines:
            try:
                food = FoodItem.objects.get(pk=line["food_id"], is_available=True)
                quantity = max(1, int(line.get("quantity", 1)))
            except (FoodItem.DoesNotExist, KeyError, ValueError, TypeError):
                transaction.set_rollback(True)
                return Response({"detail": "One of the selected food items is unavailable."}, status=400)

            price = food.price
            OrderItem.objects.create(
                order=order,
                food=food,
                quantity=quantity,
                unit_price=price,
                customizations=line.get("customizations", ""),
            )
            total += price * quantity

        order.total = total
        order.save(update_fields=["total"])

        response_data = OrderSerializer(order).data
        print(request.data)
        if payment_method == "MPESA":
            stk_result = self._trigger_stk_push(order, phone)
            response_data["mpesa"] = stk_result
            print(stk_result)

        return Response(response_data, status=201)

    @action(detail=True, methods=["post"], url_path="pay-mpesa")
    def pay_mpesa(self, request, pk=None):
        """Trigger or retry an STK Push for an existing unpaid order."""
        order = self.get_object()
        if order.payment_status == "PAID":
            return Response({"detail": "Order is already paid."}, status=400)

        phone = normalize_kenyan_phone(request.data.get("phone") or order.phone)
        if not phone:
            return Response({"detail": "Valid Kenyan phone number is required (e.g., 2547XXXXXXXX)."}, status=400)

        order.phone = phone
        order.payment_method = "MPESA"
        order.save(update_fields=["phone", "payment_method"])

        stk_result = self._trigger_stk_push(order, phone)
        return Response({"order": OrderSerializer(order).data, "mpesa": stk_result})

    def _trigger_stk_push(self, order: Order, phone: str) -> dict:
        amount = max(1, int(order.total.quantize(Decimal("1"))))
        account_reference = f"Order-{order.pk}"
        transaction_desc = f"Payment for Order #{order.pk}"

        try:
            data = stk_push_direct(phone, int(amount/100), account_reference, transaction_desc)
        except requests.RequestException as exc:
            return {"error": str(exc)}

        if str(data.get("ResponseCode")) == "0":
            order.checkout_request_id = data.get("CheckoutRequestID", "")
            order.merchant_request_id = data.get("MerchantRequestID", "")
            order.save(update_fields=["checkout_request_id", "merchant_request_id"])
        return data

    def get_permissions(self):
        if self.action in ["partial_update", "update", "destroy"]:
            return [IsAdminUser()]
        return [IsAuthenticated()]


@api_view(["POST"])
@permission_classes([AllowAny])
@csrf_exempt
def mpesa_callback(request):
    """Safaricom Daraja STK Push webhook endpoint."""
    raw_body = request.body.decode("utf-8", errors="replace")
    print("[MPESA CALLBACK] Raw body:", raw_body)

    try:
        payload = request.data if isinstance(request.data, dict) else json.loads(raw_body)
    except (json.JSONDecodeError, TypeError) as exc:
        print("[MPESA CALLBACK] Invalid JSON:", exc)
        return Response({"ResultCode": 1, "ResultDesc": "Invalid JSON"}, status=400)

    stk_callback = payload.get("Body", {}).get("stkCallback", {})
    checkout_request_id = stk_callback.get("CheckoutRequestID")
    result_code = stk_callback.get("ResultCode")
    result_desc = stk_callback.get("ResultDesc", "")

    print(
        f"[MPESA CALLBACK] CheckoutRequestID={checkout_request_id} | "
        f"ResultCode={result_code!r} | ResultDesc={result_desc}"
    )

    if not checkout_request_id:
        print("[MPESA CALLBACK] Missing CheckoutRequestID")
        return Response({"ResultCode": 0, "ResultDesc": "Accepted"})

    try:
        order = Order.objects.get(checkout_request_id=checkout_request_id)
    except Order.DoesNotExist:
        print(f"[MPESA CALLBACK] No Order found with CheckoutRequestID={checkout_request_id}")
        return Response({"ResultCode": 0, "ResultDesc": "Accepted"})

    order.mpesa_result_desc = result_desc
    if str(result_code) == "0":
        items = stk_callback.get("CallbackMetadata", {}).get("Item", [])
        receipt = next((item.get("Value") for item in items if item.get("Name") == "MpesaReceiptNumber"), None)
        order.payment_status = "PAID"
        order.mpesa_receipt_number = receipt
        print(f"[MPESA CALLBACK] Order #{order.pk} updated to PAID | Receipt={receipt}")
    else:
        order.payment_status = "FAILED"
        order.mpesa_receipt_number = None
        print(f"[MPESA CALLBACK] Order #{order.pk} updated to FAILED | Reason={result_desc}")

    order.save(update_fields=["payment_status", "mpesa_receipt_number", "mpesa_result_desc"])
    return Response({"ResultCode": 0, "ResultDesc": "Accepted"})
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