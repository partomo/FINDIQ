# Use a modular monolith for the host

Fındıq starts as one local Python application because the laptop prototype and planned robot host share voice and conversation behavior, and there is no operational requirement for independently deployed services. Organize capabilities behind module boundaries so the FastAPI device host, if introduced, can reuse application behavior. Split a process or service only when independent deployment, scaling, or failure isolation becomes a demonstrated requirement.
