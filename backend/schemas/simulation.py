"""Pydantic schemas for The Fireline API."""

from __future__ import annotations

from typing import Optional

from pydantic import BaseModel, Field


class CreateSimulationRequest(BaseModel):
    simulation_id: str = Field(min_length=1, max_length=64)
    seed: int = Field(default=42)
    scenario_name: str = Field(default="demo_nilgiris_ridge")
    wind_speed: float = Field(default=9.5, ge=0.0, le=50.0)
    wind_direction_degrees: float = Field(default=80.0, ge=0.0, le=360.0)
    moisture_base: float = Field(default=0.24, ge=0.0, le=1.0)
    vegetation_base: float = Field(default=0.78, ge=0.0, le=1.0)
    initial_ignition_row: Optional[int] = Field(default=30, ge=0, le=63)
    initial_ignition_col: Optional[int] = Field(default=24, ge=0, le=63)
    load_demo_assets: bool = Field(default=True)


class IgniteCellRequest(BaseModel):
    row: int = Field(ge=0, le=63)
    col: int = Field(ge=0, le=63)


class SimulationResponse(BaseModel):
    simulation_id: str
    status: str


class StepSimulationRequest(BaseModel):
    auto_respond: bool = Field(default=True)
    allow_auto_start: bool = Field(default=False)
    refresh_ai: bool = Field(default=False)


class RegisterUnitRequest(BaseModel):
    unit_id: str = Field(min_length=1, max_length=32)
    callsign: Optional[str] = Field(default=None, max_length=48)
    station_id: Optional[str] = Field(default=None, max_length=32)
    row: int = Field(ge=0, le=63)
    col: int = Field(ge=0, le=63)
    capacity: float = Field(gt=0.0)
    movement_range: int = Field(ge=0, le=64)
    initial_resource: Optional[float] = Field(default=None, ge=0.0)


class AllocateRequest(BaseModel):
    strategy: str = Field(default="optimised")


class RegisterStationRequest(BaseModel):
    station_id: str = Field(min_length=1, max_length=32)
    station_name: str = Field(min_length=1, max_length=100)
    row: int = Field(ge=0, le=63)
    col: int = Field(ge=0, le=63)
    total_personnel: int = Field(ge=0)
    available_personnel: Optional[int] = Field(default=None, ge=0)
    station_status: str = Field(default="operational")


class AcknowledgeAlertRequest(BaseModel):
    acknowledged_by: str = Field(default="incident_commander", min_length=1, max_length=64)


class CreateDispatchRequest(BaseModel):
    incident_id: str = Field(min_length=1, max_length=64)
    incident_row: int = Field(ge=0, le=63)
    incident_col: int = Field(ge=0, le=63)
    personnel_required: int = Field(gt=0, le=500)
    incident_severity: str = Field(default="HIGH")
    notes: str = Field(default="")


class ApproveDispatchRequest(BaseModel):
    approved_by: str = Field(default="authorized_operator", min_length=1, max_length=64)
    decision: str = Field(default="approve")


class UpdateRecommendationStatusRequest(BaseModel):
    status: str
    updated_by: str = Field(default="authorized_operator", min_length=1, max_length=64)


class PreprocessDatasetRequest(BaseModel):
    file_path: str = Field(min_length=1)
    wind_speed_unit: str = Field(default="m/s")
    moisture_unit: str = Field(default="auto")
    vegetation_unit: str = Field(default="auto")
    slope_unit: str = Field(default="degrees")
    crs: Optional[str] = Field(default=None)


class RunEvaluationRequest(BaseModel):
    scenario_name: str = Field(default="demo_nilgiris_ridge")
    steps: int = Field(default=24, ge=1, le=144)
    seed: int = Field(default=42)
    wind_speed: float = Field(default=9.5, ge=0.0, le=50.0)
    wind_direction_degrees: float = Field(default=80.0, ge=0.0, le=360.0)
    moisture_base: float = Field(default=0.24, ge=0.0, le=1.0)
    vegetation_base: float = Field(default=0.78, ge=0.0, le=1.0)
    ignitions: Optional[list[dict[str, int]]] = Field(default=None)
