from __future__ import annotations

from abc import ABC, abstractmethod
from typing import Any

from pydantic import Field, field_validator

from .base import SafewayModel


class AuthFactorProfile(SafewayModel):
    email: str | None = None


class AuthFactor(SafewayModel):
    factor_type: str | None = None
    profile: AuthFactorProfile = Field(default_factory=AuthFactorProfile)


class AuthResponse(SafewayModel):
    status: str | None = None
    factors: list[AuthFactor] = Field(default_factory=list)

    @property
    def mfa_required(self) -> bool:
        return self.status == "MFA_REQUIRED"


class AuthError(SafewayModel):
    error_code: str | None = None
    message: str | None = None


class AuthErrorResponse(SafewayModel):
    errors: list[AuthError] = Field(default_factory=list)


class SessionResponse(SafewayModel, ABC):
    @classmethod
    def model_from_path(cls, path: str) -> type[SessionResponse] | None:
        if path.endswith("/sessions/me/lifecycle/refresh"):
            return SessionRefreshResponse
        if path.endswith("/unified/userinfo"):
            return UserInfoResponse
        return None

    @property
    @abstractmethod
    def signed_in(self) -> bool: ...

    @property
    @abstractmethod
    def sign_in_email(self) -> str | None: ...


class SessionRefreshResponse(SessionResponse):
    status: str | None = None
    login: str | None = None

    @property
    def signed_in(self) -> bool:
        return self.status == "ACTIVE"

    @property
    def sign_in_email(self) -> str | None:
        return self.login


class UserInfoResponse(SessionResponse):
    user_type: str | None = None
    email: str | None = None

    @field_validator("email", mode="before")
    @classmethod
    def _email(cls, value: Any) -> str | None:
        if isinstance(value, str) and " " in value:
            value = value.replace(" ", "+")
        return value

    @property
    def signed_in(self) -> bool:
        return self.user_type == "R"

    @property
    def sign_in_email(self) -> str | None:
        return self.email
