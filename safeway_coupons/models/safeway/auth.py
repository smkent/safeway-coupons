from __future__ import annotations

from abc import ABC, abstractmethod

from pydantic import Field

from .offers import Model


class AuthFactorProfile(Model):
    email: str | None = None


class AuthFactor(Model):
    factor_type: str | None = None
    profile: AuthFactorProfile = Field(default_factory=AuthFactorProfile)


class AuthResponse(Model):
    status: str | None = None
    factors: list[AuthFactor] = Field(default_factory=list)

    @property
    def mfa_required(self) -> bool:
        return self.status == "MFA_REQUIRED"


class AuthError(Model):
    error_code: str | None = None
    message: str | None = None


class AuthErrorResponse(Model):
    errors: list[AuthError] = Field(default_factory=list)


class SessionResponse(Model, ABC):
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


class SessionRefreshResponse(SessionResponse):
    status: str | None = None

    @property
    def signed_in(self) -> bool:
        return self.status == "ACTIVE"


class UserInfoResponse(SessionResponse):
    user_type: str | None = None

    @property
    def signed_in(self) -> bool:
        return self.user_type == "R"
