import streamlit as st
import httpx

FASTAPI_URL = "http://127.0.0.1:8000"

st.set_page_config(page_title="AI HR Screener", layout = "wide")

st.title("💼 AI HR CV Screener — Панель управления")
st.write("Автоматизируйте первичный отбор кандидатов с помощью локального ИИ.")

# разделяем интерфейс на две вкладки 
tab1, tab2 = st.tabs(["🆕 Создать вакансию", "📄 Загрузить резюме"])

# *********** вкладка 1: создание вакансии **********
with tab1:
    st.header("Добавление новой вакансии")

    with st.form("vacancy_form"):
        title = st.text_input("Название вакансии", placeholder="Например: Python Developer")
        requirements = st.text_area(
            "Требования к кандидату",
            placeholder="Опишите стек, опыт, задачи...",
            height=200
        )
        submit_btn = st.form_submit_button("Создать вакансию")

    if submit_btn:
        if not title or not requirements:
            st.warning("Пожалуйст, заполните все поля!")
        else:
            # отправляем POST-запрос на наш FasAPI бэкенд
            try:
                response = httpx.post(
                    f"{FASTAPI_URL}/vacancies",
                    json={"title":title, "requirements":requirements}
                )
                if response.status_code == 200:
                    res_data = response.json()
                    st.success(f"Вакансия '{res_data['title']}' успешно создана с ID: {res_data['id']}! 🎉")
                else:
                    st.error(f"Ошибка сервера: {response.text}")
            except Exception as e:
                st.error(f"Не удалось подключиться к бэкенду: {e}")

# вкладка 2 : загрузка резюме
with tab2:
    st.header("Скоринг резюме")

    # ввод ID вакансии и загрузка файла
    vacancy_id = st.number_input("Введите ID вакансии для привязки", min_value=1, step=1)
    uploaded_file = st.file_uploader("Выберите файл резюме", type=["pdf", "docx"])

    if st.button("Запустить ИИ-анализ") and uploaded_file is not None:
        with st.spinner("Локальная модель Qwen2.5-Coder анализирует резюме... Подождите..."):
            # подготавливаем файл для отправки через multipart/form-data
            files = {"file": (uploaded_file.name, uploaded_file.getvalue(), uploaded_file.type)}

            try:
                response = httpx.post(
                    f"{FASTAPI_URL}/vacancies/{vacancy_id}/upload",
                    files=files,
                    timeout=60.0 # даем модели до 60 секунд на "подумать"
                )

                if response.status_code == 200:
                    result = response.json()
                    st.success("Анализ завершен успешно!")

                    # красиво выводим карточку кандидата
                    analysis = result["analysis"]

                    st.subheader(f"Кандидат: {analysis['name']}")

                    # цветной индекатор скоринга
                    score = analysis["score"]
                    if score >= 80:
                        st.metric(label="Рейтинг соответсвия", value=f"{score} / 100", delta="Рекомендуется")
                    elif score >= 50:
                        st.metric(label="Рейтинг соответствия", value=f"{score} / 100", delta="Можно рассмотреть", delta_color="off")
                    else:
                        st.metric(label="Рейтинг соответствия", value=f"{score} / 100", delta="- Не подходит", delta_color="inverse")

                    st.markdown("### 📝 Заключение ИИ:")
                    st.info(analysis["summary"])

                else:
                    st.error(f"Ошибка бэкенда: {response.json().get('detail', 'Неизвестная ошибка')}")
            
            except Exception as e:
                st.error(f"Ошибка при обработке: {e}")
