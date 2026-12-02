"""
app.py – Spicy Hub Restaurant AI Workforce CLI.

Run from Day8/:
    python app.py
"""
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
    print("Spicy Hub Restaurant – AI Workforce")
    print("Type a customer message, or start with 'Owner:' for marketing requests. 'quit' to stop.\n")

    while True:
        msg = input("\n> ").strip()
        if msg.lower() in ("quit", "exit", "q"):
            print("Goodbye!")
            break
        if not msg:
            continue

        config = {
            "configurable": {"thread_id": str(uuid.uuid4())},
            "recursion_limit": 15,
        }
        try:
            result = graph.invoke({"message": msg, "done": []}, config)
            if "__interrupt__" in result:
                o = result["__interrupt__"][0].value["order"]
                items_str = ", ".join(f"{q} × {i}" for i, q in zip(o["items"], o["quantities"]))
                date_str = o.get("date") or "Not specified"
                print(
                    f"\nOWNER, approve? {o['name']} · {items_str} · "
                    f"{o['order_type']} · {date_str} · Rs {o['total']}"
                )
                answer = input("yes / no: ").strip()
                result = graph.invoke(Command(resume=answer), config)
            print("Bot:", result["reply"])
        except GraphRecursionError:
            print("Bot: Sorry, that took longer than expected. The owner will reply personally.")
        except Exception:
            logging.getLogger("team").exception("error")
            print("Bot: Sorry, something went wrong. Please try again.")


if __name__ == "__main__":
    run()
