from fastapi import FastAPI, HTTPException
import logging

app = FastAPI(title="Payment Service")

# Set up logging so Fluent Bit can read it easily
logging.basicConfig(level=logging.ERROR)
logger = logging.getLogger(__name__)


@app.post("/process_payment")
async def process_payment(amount: float, tax_rate: float):
    try:
        # THIS IS THE INTENTIONAL BUG FOR THE PAPER
        final_amount = calculate_tax(amount, tax_rate)
        return {"status": "success", "final_amount": final_amount}
    except Exception as e:
        logger.fatal(f"ZeroDivisionError in calculate_tax(): {str(e)}")
        raise HTTPException(status_code=500, detail="Internal Server Error")


def calculate_tax(amount: float, tax_rate: float):
    # If tax_rate is passed as 0.0, this will crash the pod context
    inverse_rate = 1 / tax_rate
    return amount + (amount * inverse_rate)