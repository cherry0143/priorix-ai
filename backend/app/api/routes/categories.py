from __future__ import annotations

from fastapi import APIRouter, Depends
from sqlalchemy import func, select

from app.api.deps import ContainerDep, SessionDep, require_admin
from app.core.exceptions import ConflictError, InvalidInputError, NotFoundError
from app.models import Category
from app.schemas.category import CategoryCreate, CategoryOut, CategoryUpdate

router = APIRouter(prefix="/categories", tags=["Categories"])


@router.get("", response_model=list[CategoryOut], summary="List categories")
def list_categories(session: SessionDep, active_only: bool = False):
    query = select(Category).order_by(Category.name)
    return list(session.scalars(query.where(Category.is_active) if active_only else query))


@router.post("", response_model=CategoryOut, dependencies=[Depends(require_admin)], status_code=201, summary="Create a category")
def create_category(request: CategoryCreate, container: ContainerDep, session: SessionDep):
    """Applies to the next analysed email without a restart. New categories are matched by
    meaning, so give a description or example phrases."""
    if not request.description.strip() and not request.example_phrases:
        raise InvalidInputError("Provide a description or at least one example phrase")
    if session.scalars(select(Category).where(func.lower(Category.name) == request.name.lower())).first():
        raise ConflictError(f"Category '{request.name}' already exists")
    now = container.clock.real_now()
    category = Category(**request.model_dump(), created_at=now, updated_at=now)
    with container.pipeline.write_lock:
        session.add(category)
        session.commit()
    return category


@router.patch("/{category_id}", response_model=CategoryOut, dependencies=[Depends(require_admin)], summary="Update or disable a category")
def update_category(category_id: int, request: CategoryUpdate, container: ContainerDep, session: SessionDep):
    category = session.get(Category, category_id)
    if category is None:
        raise NotFoundError(f"Category {category_id} does not exist")
    changes = {k: v for k, v in request.model_dump(exclude_unset=True).items() if v is not None}
    if not changes:
        raise InvalidInputError("No changes were provided")
    with container.pipeline.write_lock:
        for field, value in changes.items():
            setattr(category, field, value)
        category.updated_at = container.clock.real_now()
        session.commit()
    return category
