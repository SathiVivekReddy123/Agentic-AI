### [DAY 7] Human-in-the-Loop Approval Workflow with LangGraph

- **Project Files:** `DAY7/`
  - [`app.py`](app.py) – Interactive CLI approval loop for Spicy Hub Bot
  - [`graph.py`](graph.py) – Four-node LangGraph StateGraph (`sales`, `owner_approval`, `operations`, `decline`) and Pydantic `Order` schema
  - [`tools.py`](tools.py) – Groq LLM initialization, Spicy Hub `MENU`, and `save_order()` CSV persistence
  - [`test_graph.py`](test_graph.py) – Automated test suite for YES, NO, invalid item, invalid quantity, and interrupt safety
  - [`requirements.txt`](requirements.txt) – Python dependencies
  - [`.gitignore`](.gitignore) – Ignored environment, cache, and generated data files
- **Domain:** Spicy Hub Bot (Restaurant Order Approval System)
- **Concepts & Implementation:**
  - **LangGraph StateGraph:** Built a four-node workflow (`sales` → `owner_approval` → `operations` / `decline`) with an `InMemorySaver` checkpointer to manage restaurant order processing.
  - **Structured Output with Pydantic:** Extracted and validated customer order details (`name`, `items`, `quantities`, required `order_type` (`dine-in`, `takeaway`, `delivery`), optional `address` for delivery orders, optional `date`, and calculated `total`).
  - **Sales Node:** Validated ordered items against the Spicy Hub menu, enforced quantities ≥ 1, and calculated the order total automatically in INR without taxes, discounts, or delivery fees.
  - **Human-in-the-Loop (HITL):** Paused workflow execution at `owner_approval` so the restaurant owner can review the order summary before any order is saved.
  - **Interrupt & Resume:** Used LangGraph `interrupt()` and `Command(resume=answer)` to pause and resume execution per unique `thread_id`.
  - **Conditional Routing:** Directed approved orders (`yes` / `y`) to the `operations` node and rejected orders (`no`) to the `decline` node.
  - **Operations & Decline Nodes:** `operations` saves approved orders to `data/orders.csv` and confirms with the customer; `decline` returns a polite rejection message without saving.
  - **CSV Order Management:** Stored approved orders (`name`, `items`, `quantities`, `order_type`, `address`, `date`, `total`) in `data/orders.csv` with automatic header creation.
  - **Automated Testing:** Tested YES approval, NO rejection, invalid menu item rejection, invalid quantity rejection, and the break-on-purpose explanation using an isolated temporary CSV file.

- **Spicy Hub Menu (INR):**
  - `chicken biryani` – ₹180
  - `veg biryani` – ₹140
  - `chicken fried rice` – ₹160
  - `veg fried rice` – ₹120
  - `chicken 65` – ₹150
  - `paneer butter masala` – ₹180
  - `butter naan` – ₹40
  - `chicken manchurian` – ₹170

- **Tech Stack:** Python, LangChain, LangGraph, Groq API (`langchain-groq`), Pydantic, CSV, python-dotenv.
