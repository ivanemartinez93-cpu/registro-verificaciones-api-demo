from fastapi import FastAPI

from app.schemas.records import ItemCreate, ItemResponse


app = FastAPI(
    title="Esquemas del registro de verificaciones",
    description="Demostración inicial de validación Pydantic v2 y documentación automática.",
)


@app.post("/items/", response_model=ItemResponse, status_code=201)
def create_item(data: ItemCreate) -> ItemResponse:
    return ItemResponse(id=1, **data.model_dump())


@app.get("/items/", response_model=list[ItemResponse])
def list_items() -> list[ItemResponse]:
    return [ItemResponse(id=1, name="Estado", price=1, description="Comprobar disponibilidad")]
