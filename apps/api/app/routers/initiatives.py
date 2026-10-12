"""Initiative router — thin parse + respond layer."""

from __future__ import annotations

from datetime import date
from decimal import Decimal
from typing import Annotated, Literal

from fastapi import APIRouter, Depends, File, HTTPException, Query, UploadFile
from fastapi.responses import Response, StreamingResponse
from supabase import Client

from app.agents.initiative_intake_agent import (
    extract_initiative_fields,
    generate_initiative_narrative,
    generate_intake_suggestions,
    scan_risk_patterns,
    suggest_kpis,
)
from app.core.auth import CurrentUser, get_current_user
from app.core.database import get_supabase_request_client
from app.core.pii import tenant_display_names
from app.core.rbac import (
    assert_can_manage_initiative_execution,
    assert_can_manage_initiative_financials,
    assert_can_manage_initiative_master_data,
    assert_can_manage_initiatives,
    assert_can_view_initiative,
)
from app.domain.initiative_context import InitiativeContextPullResult
from app.domain.initiative_intake import (
    InitiativeFieldExtractionRequest,
    InitiativeFieldExtractionResult,
    InitiativeIntakeCreate,
    InitiativeIntakeRequest,
    InitiativeIntakeSuggestions,
    InitiativeWorkbookPreview,
    KPISuggestionRequest,
    KPISuggestionResult,
    RiskPatternScanRequest,
    RiskPatternScanResult,
)
from app.domain.initiatives import (
    InitiativeCreate,
    InitiativeDetail,
    InitiativeListResponse,
    InitiativeUpdate,
)
from app.services.initiative import InitiativeService
from app.services.initiative_context import InitiativeContextService

router = APIRouter(prefix="/initiatives", tags=["initiatives"])


def _svc(
    current_user: Annotated[CurrentUser, Depends(get_current_user)],
    client: Annotated[Client, Depends(get_supabase_request_client)],
) -> InitiativeService:
    return InitiativeService(client, current_user.tenant_id, current_user.id)


# ── List ──────────────────────────────────────────────────────────────────────


@router.get("", response_model=InitiativeListResponse)
async def list_initiatives(
    current_user: Annotated[CurrentUser, Depends(get_current_user)],
    svc: Annotated[InitiativeService, Depends(_svc)],
    business_unit_id: str | None = Query(None),
    workstream_id: str | None = Query(None),
    rag_status: str | None = Query(None),
    stage: str | None = Query(None),
    priority: str | None = Query(None),
    tag: str | None = Query(None),
    search: str | None = Query(None),
    sort_by: Literal[
        "initiative_code",
        "name",
        "priority",
        "rag_status",
        "stage",
        "planned_start",
        "planned_end",
        "created_at",
        "updated_at",
    ] = Query("initiative_code"),
    sort_desc: bool = Query(False),
    include_archived: bool = Query(False),
    page: int = Query(1, ge=1),
    page_size: int = Query(50, ge=1, le=200),
) -> InitiativeListResponse:
    return svc.list_initiatives(
        business_unit_id=business_unit_id,
        workstream_id=workstream_id,
        rag_status=rag_status,
        stage=stage,
        priority=priority,
        tag=tag,
        search=search,
        sort_by=sort_by,
        sort_desc=sort_desc,
        include_archived=include_archived,
        page=page,
        page_size=page_size,
        current_user=current_user,
    )


# ── Export ────────────────────────────────────────────────────────────────────


@router.get("/export", response_class=StreamingResponse)
async def export_csv(
    current_user: Annotated[CurrentUser, Depends(get_current_user)],
    svc: Annotated[InitiativeService, Depends(_svc)],
) -> StreamingResponse:
    csv_data = svc.export_csv(current_user)
    return StreamingResponse(
        iter([csv_data]),
        media_type="text/csv",
        headers={"Content-Disposition": "attachment; filename=initiatives.csv"},
    )


@router.get("/template")
async def export_template(svc: Annotated[InitiativeService, Depends(_svc)]) -> Response:
    workbook = svc.export_template()
    return Response(
        content=workbook,
        media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        headers={
            "Content-Disposition": 'attachment; filename="transmuter-initiative-template.xlsx"'
        },
    )


@router.post("/import/preview", response_model=InitiativeWorkbookPreview)
async def preview_import(
    svc: Annotated[InitiativeService, Depends(_svc)],
    file: UploadFile = File(...),
) -> InitiativeWorkbookPreview:
    return svc.preview_import(await file.read())


@router.post("/import", response_model=InitiativeDetail, status_code=201)
async def import_initiative(
    current_user: Annotated[CurrentUser, Depends(get_current_user)],
    svc: Annotated[InitiativeService, Depends(_svc)],
    file: UploadFile = File(...),
) -> InitiativeDetail:
    assert_can_manage_initiatives(current_user)
    return svc.import_template(await file.read(), current_user.id)


@router.post("/intake/suggestions", response_model=InitiativeIntakeSuggestions)
async def create_intake_suggestions(
    body: InitiativeIntakeRequest,
    current_user: Annotated[CurrentUser, Depends(get_current_user)],
    client: Annotated[Client, Depends(get_supabase_request_client)],
) -> InitiativeIntakeSuggestions:
    return await generate_intake_suggestions(
        body, tenant_display_names(client, str(current_user.tenant_id))
    )


@router.post("/intake/narrative", response_model=InitiativeFieldExtractionResult)
async def create_intake_narrative(
    body: InitiativeIntakeRequest,
    current_user: Annotated[CurrentUser, Depends(get_current_user)],
    client: Annotated[Client, Depends(get_supabase_request_client)],
) -> InitiativeFieldExtractionResult:
    assert_can_manage_initiatives(current_user)
    return await generate_initiative_narrative(
        body, tenant_display_names(client, str(current_user.tenant_id))
    )


@router.post("/intake/extract", response_model=InitiativeFieldExtractionResult)
async def extract_intake_fields(
    body: InitiativeFieldExtractionRequest,
    current_user: Annotated[CurrentUser, Depends(get_current_user)],
    client: Annotated[Client, Depends(get_supabase_request_client)],
) -> InitiativeFieldExtractionResult:
    assert_can_manage_initiatives(current_user)
    return await extract_initiative_fields(
        body.text, tenant_display_names(client, str(current_user.tenant_id))
    )


@router.post("/intake/kpis", response_model=KPISuggestionResult)
async def create_kpi_suggestions(
    body: KPISuggestionRequest,
    current_user: Annotated[CurrentUser, Depends(get_current_user)],
) -> KPISuggestionResult:
    assert_can_manage_initiatives(current_user)
    return suggest_kpis(body.initiative_type, body.initiative_name, body.value_logic)


@router.post("/intake/risks", response_model=RiskPatternScanResult)
async def create_risk_pattern_suggestions(
    body: RiskPatternScanRequest,
    current_user: Annotated[CurrentUser, Depends(get_current_user)],
) -> RiskPatternScanResult:
    assert_can_manage_initiatives(current_user)
    return scan_risk_patterns(body.initiative_draft)


@router.post("/intake/create", response_model=InitiativeDetail, status_code=201)
async def create_initiative_from_intake(
    body: InitiativeIntakeCreate,
    current_user: Annotated[CurrentUser, Depends(get_current_user)],
    svc: Annotated[InitiativeService, Depends(_svc)],
) -> InitiativeDetail:
    assert_can_manage_initiatives(current_user)
    return svc.create_from_intake(body, current_user.id)


@router.get("/{initiative_id}/ai-context", response_model=InitiativeContextPullResult)
async def get_initiative_ai_context(
    initiative_id: str,
    current_user: Annotated[CurrentUser, Depends(get_current_user)],
    client: Annotated[Client, Depends(get_supabase_request_client)],
    period_start: date | None = Query(None),
    period_end: date | None = Query(None),
) -> InitiativeContextPullResult:
    assert_can_view_initiative(client, current_user, initiative_id)
    return InitiativeContextService(client, current_user.tenant_id).pull_context(
        initiative_id,
        period_start=period_start,
        period_end=period_end,
    )


# ── Create ────────────────────────────────────────────────────────────────────


@router.post("", response_model=InitiativeDetail, status_code=201)
async def create_initiative(
    body: InitiativeCreate,
    current_user: Annotated[CurrentUser, Depends(get_current_user)],
    svc: Annotated[InitiativeService, Depends(_svc)],
) -> InitiativeDetail:
    assert_can_manage_initiatives(current_user)
    return svc.create_initiative(body, current_user.id)


# ── Get one ───────────────────────────────────────────────────────────────────


@router.get("/{initiative_id}", response_model=InitiativeDetail)
async def get_initiative(
    initiative_id: str,
    current_user: Annotated[CurrentUser, Depends(get_current_user)],
    svc: Annotated[InitiativeService, Depends(_svc)],
    client: Annotated[Client, Depends(get_supabase_request_client)],
) -> InitiativeDetail:
    detail = svc.get_initiative(initiative_id, current_user)

    def allowed(check: object) -> bool:
        try:
            check(client, current_user, initiative_id)  # type: ignore[operator]
            return True
        except HTTPException as exc:
            if exc.status_code in {403, 404}:
                return False
            raise

    detail.capabilities.manage_master_data = allowed(assert_can_manage_initiative_master_data)
    detail.capabilities.manage_execution = allowed(assert_can_manage_initiative_execution)
    detail.capabilities.manage_financials = allowed(assert_can_manage_initiative_financials)
    return detail


@router.get("/{initiative_id}/export")
async def export_initiative_workbook(
    initiative_id: str,
    current_user: Annotated[CurrentUser, Depends(get_current_user)],
    client: Annotated[Client, Depends(get_supabase_request_client)],
    svc: Annotated[InitiativeService, Depends(_svc)],
) -> Response:
    assert_can_view_initiative(client, current_user, initiative_id)
    workbook = svc.export_initiative_workbook(initiative_id)
    return Response(
        content=workbook,
        media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        headers={
            "Content-Disposition": f'attachment; filename="initiative-{initiative_id}-transmuter.xlsx"'
        },
    )


@router.post("/{initiative_id}/import", response_model=InitiativeDetail)
async def import_into_existing_initiative(
    initiative_id: str,
    current_user: Annotated[CurrentUser, Depends(get_current_user)],
    svc: Annotated[InitiativeService, Depends(_svc)],
    file: UploadFile = File(...),
) -> InitiativeDetail:
    assert_can_manage_initiatives(current_user)
    return svc.import_into_existing_initiative(initiative_id, await file.read(), current_user.id)


# ── Update ────────────────────────────────────────────────────────────────────


@router.put("/{initiative_id}", response_model=InitiativeDetail)
async def update_initiative(
    initiative_id: str,
    body: InitiativeUpdate,
    current_user: Annotated[CurrentUser, Depends(get_current_user)],
    client: Annotated[Client, Depends(get_supabase_request_client)],
    svc: Annotated[InitiativeService, Depends(_svc)],
) -> InitiativeDetail:
    assert_can_manage_initiative_master_data(client, current_user, initiative_id)
    return svc.update_initiative(initiative_id, body)


# ── Archive ───────────────────────────────────────────────────────────────────


@router.post("/{initiative_id}/archive", response_model=InitiativeDetail)
async def archive_initiative(
    initiative_id: str,
    current_user: Annotated[CurrentUser, Depends(get_current_user)],
    svc: Annotated[InitiativeService, Depends(_svc)],
) -> InitiativeDetail:
    assert_can_manage_initiatives(current_user)
    return svc.archive_initiative(initiative_id)


@router.post("/{initiative_id}/restore", response_model=InitiativeDetail)
async def restore_initiative(
    initiative_id: str,
    current_user: Annotated[CurrentUser, Depends(get_current_user)],
    svc: Annotated[InitiativeService, Depends(_svc)],
) -> InitiativeDetail:
    assert_can_manage_initiatives(current_user)
    return svc.restore_initiative(initiative_id)


# ── Summary & Lessons Learned ────────────────────────────────────────────────
@router.get("/{initiative_id}/summary")
async def get_initiative_summary(
    initiative_id: str,
    current_user: Annotated[CurrentUser, Depends(get_current_user)],
    svc: Annotated[InitiativeService, Depends(_svc)],
):
    """Fetch persistent closure summary and value-realisation fields."""
    init = svc.get_initiative(initiative_id, current_user)
    fin = init.financial_summary
    planned_value = Decimal(fin.net_value_plan) if fin else Decimal("0")
    realized_value = Decimal(fin.net_value_actual) if fin and fin.net_value_actual else Decimal("0")
    return {
        "initiative_id": initiative_id,
        "draft_status": "draft",
        "planned_value": str(planned_value),
        "realized_value": str(realized_value),
        "final_summary": init.summary,
        "lessons_learned": init.lessons_learned,
        "stage": init.stage,
        "completion_date": init.actual_end or init.planned_end,
    }


@router.patch("/{initiative_id}/summary")
async def update_initiative_summary(
    initiative_id: str,
    body: dict,
    current_user: Annotated[CurrentUser, Depends(get_current_user)],
    client: Annotated[Client, Depends(get_supabase_request_client)],
    svc: Annotated[InitiativeService, Depends(_svc)],
):
    """Persist closure narrative fields on the initiative record."""
    assert_can_manage_initiative_execution(client, current_user, initiative_id)
    update_data = {}
    if "final_summary" in body:
        update_data["summary"] = body["final_summary"]
    elif "executive_summary" in body:
        update_data["summary"] = body["executive_summary"]
    if "lessons_learned" in body:
        update_data["lessons_learned"] = body["lessons_learned"]

    if update_data:
        svc.update_initiative(initiative_id, InitiativeUpdate(**update_data))
    return await get_initiative_summary(initiative_id, current_user, svc)


# ── Delete ───────────────────────────────────────────────────────────────────


@router.delete("/{initiative_id}", status_code=204)
async def delete_initiative(
    initiative_id: str,
    current_user: Annotated[CurrentUser, Depends(get_current_user)],
    svc: Annotated[InitiativeService, Depends(_svc)],
) -> None:
    assert_can_manage_initiatives(current_user)
    svc.delete_initiative(initiative_id)
