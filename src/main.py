"""Hello World API - FastAPI application.

A minimal production-quality API serving a greeting endpoint.
"""

from fastapi import FastAPI, Query

app = FastAPI(
    title="Hello World API",
    description="A simple greeting API built by the multi-agent Claude system.",
    version="0.1.0",
)


@app.get("/hello")
async def hello(name: str = Query(default="World", min_length=0, max_length=100)) -> dict:
    """Return a personalized JSON greeting.

    Args:
        name: The name to greet. Defaults to "World".

    Returns:
        dict with a 'message' key containing the greeting string.
    """
    if not name:
        name = "World"
    return {"message": f"Hello, {name}!"}
