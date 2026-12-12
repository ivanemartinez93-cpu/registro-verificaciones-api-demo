from typing import Annotated, Literal

from fastapi import APIRouter, Depends, Request
from fastapi.security import OAuth2PasswordRequestForm
from pydantic import BaseModel, Field

from app.core.security import authenticate, create_access_token


router = APIRouter(tags=["Autenticación"])


class AccessToken(BaseModel):
    access_token: str = Field(description="Token JWT temporal")
    token_type: Literal["bearer"] = "bearer"


@router.post("/token", response_model=AccessToken, responses={401: {"description": "Credenciales inválidas"}})
def login(request: Request, form: Annotated[OAuth2PasswordRequestForm, Depends()]) -> AccessToken:
    settings = request.app.state.settings
    authenticate(settings, form.username, form.password)
    return AccessToken(access_token=create_access_token(settings))
