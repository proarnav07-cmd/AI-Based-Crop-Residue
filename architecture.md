# Short architecture

```mermaid
flowchart LR
    U[Farmer form] --> O[Orchestrator]
    O --> A[Assessment agent]
    A --> P[Options agent]
    P --> C[Cost and Impact agent]
    C --> AP[Action Plan agent]
    P --> R[Local text RAG]
    C --> D[(SAMPLE JSON)]
    AP --> UI[Streamlit pages]
    UI --> G[Gemini explanation]
    UI --> DB[(SQLite history)]
```

The orchestrator passes one shared state object through the agents in order.
Python performs every calculation. Gemini receives only the calculated summary
and is not allowed to recalculate or invent facts.
