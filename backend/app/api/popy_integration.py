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

router = APIRouter(prefix="/integrations/popy", tags=["POPY integration"])


class EvaluateRequest(BaseModel):
    property_id: str = Field(min_length=1, max_length=128)
    prediction: dict[str, Any] = Field(default_factory=dict)
    prediction_schema_version: str = Field(default="1.0", max_length=32)


def _verify_popy_request(raw: bytes, timestamp: str | None, signature: str | None) -> bool:
    secret = settings.POPY_NLC_BRIDGE_SECRET
    if not secret or len(secret) < 32 or not timestamp or not signature:
        return False
    try:
        seconds = int(timestamp)
        supplied = bytes.fromhex(signature)
    except (ValueError, TypeError):
        return False
    if abs(time.time() - seconds) > 300:
        return False
    expected = hmac.new(secret.encode(), timestamp.encode() + b"." + raw, hashlib.sha256).digest()
    return hmac.compare_digest(expected, supplied)


async def _fetch_popy_property(property_id: str) -> dict:
    if not settings.POPY_INTERNAL_VERIFY_URL:
        raise HTTPException(503, "POPY internal verification endpoint is not configured")
    secret = settings.POPY_NLC_BRIDGE_SECRET
    if not secret or len(secret) < 32:
        raise HTTPException(503, "POPY bridge secret is not configured")
    body = json.dumps({"propertyId": property_id}, separators=(",", ":")).encode()
    timestamp = str(int(time.time()))
    signature = hmac.new(secret.encode(), timestamp.encode() + b"." + body, hashlib.sha256).hexdigest()
    try:
        async with httpx.AsyncClient(timeout=8.0) as client:
            response = await client.post(
                settings.POPY_INTERNAL_VERIFY_URL,
                content=body,
                headers={
                    "content-type": "application/json",
                    "x-popy-timestamp": timestamp,
                    "x-popy-signature": signature,
                },
            )
        if response.status_code == 404:
            raise HTTPException(404, "POPY property record not found")
        if response.status_code != 200:
            raise HTTPException(502, "POPY grounding service unavailable")
        return response.json()
    except httpx.HTTPError as exc:
        raise HTTPException(502, "POPY grounding service unavailable") from exc


@router.post("/evaluate")
async def evaluate_from_popy(
    request: Request,
    x_popy_timestamp: str | None = Header(default=None),
    x_popy_signature: str | None = Header(default=None),
):
    raw = await request.body()
    if not _verify_popy_request(raw, x_popy_timestamp, x_popy_signature):
        raise HTTPException(401, "Invalid POPY service authentication")
    try:
        payload = EvaluateRequest.model_validate_json(raw)
    except Exception as exc:
        raise HTTPException(400, "Invalid evaluation payload") from exc

    grounding = await _fetch_popy_property(payload.property_id)
    ground_state = grounding.get("grounding", {})
    authoritative_available = all(
        ground_state.get(key) == "VERIFIED"
        for key in ("deedRegistration", "registeredOwner", "khatianChain", "mutationRecord")
    )

    if not authoritative_available:
        return {
            "status": "NOT_EVALUATED",
            "adjudication": "NOT_ISSUED",
            "property_id": payload.property_id,
            "prediction_schema_version": payload.prediction_schema_version,
            "grounding": ground_state,
            "checks": [
                {"check_id": check_id, "status": "NOT_EVALUATED", "reason": "Authoritative source record is not connected"}
                for check_id in range(1, 15)
            ],
            "composite_score": None,
            "risk_band": None,
            "prediction_received": bool(payload.prediction),
            "limitations": [
                "POPY currently supplies property-listing metadata only.",
                "Listing data, isVerified and legalStatus are not proof of title, deed registration, owner identity or mutation.",
                "No legal adjudication or clean-title conclusion has been issued.",
            ],
        }

    # Deliberately fail closed until each of the 14 checks has an independently
    # validated typed evidence contract and source-specific adapter.
    return {
        "status": "NOT_EVALUATED",
        "adjudication": "NOT_ISSUED",
        "property_id": payload.property_id,
        "checks": [
            {"check_id": check_id, "status": "NOT_EVALUATED", "reason": "Typed evidence adapter is not implemented"}
            for check_id in range(1, 15)
        ],
        "composite_score": None,
        "risk_band": None,
    }
