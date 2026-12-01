### [DAY 7] Human-in-the-Loop Approval Workflow with LangGraph

- **Project Files:** `DAY7/`
  - [`app.py`](app.py)
  - [`graph.py`](graph.py)
  - [`tools.py`](tools.py)
  - [`test_graph.py`](test_graph.py)
  - [`requirements.txt`](requirements.txt)
- **Domain:** Sweet Crumbs Home Bakery
- **Concepts & Implementation:**
  - **LangGraph StateGraph:** Built a multi-node workflow to manage bakery order processing.
  - **Structured Output with Pydantic:** Extracted and validated customer order details, including name, item, quantity, date and eggless preference.
  - **Sales Node:** Processed customer messages and calculated order totals using predefined menu prices.
  - **Human-in-the-Loop (HITL):** Implemented an owner approval mechanism using LangGraph interrupts.
  - **Interrupt & Resume:** Paused workflow execution until the owner provided an approval or rejection decision.
  - **Conditional Routing:** Directed approved orders to the Operations node and rejected orders to the Decline node.
  - **Operations Node:** Saved approved customer orders into a CSV file and generated confirmation messages.
  - **Automated Testing:** Tested approval, rejection, invalid item validation and workflow execution behavior.
  - **CSV Order Management:** Stored confirmed orders with customer and order details.

- **Tech Stack:** Python, LangChain, LangGraph, Groq API, Pydantic, CSV, python-dotenv.