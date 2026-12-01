### [DAY 3] LangChain LCEL Assistant & Automated CSV Testing

- **Notebook:** [`Day3/agentic_AI_day3.ipynb`](https://github.com/SathiVivekReddy123/Agentic-AI/blob/main/Day3/agentic_AI_day3.ipynb)
- **Test Dataset:** [`Day3/test.csv`](https://github.com/SathiVivekReddy123/Agentic-AI/blob/main/Day3/test.csv)
- **Domain:** Spice Hub Reastaurant (Menu Q&A & Order Assistant)
- **Concepts & Implementation:**
  - **Groq LLM via LangChain:** Configuring `ChatGroq` (`openai/gpt-oss-120b`, `temperature=0.3`) with runtime `getpass` API key setup.
  - **Prompt Engineering & Template Escaping:** Applying the 4-pillar system prompt (Role, Facts with JSON `MENU` in ₹, opening hours `11 AM to 10 PM` all days, delivery rules with ₹200 minimum and ₹30 charge; Rules; Format under 50 words in English or Telugu) and escaping curly braces (`{{` / `}}`) for `ChatPromptTemplate`.
  - **LCEL Chain & Conversation History:** Building a `ChatPromptTemplate` (with `MessagesPlaceholder("history")`) | `llm` | `StrOutputParser()` pipeline with an interactive `ask()` loop (`You:` / `Bot:`).
  - **Automated CSV Evaluation:** Implementing `run_tests()` (`csv.DictReader` and `pandas`) to evaluate 13 benchmark questions from [`Day3/test.csv`](https://github.com/SathiVivekReddy123/Agentic-AI/blob/main/Day3/test.csv) against `must_include` assertions (achieving 10/13 in the recorded run).
  - **Evaluation Results & Analysis:** Comparing expected keywords with generated responses, identifying failed test cases, and analyzing chatbot accuracy and response consistency.
