from fastapi import FastAPI, APIRouter, HTTPException
from dotenv import load_dotenv
from starlette.middleware.cors import CORSMiddleware
from motor.motor_asyncio import AsyncIOMotorClient
import os
import logging
from pathlib import Path
from pydantic import BaseModel, Field
from typing import List, Optional
import uuid
from datetime import datetime
from enum import Enum

ROOT_DIR = Path(__file__).parent
load_dotenv(ROOT_DIR / '.env')

# MongoDB connection
mongo_url = os.environ['MONGO_URL']
client = AsyncIOMotorClient(mongo_url)
db = client[os.environ['DB_NAME']]

# Create the main app without a prefix
app = FastAPI()

# Create a router with the /api prefix
api_router = APIRouter(prefix="/api")

# Enums
class CuisineType(str, Enum):
    ITALIAN = "Italian"
    CHINESE = "Chinese"
    INDIAN = "Indian"
    MEXICAN = "Mexican"
    AMERICAN = "American"
    THAI = "Thai"
    JAPANESE = "Japanese"
    MEDITERRANEAN = "Mediterranean"
    HEALTHY = "Healthy"
    FAST_FOOD = "Fast Food"

class OrderStatus(str, Enum):
    PENDING = "pending"
    CONFIRMED = "confirmed"
    PREPARING = "preparing"
    OUT_FOR_DELIVERY = "out_for_delivery"
    DELIVERED = "delivered"
    CANCELLED = "cancelled"

# Models
class Restaurant(BaseModel):
    id: str = Field(default_factory=lambda: str(uuid.uuid4()))
    name: str
    description: str
    cuisine_type: CuisineType
    image_url: str
    rating: float = Field(ge=1, le=5)
    delivery_time: str  # e.g., "30-45 mins"
    delivery_fee: float
    minimum_order: float
    is_active: bool = True
    created_at: datetime = Field(default_factory=datetime.utcnow)

class RestaurantCreate(BaseModel):
    name: str
    description: str
    cuisine_type: CuisineType
    image_url: str
    rating: float = Field(ge=1, le=5)
    delivery_time: str
    delivery_fee: float
    minimum_order: float

class MenuItem(BaseModel):
    id: str = Field(default_factory=lambda: str(uuid.uuid4()))
    restaurant_id: str
    name: str
    description: str
    price: float
    image_url: str
    category: str  # e.g., "Main Course", "Appetizer", "Dessert"
    is_vegetarian: bool = False
    is_available: bool = True
    created_at: datetime = Field(default_factory=datetime.utcnow)

class MenuItemCreate(BaseModel):
    restaurant_id: str
    name: str
    description: str
    price: float
    image_url: str
    category: str
    is_vegetarian: bool = False

class CartItem(BaseModel):
    menu_item_id: str
    quantity: int
    price: float
    name: str

class Order(BaseModel):
    id: str = Field(default_factory=lambda: str(uuid.uuid4()))
    user_name: str
    user_email: str
    user_phone: str
    restaurant_id: str
    restaurant_name: str
    items: List[CartItem]
    subtotal: float
    delivery_fee: float
    total: float
    status: OrderStatus = OrderStatus.PENDING
    delivery_address: str
    created_at: datetime = Field(default_factory=datetime.utcnow)
    estimated_delivery: str

class OrderCreate(BaseModel):
    user_name: str
    user_email: str
    user_phone: str
    restaurant_id: str
    restaurant_name: str
    items: List[CartItem]
    subtotal: float
    delivery_fee: float
    total: float
    delivery_address: str
    estimated_delivery: str

# Restaurant Routes
@api_router.get("/restaurants", response_model=List[Restaurant])
async def get_restaurants(cuisine: Optional[CuisineType] = None):
    query = {"is_active": True}
    if cuisine:
        query["cuisine_type"] = cuisine
    
    restaurants = await db.restaurants.find(query).to_list(1000)
    return [Restaurant(**restaurant) for restaurant in restaurants]

@api_router.get("/restaurants/{restaurant_id}", response_model=Restaurant)
async def get_restaurant(restaurant_id: str):
    restaurant = await db.restaurants.find_one({"id": restaurant_id})
    if not restaurant:
        raise HTTPException(status_code=404, detail="Restaurant not found")
    return Restaurant(**restaurant)

@api_router.post("/restaurants", response_model=Restaurant)
async def create_restaurant(restaurant_data: RestaurantCreate):
    restaurant = Restaurant(**restaurant_data.dict())
    await db.restaurants.insert_one(restaurant.dict())
    return restaurant

# Menu Routes
@api_router.get("/restaurants/{restaurant_id}/menu", response_model=List[MenuItem])
async def get_restaurant_menu(restaurant_id: str):
    menu_items = await db.menu_items.find({"restaurant_id": restaurant_id, "is_available": True}).to_list(1000)
    return [MenuItem(**item) for item in menu_items]

@api_router.post("/menu-items", response_model=MenuItem)
async def create_menu_item(menu_item_data: MenuItemCreate):
    menu_item = MenuItem(**menu_item_data.dict())
    await db.menu_items.insert_one(menu_item.dict())
    return menu_item

# Order Routes
@api_router.post("/orders", response_model=Order)
async def create_order(order_data: OrderCreate):
    order = Order(**order_data.dict())
    await db.orders.insert_one(order.dict())
    return order

@api_router.get("/orders/{order_id}", response_model=Order)
async def get_order(order_id: str):
    order = await db.orders.find_one({"id": order_id})
    if not order:
        raise HTTPException(status_code=404, detail="Order not found")
    return Order(**order)

@api_router.put("/orders/{order_id}/status")
async def update_order_status(order_id: str, status: OrderStatus):
    result = await db.orders.update_one(
        {"id": order_id},
        {"$set": {"status": status}}
    )
    if result.matched_count == 0:
        raise HTTPException(status_code=404, detail="Order not found")
    return {"message": "Order status updated"}

# Search Routes
@api_router.get("/search/restaurants")
async def search_restaurants(q: str):
    restaurants = await db.restaurants.find({
        "$and": [
            {"is_active": True},
            {
                "$or": [
                    {"name": {"$regex": q, "$options": "i"}},
                    {"description": {"$regex": q, "$options": "i"}},
                    {"cuisine_type": {"$regex": q, "$options": "i"}}
                ]
            }
        ]
    }).to_list(1000)
    return [Restaurant(**restaurant) for restaurant in restaurants]

# Cuisine Categories
@api_router.get("/cuisines")
async def get_cuisines():
    return [{"name": cuisine.value, "value": cuisine.value} for cuisine in CuisineType]

# Health check
@api_router.get("/")
async def root():
    return {"message": "FoodHub API is running"}

# Include the router in the main app
app.include_router(api_router)

app.add_middleware(
    CORSMiddleware,
    allow_credentials=True,
    allow_origins=os.environ.get('CORS_ORIGINS', '*').split(','),
    allow_methods=["*"],
    allow_headers=["*"],
)

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)

@app.on_event("shutdown")
async def shutdown_db_client():
    client.close()

# Initialize sample data
@app.on_event("startup")
async def startup_event():
    # Check if we already have sample data
    restaurant_count = await db.restaurants.count_documents({})
    if restaurant_count == 0:
        # Sample restaurants
        sample_restaurants = [
            {
                "id": str(uuid.uuid4()),
                "name": "Bella Vista Italian",
                "description": "Authentic Italian cuisine with fresh ingredients and traditional recipes",
                "cuisine_type": "Italian",
                "image_url": "https://images.unsplash.com/photo-1517248135467-4c7edcad34c4",
                "rating": 4.5,
                "delivery_time": "30-45 mins",
                "delivery_fee": 2.99,
                "minimum_order": 15.0,
                "is_active": True,
                "created_at": datetime.utcnow()
            },
            {
                "id": str(uuid.uuid4()),
                "name": "Dragon Palace",
                "description": "Traditional Chinese dishes with modern presentation and bold flavors",
                "cuisine_type": "Chinese",
                "image_url": "https://images.unsplash.com/photo-1414235077428-338989a2e8c0",
                "rating": 4.3,
                "delivery_time": "25-40 mins",
                "delivery_fee": 1.99,
                "minimum_order": 12.0,
                "is_active": True,
                "created_at": datetime.utcnow()
            },
            {
                "id": str(uuid.uuid4()),
                "name": "Fresh Bowl Co",
                "description": "Healthy and nutritious bowls made with fresh, locally sourced ingredients",
                "cuisine_type": "Healthy",
                "image_url": "https://images.unsplash.com/photo-1546069901-ba9599a7e63c",
                "rating": 4.7,
                "delivery_time": "20-35 mins",
                "delivery_fee": 3.49,
                "minimum_order": 10.0,
                "is_active": True,
                "created_at": datetime.utcnow()
            },
            {
                "id": str(uuid.uuid4()),
                "name": "Burger Junction",
                "description": "Gourmet burgers and crispy fries made with premium ingredients",
                "cuisine_type": "American",
                "image_url": "https://images.pexels.com/photos/3023476/pexels-photo-3023476.jpeg",
                "rating": 4.2,
                "delivery_time": "15-30 mins",
                "delivery_fee": 1.49,
                "minimum_order": 8.0,
                "is_active": True,
                "created_at": datetime.utcnow()
            }
        ]
        
        await db.restaurants.insert_many(sample_restaurants)
        
        # Sample menu items for the first restaurant
        sample_menu_items = [
            {
                "id": str(uuid.uuid4()),
                "restaurant_id": sample_restaurants[0]["id"],
                "name": "Margherita Pizza",
                "description": "Classic pizza with fresh mozzarella, tomato sauce, and basil",
                "price": 14.99,
                "image_url": "https://images.unsplash.com/photo-1504674900247-0877df9cc836",
                "category": "Main Course",
                "is_vegetarian": True,
                "is_available": True,
                "created_at": datetime.utcnow()
            },
            {
                "id": str(uuid.uuid4()),
                "restaurant_id": sample_restaurants[0]["id"],
                "name": "Chicken Alfredo",
                "description": "Creamy fettuccine pasta with grilled chicken and parmesan",
                "price": 16.99,
                "image_url": "https://images.unsplash.com/photo-1482049016688-2d3e1b311543",
                "category": "Main Course",
                "is_vegetarian": False,
                "is_available": True,
                "created_at": datetime.utcnow()
            },
            {
                "id": str(uuid.uuid4()),
                "restaurant_id": sample_restaurants[1]["id"],
                "name": "Sweet & Sour Chicken",
                "description": "Crispy chicken with bell peppers in sweet and sour sauce",
                "price": 13.99,
                "image_url": "https://images.pexels.com/photos/1542252/pexels-photo-1542252.jpeg",
                "category": "Main Course",
                "is_vegetarian": False,
                "is_available": True,
                "created_at": datetime.utcnow()
            },
            {
                "id": str(uuid.uuid4()),
                "restaurant_id": sample_restaurants[2]["id"],
                "name": "Buddha Bowl",
                "description": "Quinoa, roasted vegetables, avocado, and tahini dressing",
                "price": 12.99,
                "image_url": "https://images.unsplash.com/photo-1546069901-ba9599a7e63c",
                "category": "Main Course",
                "is_vegetarian": True,
                "is_available": True,
                "created_at": datetime.utcnow()
            },
            {
                "id": str(uuid.uuid4()),
                "restaurant_id": sample_restaurants[3]["id"],
                "name": "Classic Cheeseburger",
                "description": "Beef patty with cheese, lettuce, tomato, and special sauce",
                "price": 11.99,
                "image_url": "https://images.pexels.com/photos/3023476/pexels-photo-3023476.jpeg",
                "category": "Main Course",
                "is_vegetarian": False,
                "is_available": True,
                "created_at": datetime.utcnow()
            }
        ]
        
        await db.menu_items.insert_many(sample_menu_items)
        
        logger.info("Sample data initialized")