"""Strict Pydantic v2 request and response schemas for authentication and account endpoints."""

from __future__ import annotations

from datetime import datetime
from typing import Literal, Optional

from pydantic import BaseModel, ConfigDict, Field


class StrictModel(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)


class RegisterRequest(StrictModel):
    full_name: str = Field(..., min_length=2, max_length=120)
    email: str = Field(..., min_length=5, max_length=254)
    password: str = Field(..., min_length=8, max_length=128)
    confirm_password: Optional[str] = Field(default=None, max_length=128)
    terms_accepted: Optional[bool] = Field(default=True)


class LoginRequest(StrictModel):
    email: str = Field(..., min_length=5, max_length=254)
    password: str = Field(..., min_length=1, max_length=128)


class EmailOnlyRequest(StrictModel):
    email: str = Field(..., min_length=5, max_length=254)


class TokenRequest(StrictModel):
    token: str = Field(..., min_length=16, max_length=256)


class ResetPasswordRequest(StrictModel):
    token: str = Field(..., min_length=16, max_length=256)
    new_password: str = Field(..., min_length=8, max_length=128)
    confirm_password: Optional[str] = Field(default=None, max_length=128)


class ChangePasswordRequest(StrictModel):
    current_password: str = Field(..., min_length=1, max_length=128)
    new_password: str = Field(..., min_length=8, max_length=128)
    confirm_password: Optional[str] = Field(default=None, max_length=128)


class UpdateProfileRequest(StrictModel):
    full_name: Optional[str] = Field(default=None, min_length=2, max_length=120)
    avatar_url: Optional[str] = Field(default=None, max_length=500)
    store_images: Optional[bool] = None


class AdminUpdateUserStatusRequest(StrictModel):
    is_active: bool


class AdminUpdateUserRoleRequest(StrictModel):
    role: Literal["user", "admin"]


class UserPublic(BaseModel):
    id: str
    email: str
    full_name: Optional[str] = None
    avatar_url: Optional[str] = None
    role: Literal["user", "admin"]
    store_images: bool
    is_active: bool
    email_verified: bool
    email_verified_at: Optional[datetime] = None
    created_at: datetime
    updated_at: datetime


class AuthMessageResponse(BaseModel):
    message: str
    email_sent: Optional[bool] = None
    email_provider: Optional[str] = None
    dev_token: Optional[str] = None


class AuthSessionResponse(BaseModel):
    user: UserPublic
    expires_in: int
    message: str = "Authenticated."


class AuthStatusResponse(BaseModel):
    auth_configured: bool
    db_connected: bool
    email_configured: bool
    dev_token_echo: bool


class AdminActivityItem(BaseModel):
    id: str
    admin_id: str
    action: str
    target_type: Optional[str] = None
    target_id: Optional[str] = None
    metadata: dict = Field(default_factory=dict)
    created_at: datetime
