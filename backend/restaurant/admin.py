from django.contrib import admin
from .models import Category, FoodItem, Order, OrderItem, Reservation, Review

admin.site.register(Category)
admin.site.register(FoodItem)
class OrderItemInline(admin.TabularInline):
    model = OrderItem
    extra = 0
@admin.register(Order)
class OrderAdmin(admin.ModelAdmin):
    list_display = ("id", "customer", "full_name", "total", "status", "payment_method", "created_at","payment_status")
    list_filter = ("status", "payment_method", "created_at")
    inlines = [OrderItemInline]
admin.site.register(Reservation)
admin.site.register(Review)
