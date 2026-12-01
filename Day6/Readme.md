### [DAY 6] LangGraph – Multi-Agent Restaurant Chatbot

**Notebook:** [`agentic_AI_day6.ipynb`](./agentic_AI_day6.ipynb)

**Domain:** Spice Hub Restaurant

**Concepts & Implementation:**

- **LangGraph:** Built a state-based workflow using `StateGraph` to manage chatbot execution.
- **Intent Classification:** Used Pydantic structured output to classify customer messages into `order`, `faq`, and `other`.
- **FAQ Agent:** Created a specialized agent to handle restaurant-related queries using `search_faq`, `get_price`, and `check_availability`.
- **Order Agent:** Created a specialized agent to handle food orders using `get_price`, `check_availability`, and `log_order`.
- **Conditional Routing:** Implemented conditional edges to route customer messages to the appropriate agent based on the classified intent.
- **State Management:** Used `TypedDict` to maintain the chatbot workflow state.
- **Graph Visualization:** Visualized the LangGraph workflow using Mermaid.
- **Streaming Execution:** Used `graph.stream()` to observe node execution and chatbot responses.

**Key Learning:** Implemented a multi-agent workflow using LangGraph, where customer messages are classified and routed to specialized agents for handling restaurant queries and food orders.