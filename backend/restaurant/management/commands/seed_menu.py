from django.core.management.base import BaseCommand
from restaurant.models import Category, FoodItem

class Command(BaseCommand):
    help = "Add sample DineHub food categories and menu items"
    def handle(self, *args, **kwargs):
        data = {
            "Kenyan Favourites": [
                ("Chicken Pilau", "Aromatic rice cooked with tender chicken and warm spices.", "450.00", "https://images.unsplash.com/photo-1512058564366-18510be2db19?w=900"),
                ("Nyama Choma", "Slow-roasted, well-seasoned meat served with kachumbari.", "850.00", "https://images.unsplash.com/photo-1544025162-d76694265947?w=900"),
                ("Chapati & Beef Stew", "Soft layered chapati served with rich homemade beef stew.", "380.00", "https://images.unsplash.com/photo-1547592180-85f173990554?w=900"),
            ],
            "Fast Food": [
                ("Beef Burger", "Juicy grilled beef, fresh lettuce, tomato and house sauce.", "550.00", "https://images.unsplash.com/photo-1568901346375-23c9450c58cd?w=900"),
                ("Loaded Fries", "Crispy golden fries with herbs and a creamy signature dip.", "300.00", "https://images.unsplash.com/photo-1573080496219-bb080dd4f877?w=900"),
            ],
            "Drinks": [
                ("Fresh Passion Juice", "Freshly prepared passion fruit juice, served chilled.", "180.00", "https://images.unsplash.com/photo-1600271886742-f049cd451bba?w=900"),
            ],
        }
        for category_name, items in data.items():
            category, _ = Category.objects.get_or_create(name=category_name)
            for name, description, price, image in items:
                FoodItem.objects.get_or_create(name=name, defaults={
                    "category": category, "description": description, "price": price,
                    "image_url": image, "is_available": True, "is_featured": name == "Chicken Pilau"
                })
        self.stdout.write(self.style.SUCCESS("Sample DineHub menu created."))
