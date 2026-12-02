"""
tools.py – Shared LLM, Spicy Hub menu/hours/FAQs, ChromaDB retrieval, and CSV persistence.
"""
import csv
import os
import chromadb
from dotenv import load_dotenv, find_dotenv
from langchain.tools import tool
from langchain_groq import ChatGroq

load_dotenv(find_dotenv(), override=True)  # reads GROQ_API_KEY from .env

llm = ChatGroq(model="openai/gpt-oss-20b", temperature=0.2, max_retries=3)

# Source of truth from Day 7 (prices in INR)
MENU = {
    "chicken biryani":       180,
    "veg biryani":           140,
    "chicken fried rice":    160,
    "veg fried rice":        120,
    "chicken 65":            150,
    "paneer butter masala":  180,
    "butter naan":            40,
    "chicken manchurian":    170,
}

# Actual opening hours from Day 4 / Day 5
HOURS = {
    "monday":    "10 AM to 10 PM",
    "tuesday":   "10 AM to 10 PM",
    "wednesday": "10 AM to 10 PM",
    "thursday":  "10 AM to 10 PM",
    "friday":    "10 AM to 10 PM",
    "saturday":  "10 AM to 11 PM",
    "sunday":    "10 AM to 11 PM",
}

# Actual restaurant policies from Day 4 / Day 5, with menu overview aligned to Day 7 MENU
FAQS = {
    "about":          "Spicy Hub is a family-friendly restaurant.",
    "cuisine":        "We serve vegetarian and non-vegetarian food.",
    "weekday_hours":  "Our Monday to Friday timings are 10 AM to 10 PM.",
    "saturday_hours": "Our Saturday timings are 10 AM to 11 PM.",
    "sunday_hours":   "Our Sunday timings are 10 AM to 11 PM.",
    "services":       "We offer dine-in and takeaway services.",
    "delivery":       "Home delivery is currently unavailable.",
    "payment":        "We accept cash and UPI payments.",
    "availability":   "All orders are subject to food availability.",
    "confirmation":   "Customers must confirm their orders before they are recorded.",
    "menu": (
        "Our menu includes Chicken Biryani (Rs 180), Veg Biryani (Rs 140), "
        "Chicken Fried Rice (Rs 160), Veg Fried Rice (Rs 120), Chicken 65 (Rs 150), "
        "Paneer Butter Masala (Rs 180), Butter Naan (Rs 40), and Chicken Manchurian (Rs 170)."
    ),
}

# Persistent ChromaDB FAQ store
client = chromadb.PersistentClient(path="data/chroma")
faq = client.get_or_create_collection(name="spicy_hub_faq")
faq.upsert(ids=list(FAQS.keys()), documents=list(FAQS.values()))

CSV_FIELDNAMES = [
    "name",
    "items",
    "quantities",
    "order_type",
    "address",
    "date",
    "total",
]


def save_order(order: dict, path: str = "data/orders.csv") -> None:
    """Append one approved Spicy Hub order to the CSV orders file."""
    os.makedirs(os.path.dirname(path) if os.path.dirname(path) else ".", exist_ok=True)
    is_new = not os.path.exists(path)

    items = order.get("items", [])
    quantities = order.get("quantities", [])
    row = {
        "name": order.get("name", ""),
        "items": ", ".join(items) if isinstance(items, list) else str(items),
        "quantities": ", ".join(str(q) for q in quantities) if isinstance(quantities, list) else str(quantities),
        "order_type": order.get("order_type", ""),
        "address": order.get("address") or "",
        "date": order.get("date") or "",
        "total": order.get("total", 0),
    }

    with open(path, "a", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=CSV_FIELDNAMES)
        if is_new:
            writer.writeheader()
        writer.writerow(row)


@tool
def get_price(item: str, qty: int = 1) -> str:
    """Get the total price in rupees for a quantity of one Spicy Hub menu item.

    Args:
        item: Menu item name, e.g. "chicken biryani", "butter naan", or "chicken 65".
        qty: How many the customer wants (must be at least 1).
    """
    cleaned = item.lower().strip()
    price = MENU.get(cleaned)
    if price is None:
        return f"'{item}' is not on the Spicy Hub menu. Available items: {', '.join(MENU)}."
    if qty < 1:
        return "Quantity must be at least 1."
    return f"{qty} x {cleaned} = Rs {price * qty}"


@tool
def is_open(day: str) -> str:
    """Check Spicy Hub's opening hours for a day of the week, e.g. "sunday"."""
    cleaned = day.lower().strip()
    hours = HOURS.get(cleaned)
    return f"Open {hours} on {cleaned.capitalize()}." if hours else f"'{day}' is not a day of the week."


@tool
def search_faq(question: str) -> str:
    """Search Spicy Hub's policies and FAQs: dine-in, takeaway, home delivery availability,
    payment methods (cash/UPI), timings, menu overview, and order policies.
    Use for any question about rules, policies, or services; use get_price for exact item totals
    and is_open for specific day opening hours."""
    results = faq.query(query_texts=[question], n_results=3)
    docs = results.get("documents", [[]])[0]
    if not docs:
        return "The requested information is not available in the restaurant knowledge base."
    return "\n".join(docs)
