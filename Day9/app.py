"""Spicy Hub Day 8/9 CLI test runner. Telegram users should run bot.py."""
import logging
import uuid

from langgraph.types import Command
from langgraph.errors import GraphRecursionError

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s %(message)s",
    handlers=[logging.FileHandler("team.log", encoding="utf-8"), logging.StreamHandler()],
)

from team import graph


def run():
    print("Spicy Hub Restaurant - AI Workforce")
    print("Type a customer message or 'Owner: ...' for a marketing request. Type 'quit' to stop.")

    while True:
        message = input("\n> ").strip()
        if message.lower() in ("quit", "exit", "q"):
            print("Goodbye!")
            break
        if not message:
            continue

        config = {
            "configurable": {"thread_id": str(uuid.uuid4())},
            "recursion_limit": 15,
        }
        try:
            result = graph.invoke({"message": message, "done": []}, config)
            if "__interrupt__" in result:
                order = result["__interrupt__"][0].value["order"]
                items = ", ".join(
                    f"{qty} x {item}" for item, qty in zip(order["items"], order["quantities"])
                )
                print(
                    f"\nOWNER, approve? {order['name']} | {items} | "
                    f"{order['order_type']} | Rs {order['total']}"
                )
                answer = input("yes / no: ").strip().lower()
                result = graph.invoke(Command(resume=answer), config)
            print("Bot:", result.get("reply", ""))
        except GraphRecursionError:
            print("Bot: Sorry, that took longer than expected. The owner will reply personally.")
        except Exception:
            logging.getLogger("team").exception("Error")
            print("Bot: Something went wrong. Check team.log.")


if __name__ == "__main__":
    run()
