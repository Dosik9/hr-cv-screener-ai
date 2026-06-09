import io
from pypdf import PdfReader

def extract_text_from_pdf(file_bytes: bytes) -> str:
    """
    Принимает байты PDF-файла, бережно извлекает из него текст 
    постранично и склеивает его в чистую строку для ИИ.
    """
    try:
        # читаем байты как файловый поток в оперативной памяти
        pdf_stream = io.BytesIO(file_bytes)
        reader = PdfReader(pdf_stream)

        extracted_pages = []
        for page_num, page in enumerate(reader.pages):
            text = page.extract_text()
            if text:
                extracted_pages.append(f"--- СТРАНИЦА {page_num+1} ----\n{text}")

        # соединяем страницы и убираем лишние пробелы на стыках
        full_text = "\n\n".join(extracted_pages)
        return full_text.strip()
    
    except Exception as e:
        # Если файл поврежден, возвращаем понятную ошибку
        raise ValueError(f"Ошибка при парсинге PDF-документа: {str(e)}")
