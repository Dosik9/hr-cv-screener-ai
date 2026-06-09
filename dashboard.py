import streamlit as st
import httpx
import pandas as pd
import io
import os

FASTAPI_URL = os.getenv("FASTAPI_URL", "http://127.0.0.1:8000")

st.set_page_config(page_title="AI HR Screener", layout = "wide")

st.title("💼 AI HR CV Screener — Панель управления")
st.write("Автоматизируйте первичный отбор кандидатов с помощью локального ИИ.")

# вспомогательныя функция для получения списка вакансий с бэкенда
def fetch_vacancies():
    try:
        response = httpx.get(f"{FASTAPI_URL}/vacancies")
        if response.status_code == 200:
            return response.json()
    
    except Exception as e:
        st.error(f"Не удалось загрузить вакансии: {e}")
    
    return []


# загружаем актуальный список вакансий при каждом обновлении страницы
vacancies_list = fetch_vacancies()


# разделяем интерфейс на две вкладки 
tab1, tab2, tab3, tab4 = st.tabs(["🆕 Создать вакансию", "📄 Загрузить резюме", "📊 Список кандидатов", "A/B Сравнение"])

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
                    # st.rerun() # перезапускаем интерфейс, чтобы выподающие списки сразу обнавились
                   
                else:
                    st.error(f"Ошибка сервера: {response.text}")
           
            except Exception as e:
                st.error(f"Не удалось подключиться к бэкенду: {e}")

# вкладка 2 : загрузка резюме
with tab2:
    st.header("Скрининг резюме")

    if not vacancies_list:
        st.info("Сначала создайте хотя бы одну вакансию на вкладке 'Создать вакансию'.")
    else:
        # формируем словарь для выпадающего списка: {"Название вакансии (ID: 1)": 1}
        vacancy_options = {f"{v['title']} (ID: {v['id']})": v['id'] for v in vacancies_list}

        # выпадающий список
        selected_vac_name = st.selectbox("Выберите вакансию для привязки кандидата", options=list(vacancy_options.keys()), key="upload_box")
        vacancy_id = vacancy_options[selected_vac_name]
        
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

                        # Извлекаем ФИО напрямую из корня ответа бэкенда
                        candidate_name = result.get("name") or "Не указано"
                        st.subheader(f"Кандидат: {candidate_name}")

                        # цветной индекатор скоринга
                        score = result.get('score', 0)
                        if score >= 80:
                            st.metric(label="Рейтинг соответсвия", value=f"{score} / 100", delta="Рекомендуется")
                        elif score >= 50:
                            st.metric(label="Рейтинг соответствия", value=f"{score} / 100", delta="Можно рассмотреть", delta_color="off")
                        else:
                            st.metric(label="Рейтинг соответствия", value=f"{score} / 100", delta="- Не подходит", delta_color="inverse")

                        st.markdown("### 📝 Заключение ИИ:")
                        st.info(result.get("summary") or "Заключение отсутствует.")

                    else:
                        st.error(f"Ошибка бэкенда: {response.json().get('detail', 'Неизвестная ошибка')}")
                
                except Exception as e:
                    st.error(f"Ошибка при обработке: {e}")


# вкладка 3: просмотр кандидатов
with tab3:
    st.header("Аналитиака по вакансии")

    if not vacancies_list:
        st.info("Нет созданных вакансий для отображения аналитики.")
    else:
        # создаем словарь для выпадающего списка
        vacancy_options_3 = {f"{v['title']} (ID: {v['id']})": v['id'] for v in vacancies_list}
        selected_vac_name_3 = st.selectbox("Выберите вакансию для просмотра результатов", options=list(vacancy_options_3.keys()), key="search_box")
        search_vacancy_id = vacancy_options_3[selected_vac_name_3]

        # кнопка для отображения на экране
        if st.button("Показать кандидатов"):
            try:
                response = httpx.get(f"{FASTAPI_URL}/vacancies/{search_vacancy_id}/candidates")

                if response.status_code == 200:
                    candidates = response.json()

                    if not candidates:
                        st.info("В эту вакансию еще не загружали резюме.")
                    else:
                        # st.write(f"Найдено кандидатов: {len(candidates)}")

                        # превращаем список кандидатов (JSON) в DataFrame (таблицу Pandas)
                        df = pd.DataFrame(candidates)
                        total_cvs = len(df)
                        avg_score = int(df['score'].mean()) # считаем средний балл воронки

                        # метрики
                        col1, col2 = st.columns(2)
                        with col1:
                            st.metric(label="Всего резюме обработано", value=total_cvs)
                        with col2:
                            # подсвечиваем средний балл цветом в зависимости от качества кандидатов
                            st.metric(label="Средний балл оценки", value=f"{avg_score} / 100")
                        
                        st.markdown("### Распределение оценок кандидатов")

                        # делаем красивую группировку по диапазонам баллов для графика
                        bins = [0, 50, 80, 100]
                        labels = ['Не подходит (<50)', 'Можно рассмотреть (50-80)', 'Рекомендуется (80+)']
                        cat_type = pd.api.types.CategoricalDtype(categories=labels, ordered=True)

                        # добавляем в DataFrame колонку с категорией
                        df['Категория'] = pd.cut(df['score'], bins=bins, labels=labels, include_lowest=True)
                        df['Категория'] = df['Категория'].astype(cat_type)

                        # упорядываем тип
                        chart_data = df['Категория'].value_counts().reindex(labels).reset_index()
                        chart_data.columns = ['Статус соответсвия', 'Количество кандидатов']

                        # отрисовываем горизонтальный столбчатый график прямо в Streamlit
                        st.bar_chart(
                            data = chart_data,
                            x='Статус соответсвия',
                            y='Количество кандидатов',
                            color='#ff4b4b',
                            width='stretch'
                        )
                        st.markdown("---")

                        # переименовываем колонки для красоты в Excel и выбираем нужные
                        df_excel = df[['name', 'score', 'summary']].rename(columns={
                            'name':'ФИО Кандидата',
                            'score': 'Рейтинг ИИ (0-100)',
                            'summary': 'Заключение искусственного интелекта'
                        })

                        # генерируем Excel-файл в оперативной памяти (в байтовом потоке)
                        buffer = io.BytesIO()
                        with pd.ExcelWriter(buffer, engine='openpyxl') as writer:
                            df_excel.to_excel(writer, index=False, sheet_name='Кандидаты')
                        
                        # сбрасываем указатель потока в начало
                        buffer.seek(0)

                        # специальная кнопка Streamlit для скачивания бинарных файлов
                        st.download_button(
                            label="📥 Скачать отчет в Excel",
                            data=buffer,
                            file_name=f"candidates_vacancy_{search_vacancy_id}.xlsx",
                            mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
                        )
                        st.markdown("---")

                        # переводим список словарей в красивую таблицу Streamlit
                        for idx, candidate in enumerate(candidates):
                            with st.expander(f"⭐ [Балл: {candidate['score']}/100] - {candidate['name']}"):
                                st.markdown(f"**ID Кандидата в базе:** {candidate['id']}")
                                st.markdown(f"**Рейтинг:** {candidate['score']} из 100")
                                st.markdown("**Резюме HR-ИИ:**")
                                st.info(candidate['summary'])

                else:
                    st.error(f"Ошибка: {response.json().get('detail', 'Вакансия не найдена')}")
            
            except Exception as e:
                st.error(f"Ошибка соединения с бэкендом: {e}")

    

with tab4:
    st.header("⚔️ Блиц-сравнение кандидатов (A/B Скрининг)")
    st.markdown("Выберите двух соискателей из одной вакансии, чтобы сравнить их сильные и слабые стороны бок о бок.")

    if not vacancies_list:
        st.info("Нет вакансий для сравнения.")
    else:
        # Выбор вакансии
        vacancy_options_4 = {f"{v['title']} (ID: {v['id']})": v['id'] for v in vacancies_list}
        selected_vac_name_4 = st.selectbox("Выберите вакансию для сравнения соискателей", options=list(vacancy_options_4.keys()), key="compare_vac_box")
        compare_vacancy_id = vacancy_options_4[selected_vac_name_4]

        # Нам нужно загрузить список кандидатов для выбранной вакансии
        try:
            cands_response = httpx.get(f"{FASTAPI_URL}/vacancies/{compare_vacancy_id}/candidates")
            if cands_response.status_code == 200:
                all_candidates = cands_response.json()
                
                if len(all_candidates) < 2:
                    st.warning("Для сравнения необходимо загрузить хотя бы 2 резюме по этой вакансии.")
                else:
                    # Создаем словари для выбора кандидатов
                    cand_options = {f"⭐ [{c['score']}/100] — {c['name']} (ID: {c['id']})": c for c in all_candidates}
                    
                    # Две колонки для выбора соискателей
                    col_left, col_right = st.columns(2)
                    
                    with col_left:
                        st.subheader("Кандидат А")
                        choice_a = st.selectbox("Выберите первого кандидата", options=list(cand_options.keys()), key="cand_a_box")
                        cand_a = cand_options[choice_a]
                        
                    with col_right:
                        st.subheader("Кандидат Б")
                        # По умолчанию ставим второй элемент, чтобы они не были одинаковыми
                        choice_b = st.selectbox("Выберите второго кандидата", options=list(cand_options.keys()), index=1, key="cand_b_box")
                        cand_b = cand_options[choice_b]

                    # Отображаем текущие карточки бок о бок для визуального контроля
                    st.markdown("### Сравнение анкет:")
                    c_panel_a, c_panel_b = st.columns(2)
                    with c_panel_a:
                        st.info(f"**{cand_a['name']}**\n\n**Балл:** {cand_a['score']}/100\n\n{cand_a['summary']}")
                    with c_panel_b:
                        st.info(f"**{cand_b['name']}**\n\n**Балл:** {cand_b['score']}/100\n\n{cand_b['summary']}")

                    # Кнопка ИИ-анализа
                    if st.button("⚔️ Сравнить силы кандидатов через ИИ"):
                        if cand_a['id'] == cand_b['id']:
                            st.error("Вы выбрали одного и того же кандидата. Пожалуйста, выберите разных людей.")
                        else:
                            with st.spinner("ИИ сопоставляет опыт и стек кандидатов... Пожалуйста, подождите."):
                                comp_url = f"{FASTAPI_URL}/vacancies/{compare_vacancy_id}/compare?id1={cand_a['id']}&id2={cand_b['id']}"
                                res = httpx.get(comp_url, timeout=50.0)
                                
                                if res.status_code == 200:
                                    analysis_text = res.json().get("comparison", "")
                                    st.markdown("---")
                                    st.subheader("🤖 Вердикт Искусственного Интеллекта:")
                                    st.success(analysis_text)
                                else:
                                    st.error("Не удалось получить аналитику сравнения от бэкенда.")
            else:
                st.error("Не удалось загрузить список кандидатов.")
        except Exception as e:
            st.error(f"Ошибка связи с сервером: {e}")