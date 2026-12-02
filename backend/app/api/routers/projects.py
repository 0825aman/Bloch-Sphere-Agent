"""
Projects router — Phase 1 & Phase 5 (session ownership scoped).
"""

from __future__ import annotations

from datetime import datetime
from typing import List

from fastapi import APIRouter, Depends, Request
from pydantic import BaseModel
from sqlalchemy.orm import Session

from app.api.dependencies import extract_presented_session_id, require_project_access
from app.db.database import get_db
from app.db import repositories as repo

router = APIRouter(prefix="/projects", tags=["projects"])


class CreateProjectRequest(BaseModel):
    name: str


class ProjectResponse(BaseModel):
    project_id: str
    name: str
    created_at: datetime
    updated_at: datetime


class CircuitSummary(BaseModel):
    circuit_id: str
    name: str
    version: int
    num_qubits: int
    updated_at: datetime


@router.post("", response_model=ProjectResponse, status_code=201)
def create_project(
    body: CreateProjectRequest,
    request: Request,
    db: Session = Depends(get_db),
) -> ProjectResponse:
    owner_session_id = extract_presented_session_id(request)
    p = repo.create_project(db, body.name, owner_session_id=owner_session_id)
    return ProjectResponse(
        project_id=p.project_id,
        name=p.name,
        created_at=p.created_at,
        updated_at=p.updated_at,
    )


@router.get("", response_model=List[ProjectResponse])
def list_projects(request: Request, db: Session = Depends(get_db)) -> List[ProjectResponse]:
    owner_session_id = extract_presented_session_id(request)
    projects = repo.list_projects(db, owner_session_id=owner_session_id)
    return [
        ProjectResponse(
            project_id=p.project_id,
            name=p.name,
            created_at=p.created_at,
            updated_at=p.updated_at,
        )
        for p in projects
    ]


@router.get("/{project_id}/circuits", response_model=List[CircuitSummary])
def list_circuits(
    project_id: str,
    request: Request,
    db: Session = Depends(get_db),
) -> List[CircuitSummary]:
    owner_session_id = extract_presented_session_id(request)
    require_project_access(db, project_id, owner_session_id)
    circuits = repo.list_circuits_for_project(db, project_id, owner_session_id=owner_session_id)
    return [
        CircuitSummary(
            circuit_id=c.circuit_id,
            name=c.name,
            version=c.version,
            num_qubits=c.circuit_json.get("num_qubits", 1),
            updated_at=c.updated_at,
        )
        for c in circuits
    ]
