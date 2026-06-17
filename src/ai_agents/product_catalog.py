"""
Mock product catalog used by the vector search index (Task 3.2/3.3).
In production this would be the real merchant catalog synced from each
platform; here we generate a small, semantically varied catalog so cosine
similarity has something meaningful to discriminate between.
"""
from __future__ import annotations

CATALOG = [
    {"product_id": "P1001", "name": "Ventilated Mesh Motorcycle Jacket", "category": "motorcycle_gear",
     "price": 189.99, "description": "Breathable armored riding jacket with CE-rated shoulder and elbow protection."},
    {"product_id": "P1002", "name": "Touring Motorcycle Helmet Visor", "category": "motorcycle_gear",
     "price": 64.50, "description": "Anti-fog replacement visor compatible with full-face touring helmets."},
    {"product_id": "P1003", "name": "Adventure Riding Gloves", "category": "motorcycle_gear",
     "price": 54.00, "description": "Knuckle-protected gloves built for long-distance motorcycle touring."},
    {"product_id": "P1004", "name": "Carbon Fiber Road Bike Helmet", "category": "motorcycle_gear",
     "price": 220.00, "description": "Lightweight aerodynamic helmet with extensive ventilation channels."},
    {"product_id": "P2001", "name": "Trail Running Shoes", "category": "running_shoes",
     "price": 129.99, "description": "Grippy lugged outsole built for muddy and rocky trail conditions."},
    {"product_id": "P2002", "name": "Carbon Plate Racing Shoes", "category": "running_shoes",
     "price": 199.00, "description": "Race-day shoe with a carbon plate for marathon and tempo running."},
    {"product_id": "P3001", "name": "8-Quart Pressure Cooker", "category": "kitchen_appliances",
     "price": 89.99, "description": "Multi-function electric pressure cooker for fast weeknight meals."},
    {"product_id": "P3002", "name": "Stand Mixer", "category": "kitchen_appliances",
     "price": 249.00, "description": "Heavy-duty stand mixer with dough hook and whisk attachments."},
    {"product_id": "P4001", "name": "14-inch Ultralight Laptop", "category": "laptops",
     "price": 999.00, "description": "Thin and light laptop with all-day battery for travel and work."},
    {"product_id": "P4002", "name": "Laptop Sleeve with Padding", "category": "laptops",
     "price": 29.99, "description": "Shockproof neoprene sleeve for 13-15 inch laptops."},
    {"product_id": "P5001", "name": "Vitamin C Brightening Serum", "category": "skincare",
     "price": 32.00, "description": "Antioxidant serum that targets dullness and uneven skin tone."},
    {"product_id": "P6001", "name": "4-Person Camping Tent", "category": "camping_gear",
     "price": 159.99, "description": "Weatherproof dome tent with quick setup for weekend camping trips."},
    {"product_id": "P6002", "name": "Insulated Sleeping Bag", "category": "camping_gear",
     "price": 79.99, "description": "Cold-weather sleeping bag rated to 20 degrees Fahrenheit."},
    {"product_id": "P7001", "name": "Noise Cancelling Headphones", "category": "headphones",
     "price": 249.99, "description": "Over-ear wireless headphones with active noise cancellation."},
    {"product_id": "P8001", "name": "Ergonomic Mesh Office Chair", "category": "office_chairs",
     "price": 219.00, "description": "Adjustable lumbar support chair built for long work-from-home days."},
]
