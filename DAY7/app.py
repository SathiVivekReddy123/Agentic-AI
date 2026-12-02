"""
app.py – Spicy Hub Bot approval loop.

Run from DAY7/:
    python app.py

One thread per order. The graph pauses at owner_approval (interrupt),
shows the owner a summary, and continues only after a yes or no.
"""
import uuid
from langgraph.types import Command
from graph import graph, format_order_summary


def run():
    print("Spicy Hub Bot – Restaurant Order Approval System")
    print("Type 'quit' to exit.\n")

    while True:
        msg = input("Customer: ").strip()
        if msg.lower() in ("quit", "exit", "q"):
            print("Goodbye!")
            break
        if not msg:
            continue

        config = {"configurable": {"thread_id": str(uuid.uuid4())}}

        try:
            result = graph.invoke({"message": msg}, config)

            if "__interrupt__" in result:
                payload = result["__interrupt__"][0].value
                summary = payload.get("summary") or format_order_summary(payload["order"])
                print(f"\nOWNER – Approve?  {summary}")
                answer = input("yes / no: ").strip()
                result = graph.invoke(Command(resume=answer), config)

            print(f"Bot: {result['reply']}\n")

        except Exception as exc:
            print(
                "Bot: Sorry, I couldn't process that order. "
                "Please include your name, valid Spicy Hub menu items, quantities (>= 1), "
                "order type (dine-in, takeaway, or delivery), and address if delivery."
            )
            print(f"     (error: {exc})\n")


if __name__ == "__main__":
    run()
