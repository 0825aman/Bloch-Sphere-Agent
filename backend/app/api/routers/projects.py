"""
Projects router — Account-scoped project management, overview, and cascade deletion.
"""

from __future__ import annotations

from datetime import datetime
from typing import List, Optional

from fastapi import APIRouter, Depends, HTTPException, Query, Request
from pydantic import BaseModel
from sqlalchemy.orm import Session

from app.api.dependencies import (
    extract_presented_session_id,
    require_authenticated_user,
    require_project_access,
)
from app.db.database import get_db
from app.db import repositories as repo

router = APIRouter(prefix="/projects", tags=["projects"])


class CreateProjectRequest(BaseModel):
    name: str
    description: Optional[str] = None


class UpdateProjectRequest(BaseModel):
    name: Optional[str] = None
    description: Optional[str] = None


class ProjectResponse(BaseModel):
    project_id: str
    name: str
    description: Optional[str] = None
    circuit_count: int = 0
    simulation_count: int = 0
    chat_message_count: int = 0
    created_at: datetime
    updated_at: datetime


class CircuitSummary(BaseModel):
    circuit_id: str
    project_id: str
    name: str
    version: int
    num_qubits: int
    gate_count: int = 0
    simulation_count: int = 0
    chat_message_count: int = 0
    history_count: int = 0
    updated_at: datetime


class ProjectConversationItem(BaseModel):
    id: str
    circuit_id: str
    circuit_name: str
    role: str
    content: Optional[str] = None
    created_at: datetime


class ProjectDetailResponse(BaseModel):
    project: ProjectResponse
    circuits: List[CircuitSummary]
    conversations: List[ProjectConversationItem]


class DeleteProjectResponse(BaseModel):
    deleted: bool
    project_id: str


def _serialize_project(p, stats: dict[str, int]) -> ProjectResponse:
    return ProjectResponse(
        project_id=p.project_id,
        name=p.name,
        description=p.description,
        circuit_count=stats.get("circuit_count", 0),
        simulation_count=stats.get("simulation_count", 0),
        chat_message_count=stats.get("chat_message_count", 0),
        created_at=p.created_at,
        updated_at=p.updated_at,
    )


def _serialize_circuit_summary(c, stats: dict[str, int]) -> CircuitSummary:
    return CircuitSummary(
        circuit_id=c.circuit_id,
        project_id=c.project_id,
        name=c.name,
        version=c.version,
        num_qubits=c.circuit_json.get("num_qubits", 1),
        gate_count=len(c.circuit_json.get("gates", [])),
        simulation_count=stats.get("simulation_count", 0),
        chat_message_count=stats.get("chat_message_count", 0),
        history_count=stats.get("history_count", 0),
        updated_at=c.updated_at,
    )


@router.post("", response_model=ProjectResponse, status_code=201)
def create_project(
    body: CreateProjectRequest,
    request: Request,
    db: Session = Depends(get_db),
) -> ProjectResponse:
    session_id, user = require_authenticated_user(db, extract_presented_session_id(request))
    clean_name = (body.name or "").strip()
    if not clean_name or len(clean_name) > 120:
        raise HTTPException(
            status_code=422,
            detail={
                "error": "INVALID_PROJECT_NAME",
                "message": "Project name must be between 1 and 120 characters.",
            },
        )
    clean_desc = body.description.strip()[:500] if body.description and body.description.strip() else None
    p = repo.create_project(
        db,
        clean_name,
        owner_session_id=session_id,
        owner_user_id=user.user_id,
        description=clean_desc,
    )
    return _serialize_project(p, {"circuit_count": 0, "simulation_count": 0, "chat_message_count": 0})


@router.get("", response_model=List[ProjectResponse])
def list_projects(request: Request, db: Session = Depends(get_db)) -> List[ProjectResponse]:
    _, user = require_authenticated_user(db, extract_presented_session_id(request))
    projects = repo.list_projects(db, owner_user_id=user.user_id)
    stats_map = repo.get_project_stats_map(db, [p.project_id for p in projects])
    return [
        _serialize_project(p, stats_map.get(p.project_id, {}))
        for p in projects
    ]


@router.get("/{project_id}", response_model=ProjectDetailResponse)
def get_project_detail(
    project_id: str,
    request: Request,
    db: Session = Depends(get_db),
) -> ProjectDetailResponse:
    presented = extract_presented_session_id(request)
    project = require_project_access(db, project_id, presented)
    _, user = require_authenticated_user(db, presented)

    stats = repo.get_project_stats_map(db, [project.project_id]).get(project.project_id, {})
    circuits = repo.list_circuits_for_project(db, project_id, owner_user_id=user.user_id)
    c_stats = repo.get_circuit_stats_map(db, [c.circuit_id for c in circuits])
    c_names = {c.circuit_id: c.name for c in circuits}
    convs = repo.list_project_conversations(db, project_id, limit=100)

    return ProjectDetailResponse(
        project=_serialize_project(project, stats),
        circuits=[_serialize_circuit_summary(c, c_stats.get(c.circuit_id, {})) for c in circuits],
        conversations=[
            ProjectConversationItem(
                id=m.id,
                circuit_id=m.circuit_id,
                circuit_name=c_names.get(m.circuit_id, "Circuit"),
                role=m.role,
                content=m.content,
                created_at=m.created_at,
            )
            for m in convs
        ],
    )


@router.patch("/{project_id}", response_model=ProjectResponse)
def update_project(
    project_id: str,
    body: UpdateProjectRequest,
    request: Request,
    db: Session = Depends(get_db),
) -> ProjectResponse:
    presented = extract_presented_session_id(request)
    _ = require_project_access(db, project_id, presented)

    clean_name: Optional[str] = None
    if body.name is not None:
        clean_name = body.name.strip()
        if not clean_name or len(clean_name) > 120:
            raise HTTPException(
                status_code=422,
                detail={
                    "error": "INVALID_PROJECT_NAME",
                    "message": "Project name must be between 1 and 120 characters.",
                },
            )
    clean_desc = body.description.strip()[:500] if body.description is not None else None
    updated = repo.update_project(db, project_id, name=clean_name, description=clean_desc)
    assert updated is not None
    stats = repo.get_project_stats_map(db, [updated.project_id]).get(updated.project_id, {})
    return _serialize_project(updated, stats)


@router.delete("/{project_id}", response_model=DeleteProjectResponse)
def delete_project(
    project_id: str,
    request: Request,
    db: Session = Depends(get_db),
) -> DeleteProjectResponse:
    presented = extract_presented_session_id(request)
    _ = require_project_access(db, project_id, presented)
    ok = repo.delete_project(db, project_id)
    if not ok:
        raise HTTPException(status_code=404, detail=f"Project '{project_id}' not found")
    return DeleteProjectResponse(deleted=True, project_id=project_id)


@router.get("/{project_id}/circuits", response_model=List[CircuitSummary])
def list_circuits(
    project_id: str,
    request: Request,
    db: Session = Depends(get_db),
) -> List[CircuitSummary]:
    presented = extract_presented_session_id(request)
    require_project_access(db, project_id, presented)
    _, user = require_authenticated_user(db, presented)
    circuits = repo.list_circuits_for_project(db, project_id, owner_user_id=user.user_id)
    c_stats = repo.get_circuit_stats_map(db, [c.circuit_id for c in circuits])
    return [
        _serialize_circuit_summary(c, c_stats.get(c.circuit_id, {}))
        for c in circuits
    ]


@router.get("/{project_id}/conversations", response_model=List[ProjectConversationItem])
def list_project_conversations(
    project_id: str,
    request: Request,
    limit: int = Query(default=100, ge=1, le=500),
    db: Session = Depends(get_db),
) -> List[ProjectConversationItem]:
    presented = extract_presented_session_id(request)
    require_project_access(db, project_id, presented)
    _, user = require_authenticated_user(db, presented)
    circuits = repo.list_circuits_for_project(db, project_id, owner_user_id=user.user_id)
    c_names = {c.circuit_id: c.name for c in circuits}
    convs = repo.list_project_conversations(db, project_id, limit=limit)
    return [
        ProjectConversationItem(
            id=m.id,
            circuit_id=m.circuit_id,
            circuit_name=c_names.get(m.circuit_id, "Circuit"),
            role=m.role,
            content=m.content,
            created_at=m.created_at,
        )
        for m in convs
    ]
