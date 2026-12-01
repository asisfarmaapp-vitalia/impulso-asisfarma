"""Pydantic schemas for admin authentication."""

from pydantic import BaseModel, Field


class AdminLoginRequest(BaseModel):
    usuario: str = Field(..., min_length=1, max_length=64)
    password: str = Field(..., min_length=1, max_length=128)


class AdminSessionResponse(BaseModel):
    authenticated: bool
    usuario: str
    csrf_token: str


class AdminPasswordChangeRequest(BaseModel):
    current_password: str = Field(..., min_length=1, max_length=128)
    new_password: str = Field(..., min_length=10, max_length=128)
