import csv
import os
from dotenv import load_dotenv, find_dotenv
from langchain_groq import ChatGroq

load_dotenv(find_dotenv(), override=True)   # reads GROQ_API_KEY from .env

llm = ChatGroq(model="openai/gpt-oss-20b", temperature=0.2, max_retries=3)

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
