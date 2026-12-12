from typing import Literal, Self

from pydantic import BaseModel, ConfigDict, Field, model_validator
from sqlmodel import Field as Column, SQLModel


class ItemBase(BaseModel):
    name: str = Field(min_length=3, max_length=100, description="Nombre del control", examples=["Disponibilidad del catálogo"])
    price: float = Field(gt=0, allow_inf_nan=False, description="Costo de referencia en unidades de esfuerzo", examples=[1])
    description: str = Field(min_length=1, max_length=400, description="Qué se comprueba", examples=["Verificar versión e integridad"])


class ItemCreate(ItemBase):
    model_config = ConfigDict(str_strip_whitespace=True, extra="forbid")


class ItemResponse(ItemBase):
    model_config = ConfigDict(from_attributes=True)
    id: int = Field(description="Identificador del control", examples=[1])


class Item(SQLModel, table=True):
    id: int | None = Column(default=None, primary_key=True)
    name: str = Column(max_length=100)
    price: float
    description: str = Column(max_length=400)


class RunCreate(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True, extra="forbid")
    item_id: int = Field(gt=0, description="Control evaluado", examples=[1])
    scenario: Literal["sequential", "paired"] = Field(description="Patrón de ejecución", examples=["sequential"])
    release: str = Field(min_length=1, max_length=40, description="Versión medida", examples=["1.0.0"])
    total: int = Field(gt=0, le=1000, description="Cantidad de llamadas", examples=[5])
    valid: int = Field(ge=0, description="Llamadas con resultado válido", examples=[5])
    p95_ms: int = Field(ge=0, description="Percentil 95 total en milisegundos", examples=[350])
    limit_ms: int = Field(gt=0, description="Umbral aprobado para este piloto", examples=[500])
    source_key: str | None = Field(
        default=None, pattern=r"^[a-f0-9]{64}$",
        description="Huella de la corrida y del escenario para repetir una importación",
    )

    @model_validator(mode="after")
    def check_counts(self) -> Self:
        if self.valid > self.total:
            raise ValueError("La cantidad de respuestas válidas supera el total")
        return self


class RunResponse(RunCreate):
    model_config = ConfigDict(from_attributes=True)
    id: int = Field(description="Identificador de la ejecución", examples=[1])
    passed: bool = Field(description="Todas las respuestas válidas y p95 dentro del umbral", examples=[True])


class Run(SQLModel, table=True):
    id: int | None = Column(default=None, primary_key=True)
    item_id: int = Column(foreign_key="item.id", index=True)
    scenario: str = Column(max_length=16)
    release: str = Column(max_length=40)
    total: int
    valid: int
    p95_ms: int
    limit_ms: int
    source_key: str | None = Column(default=None, unique=True)

    @property
    def passed(self) -> bool:
        return self.valid == self.total and self.p95_ms <= self.limit_ms
