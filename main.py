import os
import secrets
import asyncio
import calendar
from fastapi import FastAPI, Depends, HTTPException, Security
from fastapi.security import APIKeyHeader
from fastapi.middleware.cors import CORSMiddleware
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.future import select
from sqlalchemy import func, extract
from sqlalchemy.exc import OperationalError
from pydantic import BaseModel, Field

from database import engine, AsyncSessionLocal
import models
import schemas

app = FastAPI()

origenes_permitidos = [
    os.getenv("FRONTEND_URL", "http://localhost:3000")
]

app.add_middleware(
    CORSMiddleware,
    allow_origins=origenes_permitidos,
    allow_credentials=True,
    allow_methods=["GET", "POST", "PUT", "DELETE"],
    allow_headers=["Content-Type", "X-API-Key"],
)

api_key_schema = APIKeyHeader(name="X-API-Key")


async def validar_api_key(api_key: str = Security(api_key_schema)):
    secreto_servidor = os.getenv("API_KEY_SECRET")
    if not secreto_servidor or not secrets.compare_digest(api_key, secreto_servidor):
        raise HTTPException(
            status_code=403,
            detail="Fallo de Seguridad: API Key denegada o inexistente.",
        )


async def get_db():
    async with AsyncSessionLocal() as session:
        yield session


@app.on_event("startup")
async def init_tables():
    max_retries = 5
    retry_delay = 2
    for attempt in range(max_retries):
        try:
            async with engine.begin() as conn:
                await conn.run_sync(models.Base.metadata.create_all)
            print("Conexión exitosa y tablas creadas.")
            break
        except OperationalError:
            print(f"Esperando a PostgreSQL... Reintento {attempt + 1}/{max_retries}")
            await asyncio.sleep(retry_delay)
            if attempt == max_retries - 1:
                raise


@app.get("/")
async def root():
    return {"status": "CorpGuard Enterprise API Operational."}


@app.post("/objetivos/", response_model=schemas.ObjetivoResponse, dependencies=[Depends(validar_api_key)])
async def crear_objetivo(objetivo: schemas.ObjetivoCreate, db: AsyncSession = Depends(get_db)):
    nuevo_objetivo = models.Objetivo(nombre=objetivo.nombre, horas_default=objetivo.horas_default)
    db.add(nuevo_objetivo)
    await db.commit()
    await db.refresh(nuevo_objetivo)
    return nuevo_objetivo


@app.post("/empleados/", response_model=schemas.EmpleadoResponse, dependencies=[Depends(validar_api_key)])
async def crear_empleado(empleado: schemas.EmpleadoCreate, db: AsyncSession = Depends(get_db)):
    nuevo_empleado = models.Empleado(nombre=empleado.nombre, objetivo_fijo=empleado.objetivo_fijo)
    db.add(nuevo_empleado)
    await db.commit()
    await db.refresh(nuevo_empleado)
    return nuevo_empleado


@app.post("/turnos/", response_model=schemas.TurnoEjecutadoResponse, dependencies=[Depends(validar_api_key)])
async def registrar_turno(turno: schemas.TurnoEjecutadoCreate, db: AsyncSession = Depends(get_db)):
    dias_del_mes = calendar.monthrange(turno.fecha.year, turno.fecha.month)[1]
    limite_horas = 208 if dias_del_mes == 31 else 200

    query = select(func.coalesce(func.sum(models.TurnoEjecutado.horas_computadas), 0)).where(
        models.TurnoEjecutado.empleado_id == turno.empleado_id,
        extract("year", models.TurnoEjecutado.fecha) == turno.fecha.year,
        extract("month", models.TurnoEjecutado.fecha) == turno.fecha.month,
    )
    resultado = await db.execute(query)
    horas_actuales = resultado.scalar()

    if (horas_actuales + turno.horas_computadas) > limite_horas:
        raise HTTPException(
            status_code=400,
            detail=f"Límite excedido. Empleado acumula {horas_actuales}hs. Límite: {limite_horas}hs.",
        )

    nuevo_turno = models.TurnoEjecutado(
        empleado_id=turno.empleado_id,
        objetivo_id=turno.objetivo_id,
        fecha=turno.fecha,
        tipo_turno=turno.tipo_turno,
        horas_computadas=turno.horas_computadas,
    )
    db.add(nuevo_turno)
    await db.commit()
    await db.refresh(nuevo_turno)
    return nuevo_turno


@app.get("/empleados/", response_model=list[schemas.EmpleadoResponse], dependencies=[Depends(validar_api_key)])
async def obtener_empleados(db: AsyncSession = Depends(get_db)):
    resultado = await db.execute(select(models.Empleado))
    return resultado.scalars().all()


@app.get("/objetivos/", response_model=list[schemas.ObjetivoResponse], dependencies=[Depends(validar_api_key)])
async def obtener_objetivos(db: AsyncSession = Depends(get_db)):
    resultado = await db.execute(select(models.Objetivo))
    return resultado.scalars().all()


@app.get("/reporte/{empleado_id}/{year}/{month}", dependencies=[Depends(validar_api_key)])
async def reporte_mensual(empleado_id: int, year: int, month: int, db: AsyncSession = Depends(get_db)):
    query = select(models.TurnoEjecutado).where(
        models.TurnoEjecutado.empleado_id == empleado_id,
        extract("year", models.TurnoEjecutado.fecha) == year,
        extract("month", models.TurnoEjecutado.fecha) == month,
    )
    resultado = await db.execute(query)
    turnos = resultado.scalars().all()

    total_horas = sum(t.horas_computadas for t in turnos)
    return {
        "empleado_id": empleado_id,
        "periodo": f"{year}-{month:02d}",
        "total_horas_ejecutadas": total_horas,
        "desglose_turnos": turnos,
    }


@app.get("/turnos/mensual/{year}/{month}", response_model=list[schemas.TurnoEjecutadoResponse], dependencies=[Depends(validar_api_key)])
async def obtener_todos_los_turnos_del_mes(year: int, month: int, db: AsyncSession = Depends(get_db)):
    query = select(models.TurnoEjecutado).where(
        extract("year", models.TurnoEjecutado.fecha) == year,
        extract("month", models.TurnoEjecutado.fecha) == month,
    )
    resultado = await db.execute(query)
    return resultado.scalars().all()


class EmpleadoUpdate(BaseModel):
    objetivo_fijo: str = Field(..., min_length=2, max_length=50)


@app.delete("/turnos/{turno_id}", dependencies=[Depends(validar_api_key)])
async def eliminar_turno(turno_id: int, db: AsyncSession = Depends(get_db)):
    resultado = await db.execute(select(models.TurnoEjecutado).where(models.TurnoEjecutado.id == turno_id))
    turno = resultado.scalar_one_or_none()
    if not turno:
        raise HTTPException(status_code=404, detail="Turno no encontrado")
    await db.delete(turno)
    await db.commit()
    return {"status": "Turno eliminado exitosamente"}


@app.put("/empleados/{empleado_id}", response_model=schemas.EmpleadoResponse, dependencies=[Depends(validar_api_key)])
async def actualizar_empleado(empleado_id: int, empleado_data: EmpleadoUpdate, db: AsyncSession = Depends(get_db)):
    resultado = await db.execute(select(models.Empleado).where(models.Empleado.id == empleado_id))
    empleado = resultado.scalar_one_or_none()
    if not empleado:
        raise HTTPException(status_code=404, detail="Empleado no encontrado")
    empleado.objetivo_fijo = empleado_data.objetivo_fijo
    await db.commit()
    await db.refresh(empleado)
    return empleado


@app.delete("/empleados/{empleado_id}", dependencies=[Depends(validar_api_key)])
async def eliminar_empleado(empleado_id: int, db: AsyncSession = Depends(get_db)):
    turnos_query = select(models.TurnoEjecutado).where(models.TurnoEjecutado.empleado_id == empleado_id)
    resultado_turnos = await db.execute(turnos_query)
    for turno in resultado_turnos.scalars().all():
        await db.delete(turno)

    resultado = await db.execute(select(models.Empleado).where(models.Empleado.id == empleado_id))
    empleado = resultado.scalar_one_or_none()
    if not empleado:
        raise HTTPException(status_code=404, detail="Empleado no encontrado")
    await db.delete(empleado)
    await db.commit()
    return {"status": "Empleado y sus turnos eliminados exitosamente"}