from sqlalchemy import Column, Integer, String, Date, ForeignKey
from database import Base

class Empleado(Base):
    __tablename__ = "empleados"
    
    id = Column(Integer, primary_key=True, index=True)
    nombre = Column(String, nullable=False)
    objetivo_fijo = Column(String, nullable=False)

class Objetivo(Base):
    __tablename__ = "objetivos"
    
    id = Column(Integer, primary_key=True, index=True)
    nombre = Column(String, nullable=False)
    horas_default = Column(Integer, nullable=False)

class TurnoEjecutado(Base):
    __tablename__ = "turnos_ejecutados"
    
    id = Column(Integer, primary_key=True, index=True)
    empleado_id = Column(Integer, ForeignKey("empleados.id"), nullable=False)
    objetivo_id = Column(Integer, ForeignKey("objetivos.id"), nullable=False)
    fecha = Column(Date, nullable=False)
    tipo_turno = Column(String, nullable=False)
    horas_computadas = Column(Integer, nullable=False)