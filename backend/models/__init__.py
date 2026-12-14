from backend.models.activity import AdminActivityLog, DealSubmission, Favorite
from backend.models.catalog import Category, Discount, Shop
from backend.models.scraper import ShopScraper
from backend.models.user import User

__all__ = ["User", "Category", "Shop", "Discount", "DealSubmission", "Favorite", "AdminActivityLog", "ShopScraper"]
