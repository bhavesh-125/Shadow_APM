
from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from backend.app.database import get_db
from backend.app.echo.contracts import sandbox_url
from backend.app.models import RegisteredAPI
from backend.app.schemas import RegisteredAPICreate, RegisteredAPIRead, RegisteredAPIUpdate


router = APIRouter(
    prefix="/api-registry",
    tags=["API Registry"],
)


@router.post(
    "",
    response_model=RegisteredAPIRead,
    status_code=status.HTTP_201_CREATED,
)
def register_api(
    api_data: RegisteredAPICreate,
    db: Session = Depends(get_db),
):
    if api_data.environment == "sandbox" and not sandbox_url(api_data.base_url):
        raise HTTPException(422, "Invalid sandbox registration.")
    existing_api = db.scalar(
        select(RegisteredAPI).where(
            RegisteredAPI.base_url == api_data.base_url
        )
    )

    if existing_api:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="An API with this base URL is already registered.",
        )

    new_api = RegisteredAPI(**api_data.model_dump())

    db.add(new_api)

    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="An API with this base URL is already registered.",
        )

    db.refresh(new_api)

    return new_api


@router.get(
    "",
    response_model=list[RegisteredAPIRead],
)
def list_registered_apis(
    skip: int = Query(default=0, ge=0),
    limit: int = Query(default=50, ge=1, le=100),
    db: Session = Depends(get_db),
):
    statement = (
        select(RegisteredAPI)
        .order_by(RegisteredAPI.id)
        .offset(skip)
        .limit(limit)
    )

    return db.scalars(statement).all()


@router.get(
    "/{api_id}",
    response_model=RegisteredAPIRead,
)
def get_registered_api(
    api_id: int,
    db: Session = Depends(get_db),
):
    registered_api = db.get(RegisteredAPI, api_id)

    if registered_api is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Registered API not found.",
        )

    return registered_api


@router.patch(
    "/{api_id}",
    response_model=RegisteredAPIRead,
)
def update_registered_api(
    api_id: int,
    api_data: RegisteredAPIUpdate,
    db: Session = Depends(get_db),
):
    registered_api = db.get(RegisteredAPI, api_id)

    if registered_api is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Registered API not found.",
        )

    updates = api_data.model_dump(exclude_unset=True)

    if not updates:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="At least one field must be provided for an update.",
        )

    if updates.get("environment", registered_api.environment) == "sandbox" and not sandbox_url(
        updates.get("base_url", registered_api.base_url)
    ):
        raise HTTPException(422, "Invalid sandbox registration.")
    if "base_url" in updates:
        existing_api = db.scalar(
            select(RegisteredAPI).where(
                RegisteredAPI.base_url == updates["base_url"],
                RegisteredAPI.id != api_id,
            )
        )

        if existing_api:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="Another API with this base URL is already registered.",
            )

    for field, value in updates.items():
        setattr(registered_api, field, value)

    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="The update conflicts with an existing API registration.",
        )

    db.refresh(registered_api)

    return registered_api
