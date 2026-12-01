"""Authenticated bridge from POPY property listings to NLC land checks.

This endpoint deliberately refuses to convert listing metadata into title proof.
The existing 14-check engine consumes AI-derived flags and has permissive defaults;
until each check has typed evidence and a source contract, this bridge returns
NOT_EVALUATED rather than manufacturing PASS/FAIL or a composite score.
"""
import hashlib
import hmac
import json
import time
from typing import Any

import httpx
from fastapi import APIRouter, Header, HTTPException, Request
from pydantic import BaseModel, Field

from app.core.config import settings
from app.services.bridge_auth import verify_request, sign_request

router = APIRouter(prefix="/integrations/popy", tags=["POPY integration"])


class EvaluateRequest(BaseModel):
    property_id: str = Field(min_length=1, max_length=128)
    prediction: dict[str, Any] = Field(default_factory=dict)
    prediction_schema_version: str = Field(default="1.0", max_length=32)


def _verify_popy_request(raw: bytes, timestamp: str | None, signature: str | None) -> bool:\n    return verify_request(settings.POPY_NLC_BRIDGE_SECRET, timestamp, signature, raw)
