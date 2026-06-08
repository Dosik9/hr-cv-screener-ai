import io
from pypdf import PdfReader
from docx import Document
import json
from openai import AsyncOpenAI
from app.config import settings
from app.schemas import LLMScoreResponse

def extract_text_from_pdf(file_bytes: bytes) -> str:
    # вытаскивает текст из PDF файла
    pdf_file = io.BytesIO(file_bytes)
    reader = PdfReader(pdf_file)
    text = ""
    for page in reader.pages:
        page_text = page.extract_text()
        if page_text:
            text += page_text + "\n"
    return text.strip()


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
        "Ты — профессиональный ИИ-рекрутер. Твоя задача — проанализировать текст резюме кандидата "
        "и сопоставить его с требованиями вакансии.\n"
        "Выстави общую оценку соответствия (score) от 0 до 100.\n"
        "Найди имя кандидата. Если имя не найдено, напиши 'Неизвестный'.\n"
        "Напиши краткое саммари (2-3 предложения) по кандидату: его сильные стороны и чего не хватает.\n"
        "ТЫ ДОЛЖЕН ПИСАТЬ ТЕКСТ В ПОЛЯХ 'name' И 'summary' СТРОГО НА РУССКОМ ЯЗЫКЕ. \n"
        "Ты ДОЛЖЕН ответить СТРОГО в формате JSON, без лишних слов, разметки markdown или мыслей. "
        "JSON должен содержать точно три поля: 'name', 'score' (интеджер), 'summary'."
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


