from fastapi import FastAPI, HTTPException

app = FastAPI()

ORDERS = {"ord_1": {"id": "ord_1", "total": 42}}


@app.get("/orders/{order_id}")
def read_order(order_id: str) -> dict:
    order = ORDERS.get(order_id)
    if order is None:
        raise HTTPException(status_code=404, detail="Order not found")
    return order
