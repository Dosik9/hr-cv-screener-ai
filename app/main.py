from fastapi import FastAPI, Depends, UploadFile, File, HTTPException, Form
from contextlib import asynccontextmanager
from app.database import engine, Base, get_db
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.future import select
from app.models import Vacancy, Candidate
from app.schemas import VacancyCreate, VacancyResponse, CandidateResponse
from app.services import parse_cv_file, analyze_cv_with_llm

@asynccontextmanager
async def lifespan(app: FastAPI):
    # при старте приложения создаем все таблицы в БД, если их еще нет
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
    yield
    # тут можно прописать логику при выключении (например, закрытие соединений)
    print("Сервер выключается, чистим память...")

app = FastAPI(
    title="AI HR CV Screener API",
    version="1.0",
    lifespan=lifespan
)

@app.get("/")
async def root():
    return {"status": "working", "project": "HR CV Screener"}

# 1. Эндпоинт создания вакансии
@app.post("/vacancies", response_model=VacancyResponse)
async def create_vacancy(vacancy_data: VacancyCreate, db:AsyncSession = Depends(get_db)):
    new_vacancy = Vacancy(
        title=vacancy_data.title,
        requirements=vacancy_data.requirements
    )
    db.add(new_vacancy)
    await db.commit()   # Сохраняем в БД асинхронно
    await db.refresh(new_vacancy)   # Подтягиваем сгенерированный базой id
    return new_vacancy


# 2. Эндпоинт загрузки и парсинг резюме (Пока без ИИ, просто проверяем чтение текста!)
@app.post("/vacancies/{vacancy_id}/upload")
async def upload_cv(
    vacancy_id: int,
    file: UploadFile = File(...),
    db: AsyncSession = Depends(get_db)
):
    # Проверяем, существует ли вообще такая вакансия
    result = await db.execute(select(Vacancy).where(Vacancy.id == vacancy_id))
    vacancy = result.scalar_one_or_none()
    if not vacancy:
        raise HTTPException(status_code=404, detail="Вакансия не найдена")
    
    # upload_cv
    try:
        file_bytes = await file.read() # Читаем бинарные данные файла
        raw_text = parse_cv_file(file.filename, file_bytes) # Вытаскиваем текст с помощью нашего сервиса

        if not raw_text:
            raise HTTPException(status_code=400, detail="Не удалось извлечь текст из файла")
        
        # передаем текст резюме и требования из найденной в БД вакансии
        ai_analysis = await analyze_cv_with_llm(raw_text, vacancy.requirements)

        # сохраняем в БД реальные данные от ИИ!
        candidate = Candidate(
            vacancy_id=vacancy_id,
            name=ai_analysis.name, 
            score=ai_analysis.score, 
            summary=ai_analysis.summary,
            raw_text=raw_text 
        ) 

        db.add(candidate)
        await db.commit()
        await db.refresh(candidate)

        return{
            "status": "Успешно обработан ИИ!",
            "candidate_id": candidate.id,
            "analysis": {
                "name": candidate.name,
                "score": candidate.score,
                "summary": candidate.summary
            }
        }
    
    except ValueError as ve:
        raise HTTPException(status_code=400, detail=str(ve))
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Ошибка при обработке файла: {str(e)}")
    

 # Вывод списка кандидатов    
@app.get("/vacancies/{vacancy_id}/candidates", response_model=list[CandidateResponse])
async def get_vacancy_candidates(vacancy_id: int, db: AsyncSession = Depends(get_db)):
    """возвращает список всех кандидатов, привязанных к конкретной вакансии"""
    # проверяем есть ли вакансия
    vac_result = await db.execute(select(Vacancy).where(Vacancy.id == vacancy_id))
    if not vac_result.scalar_one_or_none():
        raise HTTPException(status_code=404, detail="Вакансия не найдена")
    
    # берем кандидатов, сортируя их по баллам от высшего к низшему
    cand_result = await db.execute(
        select(Candidate)
        .where(Candidate.vacancy_id == vacancy_id)
        .order_by(Candidate.score.desc())
    )
    return cand_result.scalars().all()

@app.get("/vacancies", response_model=list[VacancyResponse])
async def get_all_vacancies(db: AsyncSession = Depends(get_db)):
    """возвращает список всех созданных вакансий"""
    result = await db.execute(select(Vacancy))
    return result.scalars().all()

