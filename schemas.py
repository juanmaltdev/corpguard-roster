from pydantic import BaseModel, Field
from datetime import date

class ObjetivoCreate(BaseModel):
    nombre: str = Field(..., min_length=2, max_length=50)
    horas_default: int = Field(..., ge=0, le=24)

class EmpleadoCreate(BaseModel):
    nombre: str = Field(..., min_length=3, max_length=100)
    objetivo_fijo: str = Field(..., min_length=2, max_length=50)

class TurnoEjecutadoCreate(BaseModel):
    empleado_id: int = Field(..., gt=0)
    objetivo_id: int = Field(..., gt=0)
    fecha: date
    tipo_turno: str = Field(..., min_length=1, max_length=20)
    horas_computadas: int = Field(..., ge=0, le=24)

class ObjetivoResponse(ObjetivoCreate):
    id: int
    class Config:
        from_attributes = True

class EmpleadoResponse(EmpleadoCreate):
    id: int
    class Config:
        from_attributes = True

class TurnoEjecutadoResponse(TurnoEjecutadoCreate):
    id: int
    class Config:
        from_attributes = True