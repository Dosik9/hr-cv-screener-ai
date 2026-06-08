from pydantic import BaseModel

# схемы для вакансий
class VacancyCreate(BaseModel):
    title: str
    requirements: str

class VacancyResponse(BaseModel):
    id: int
    title: str
    requirements: str

    class Config:
        from_attributes = True # позволяет Pydantic читать данные прямо из моделей SQLAlchemy


# схема ответа по кандидаьъту (пока базовая)
class CandidateResponse(BaseModel):
    id: int
    vacancy_id: int
    name: str | None
    score: int 
    summary: str | None

    class Config:
        from_attributes = True


# Pydantic-валидатор для ИИ
class LLMScoreResponse(BaseModel):
    name: str
    score: int
    summary: str