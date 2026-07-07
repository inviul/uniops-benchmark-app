from fastapi import FastAPI
import logging

app = FastAPI(title="Inventory Service")
logging.basicConfig(level=logging.ERROR)

@app.get("/check/{item_id}")
async def check_inventory(item_id: str):
    # Simulating always in stock for the benchmark
    return {"item_id": item_id, "in_stock": True}