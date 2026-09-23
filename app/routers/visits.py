from typing import List

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from app import database, models, schemas
from app.dependencies import get_current_user

router = APIRouter(prefix="/api/visits", tags=["Visitas"])


@router.post("/", response_model=schemas.VisitOut, status_code=status.HTTP_201_CREATED)
def create_visit(
    visit_in: schemas.VisitCreate,
    db: Session = Depends(database.get_db),
    current_user: models.User = Depends(get_current_user),
):
    db_visit = models.Visit(**visit_in.model_dump())
    db.add(db_visit)
    db.commit()
    db.refresh(db_visit)
    return db_visit


@router.get("/", response_model=List[schemas.VisitOut])
def list_visits(
    skip: int = 0,
    limit: int = 100,
    db: Session = Depends(database.get_db),
    current_user: models.User = Depends(get_current_user),
):
    return db.query(models.Visit).offset(skip).limit(limit).all()


@router.get("/{visit_id}", response_model=schemas.VisitOut)
def get_visit(
    visit_id: int,
    db: Session = Depends(database.get_db),
    current_user: models.User = Depends(get_current_user),
):
    visit = db.query(models.Visit).filter(models.Visit.id == visit_id).first()
    if not visit:
        raise HTTPException(status_code=404, detail="Visita no encontrada")
    return visit


@router.patch("/{visit_id}", response_model=schemas.VisitOut)
def update_visit(
    visit_id: int,
    visit_update: schemas.VisitUpdate,
    db: Session = Depends(database.get_db),
    current_user: models.User = Depends(get_current_user),
):
    visit = db.query(models.Visit).filter(models.Visit.id == visit_id).first()
    if not visit:
        raise HTTPException(status_code=404, detail="Visita no encontrada")

    update_data = visit_update.model_dump(exclude_unset=True)
    for field, value in update_data.items():
        setattr(visit, field, value)

    db.commit()
    db.refresh(visit)
    return visit


@router.post("/{visit_id}/close", response_model=schemas.VisitOut)
def close_visit(
    visit_id: int,
    close_data: schemas.VisitClose,
    db: Session = Depends(database.get_db),
    current_user: models.User = Depends(get_current_user),
):
    visit = db.query(models.Visit).filter(models.Visit.id == visit_id).first()
    if not visit:
        raise HTTPException(status_code=404, detail="Visita no encontrada")

    visit.status = models.VisitStatus.COMPLETED
    if close_data.closing_notes is not None:
        visit.closing_notes = close_data.closing_notes

    db.commit()
    db.refresh(visit)
    return visit


@router.post("/{visit_id}/attendance", response_model=List[schemas.AttendanceOut])
def register_attendance(
    visit_id: int,
    attendances: List[schemas.AttendanceCreate],
    db: Session = Depends(database.get_db),
    current_user: models.User = Depends(get_current_user),
):
    visit = db.query(models.Visit).filter(models.Visit.id == visit_id).first()
    if not visit:
        raise HTTPException(status_code=404, detail="Visita no encontrada")

    for attendance_in in attendances:
        if attendance_in.voluntario_id is not None:
            volunteer = db.query(models.Voluntario).filter(models.Voluntario.id == attendance_in.voluntario_id).first()
            if not volunteer:
                raise HTTPException(
                    status_code=404,
                    detail=f"Voluntario con id {attendance_in.voluntario_id} no encontrado",
                )
            user_id = None
            volunteer_id = attendance_in.voluntario_id
        else:
            user = db.query(models.User).filter(models.User.id == attendance_in.user_id).first()
            if not user:
                raise HTTPException(status_code=404, detail=f"Usuario con id {attendance_in.user_id} no encontrado")
            user_id = attendance_in.user_id
            volunteer_id = None

        record = models.Attendance(
            visit_id=visit_id,
            user_id=user_id,
            voluntario_id=volunteer_id,
            status=attendance_in.status,
            notes=attendance_in.notes,
        )
        db.add(record)

    db.commit()

    created = db.query(models.Attendance).filter(models.Attendance.visit_id == visit_id).all()
    return created
