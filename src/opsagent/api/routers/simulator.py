"""Simulator fault routes."""

from __future__ import annotations

from fastapi import APIRouter, HTTPException

from ...db import repo
from ...simulator.faults import clear_server_fault, inject_fault
from ..schemas import ClearIn, FaultOut, InjectIn, fault_out

router = APIRouter()


@router.get("/simulator/faults", response_model=list[FaultOut])
def get_faults() -> list[FaultOut]:
    return [fault_out(fault) for fault in repo.list_faults()]


@router.post("/simulator/inject", response_model=FaultOut)
def inject(body: InjectIn) -> FaultOut:
    try:
        fault = inject_fault(body.server_id, body.fault_type, body.cause, body.severity)
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    return fault_out(fault)


@router.post("/simulator/clear")
def clear(body: ClearIn) -> dict:
    try:
        clear_server_fault(body.server_id)
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    return {"cleared": True}
