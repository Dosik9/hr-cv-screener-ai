import io
from pypdf import PdfReader
from docx import Document
import json
from openai import AsyncOpenAI
from app.config import settings
from app.schemas import LLMScoreResponse

def extract_text_from_pdf(file_bytes: bytes) -> str:
    # вытаскивает текст из PDF файла с постраничной разметкой для ИИ
    pdf_file = io.BytesIO(file_bytes)
    reader = PdfReader(pdf_file)
    extracted_pages = []
    
    for page_num, page in enumerate(reader.pages):
        page_text = page.extract_text()
        if page_text:
            # Оборачиваем текст каждой страницы в маркеры
            extracted_pages.append(f"--- СТРАНИЦА {page_num + 1} ---\n{page_text}")
            
    return "\n\n".join(extracted_pages).strip()


def extract_text_from_docx(file_bytes: bytes) -> str:
    """вытаскивает текст из DOCX файла"""
    docx_file = io.BytesIO(file_bytes)
    doc = Document(docx_file)
    text = ""
    for paragraph in doc.paragraphs:
        if paragraph.text:
            text += paragraph.text + "\n"
    return text.strip()


def parse_cv_file(filename: str, file_bytes: bytes) -> str:
    """определяет тип файла по расширению и возвращает текст"""
    ext = filename.split(".")[-1].lower()
    if ext == "pdf":
        return extract_text_from_pdf(file_bytes)
    elif ext == "docx":
        return extract_text_from_docx(file_bytes)
    else:
        raise ValueError("Неподдерживаемый формат файла. Разрешены только PDF и DOCX.")
    

# инициализируем асинхронного клиента для Ollama
llm_client = AsyncOpenAI(
    base_url=settings.LOCAL_LLM_BASE_URL,
    api_key="ollama" # для ollama ключ может быть любым фейковым словом
)


async def analyze_cv_with_llm(cv_text: str, vacancy_requirements: str) -> LLMScoreResponse:
    """отправляет резюме и требования вакансии в Ollama для скоринг"""

    system_prompt = (
        "Ты HR-эксперт.\n\n"
        "Сравни резюме и вакансию.\n\n"
        "Оцени соответствие кандидата от 0 до 100:\n"
        "- 80-100: хорошо подходит.\n"
        "- 50-79: подходит частично.\n"
        "- 0-49: подходит слабо.\n\n"
        "Учитывай:\n"
        "1. Основные требования вакансии.\n"
        "2. Навыки и технологии.\n"
        "3. Опыт работы.\n\n"
        "Используй только данные из вакансии и резюме.\n\n"
        "Поле 'score' должно быть целым числом (integer) от 0 до 100.\n\n"
        "Ответь только в JSON:\n"
        "{\n"
        "  'name': 'Имя кандидата',\n"
        "  'score': 0,\n"
        "  'summary': 'Причина оценки.'\n"
        "}"

    )

    user_content = f"Требования вакансии:\n{vacancy_requirements}\n\nТекст резюме:\n{cv_text}"

    try:
        response = await llm_client.chat.completions.create(
            model=settings.LOCAL_LLM_MODEL,
            messages=[
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": user_content}
            ],
            temperature=0.2 # низкая температура для более строгих и стабильных ответов
        )

        # получаем строку ответа
        result_text = response.choices[0].message.content.strip()

        # на случай, если модель все таки обернула JSON в ```json ... ```, очистим ее
        if result_text.startswith("```json"):
            result_text = result_text.replace("```json", "").replace("```", "").strip()
        elif result_text.startswith("```"):
            result_text = result_text.replace("```","").strip()

        # парсим строку в python-словарь
        data = json.loads(result_text)

        # валидируем через pydantic-схему
        return LLMScoreResponse(**data)
    
    except Exception as e:
        # если ИИ выдал кривой JSON или упал, возвращаем дефолтные безопасные данные
        print(f"ошибка при работе ИИ: {e}")
        return LLMScoreResponse(
            name="ошибка парсинга",
            score=0,
            summary=f"не удалось получить корректный ответ от ИИ модели. Ошибка: {str(e)}"
        )


async def compare_two_candidates(vacancy_reqs: str, cand1: dict, cand2: dict) -> str:
    """
    Просит модель Ollama сравнить двух кандидатов бок о бок 
    в контексте требований вакансии через общий llm_client.
    """
    system_prompt = (
        "Ты — опытный IT-рекрутер и эксперт по подбору персонала.\n"
        "Твоя задача — сделать строгое, объективное сравнение двух кандидатов бок о бок.\n"
        "Пиши кратко, ёмко (до 5-6 предложений), без лишних приветствий и вступлений."
    )

    user_content = (
        f"ТРЕБОВАНИЯ ВАКАНСИИ:\n{vacancy_reqs}\n\n"
        f"КАНДИДАТ 1:\nИмя: {cand1['name']}\nОценка: {cand1['score']}/100\nРезюме: {cand1['summary']}\n\n"
        f"КАНДИДАТ 2:\nИмя: {cand2['name']}\nОценка: {cand2['score']}/100\nРезюме: {cand2['summary']}\n\n"
        f"ЗАДАЧА:\n"
        f"1. В чем ключевое отличие их навыков?\n"
        f"2. Кто из них объективно сильнее подходит под стек вакансии и почему?"
    )

    try:
        response = await llm_client.chat.completions.create(
            model=settings.LOCAL_LLM_MODEL,
            messages=[
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": user_content}
            ],
            temperature=0.3
        )

        return response.choices[0].message.content.strip()
    
    except Exception as e:
        print(f"Ошибка при работе ИИ-сравнения: {e}")
        return f"Не удалось получить корректный аналитический ответ от ИИ. Ошибка: {str(e)}"