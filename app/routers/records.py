from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Query, Response

from app.core.database import DatabaseSession
from app.core.security import get_current_user
from app.schemas.records import Item, ItemCreate, ItemResponse, Run, RunCreate, RunResponse
from app.services import records


router = APIRouter(
    tags=["Verificaciones"],
    dependencies=[Depends(get_current_user)],
    responses={401: {"description": "Token ausente, inválido o vencido"}},
)
Offset = Annotated[int, Query(ge=0, description="Cantidad de filas a omitir")]
Limit = Annotated[int, Query(ge=1, le=100, description="Cantidad máxima de filas")]


def item_or_404(session: DatabaseSession, item_id: int) -> Item:
    item = session.get(Item, item_id)
    if item is None:
        raise HTTPException(404, "Control inexistente")
    return item


def run_or_404(session: DatabaseSession, run_id: int) -> Run:
    run = session.get(Run, run_id)
    if run is None:
        raise HTTPException(404, "Ejecución inexistente")
    return run


@router.get("/items/", response_model=list[ItemResponse])
def list_items(session: DatabaseSession, offset: Offset = 0, limit: Limit = 50) -> list[Item]:
    return records.list_records(session, Item, offset, limit)


@router.get("/items/{item_id}", response_model=ItemResponse, responses={404: {"description": "Control inexistente"}})
def read_item(item: Annotated[Item, Depends(item_or_404)]) -> Item:
    return item


@router.post("/items/", response_model=ItemResponse, status_code=201)
def create_item(data: ItemCreate, session: DatabaseSession) -> Item:
    return records.upsert_item(session, data)


@router.put("/items/{item_id}", response_model=ItemResponse, responses={404: {"description": "Control inexistente"}})
def update_item(data: ItemCreate, session: DatabaseSession, item: Annotated[Item, Depends(item_or_404)]) -> Item:
    return records.upsert_item(session, data, item)


@router.delete("/items/{item_id}", status_code=204, responses={404: {"description": "Control inexistente"}, 409: {"description": "Control con historial"}})
def delete_item(session: DatabaseSession, item: Annotated[Item, Depends(item_or_404)]) -> Response:
    try:
        records.delete_record(session, item)
    except records.ItemInUse as exc:
        raise HTTPException(409, "El control tiene ejecuciones asociadas") from exc
    return Response(status_code=204)


@router.get("/runs/", response_model=list[RunResponse])
def list_runs(session: DatabaseSession, offset: Offset = 0, limit: Limit = 50) -> list[Run]:
    return records.list_records(session, Run, offset, limit)


@router.get("/runs/{run_id}", response_model=RunResponse, responses={404: {"description": "Ejecución inexistente"}})
def read_run(run: Annotated[Run, Depends(run_or_404)]) -> Run:
    return run


@router.post(
    "/runs/", response_model=RunResponse, status_code=201,
    responses={200: {"description": "Importación ya registrada", "model": RunResponse},
               404: {"description": "Control inexistente"}, 409: {"description": "Conflicto de huella"}},
)
def create_run(data: RunCreate, session: DatabaseSession, response: Response) -> Run:
    item_or_404(session, data.item_id)
    try:
        row, created = records.register_run(session, data)
    except records.SourceConflict as exc:
        raise HTTPException(409, "La huella ya identifica una ejecución distinta") from exc
    if not created:
        response.status_code = 200
    return row


@router.put("/runs/{run_id}", response_model=RunResponse, responses={404: {"description": "Control o ejecución inexistentes"}})
def update_run(data: RunCreate, session: DatabaseSession, run: Annotated[Run, Depends(run_or_404)]) -> Run:
    item_or_404(session, data.item_id)
    if data.source_key is not None and data.source_key != run.source_key:
        raise HTTPException(409, "La huella de origen no puede cambiar")
    data = data.model_copy(update={"source_key": run.source_key})
    return records.upsert_run(session, data, run)


@router.delete("/runs/{run_id}", status_code=204, responses={404: {"description": "Ejecución inexistente"}})
def delete_run(session: DatabaseSession, run: Annotated[Run, Depends(run_or_404)]) -> Response:
    records.delete_record(session, run)
    return Response(status_code=204)
