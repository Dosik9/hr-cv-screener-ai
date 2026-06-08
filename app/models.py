from sqlalchemy import String, Text, Integer, ForeignKey, Boolean
from sqlalchemy.orm import Mapped, mapped_column, relationship
from app.database import Base

class Vacancy(Base):
    __tablename__ = "vacancies"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    title: Mapped[str] = mapped_column(String(255), nullable=False)
    requirements: Mapped[str] = mapped_column(Text, nullable=False)

    # Связь с кандидатами
    candidates: Mapped[list["Candidate"]] = relationship("Candidate", back_populates = "vacancy", cascade="all, delete-orphan")

class Candidate(Base):
    __tablename__ = "candidates"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    vacancy_id: Mapped[int] = mapped_column(Integer, ForeignKey("vacancies.id"), nullable=False)

    name: Mapped[str] = mapped_column(String(255), nullable=True) # Имя вытащит ИИ
    score: Mapped[int] = mapped_column(Integer, nullable=False)   # Итоговый балл (0-100)
    summary: Mapped[str] = mapped_column(Text, nullable=True)     # Краткое саммари опыта от ИИ
    raw_text: Mapped[str] = mapped_column(Text, nullable=False)    # Полный распарсенный текст резюме

    # Связь обратная
    vacancy: Mapped["Vacancy"] = relationship("Vacancy", back_populates="candidates")