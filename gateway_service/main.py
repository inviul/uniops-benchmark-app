from fastapi import FastAPI, HTTPException
import httpx
import logging
import os

app = FastAPI(title="Gateway Service")
logging.basicConfig(level=logging.ERROR)

INVENTORY_URL = os.getenv("INVENTORY_URL", "http://inventory-service:8000")
PAYMENT_URL = os.getenv("PAYMENT_URL", "http://payment-service:8000")


@app.post("/checkout")
async def checkout(item_id: str, amount: float, tax_rate: float):
    async with httpx.AsyncClient() as client:
        # Step 1: Check Inventory
        inv_response = await client.get(f"{INVENTORY_URL}/check/{item_id}")
        if inv_response.status_code != 200:
            raise HTTPException(status_code=400, detail="Item out of stock")

        # Step 2: Process Payment (This will trigger the intentional crash)
        pay_response = await client.post(
            f"{PAYMENT_URL}/process_payment",
            params={"amount": amount, "tax_rate": tax_rate}
        )

        if pay_response.status_code != 200:
            raise HTTPException(status_code=500, detail="Payment gateway failed")

        return {"status": "success", "message": "Checkout complete"}