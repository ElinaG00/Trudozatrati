# layouts.py
import streamlit as st
from callbacks import *
from datetime import date
from utils.data_loader import df, df2

def show_filters():
    """Отображение фильтров в боковой панели"""
    with st.sidebar:
        st.header('🔍 Фильтры')
        
        # Даты
        min_date = df['Дата'].min()
        max_date = df['Дата'].max()
        
        try:
            date_range = st.date_input('📅 Период', [min_date, max_date])
        except:
            date_range = st.date_input('📅 Период', [min_date, max_date])
        
        # Подразделения
        deps = ['Все'] + sorted(df2['Подразделение'].dropna().unique())
        selected_deps = st.multiselect('🏢 Подразделения', deps, default=['Все'])
        
        return date_range, selected_deps

def show_dashboard():
    """Основная функция дашборда"""
    st.set_page_config(layout='wide')
    st.title('📊 ABC-XYZ анализ трудозатрат')
    
    # Фильтры
    date_range, departments = show_filters()
    
    if len(date_range) == 2:
        start, end = date_range
        
        # Загрузка данных
        with st.spinner('Загрузка данных...'):
            data, avg_hours_per_day = load_and_merge_data(start, end, departments)
        
        if data.empty:
            st.warning('⚠️ Нет данных за выбранный период')
            return
        
        # Расчеты
        abc_stats, total_hours = calculate_abc(data)
        xyz_stats = calculate_xyz(data)
        active_employees = get_active_employees_count(departments)
        # Преобразуем start и end в правильный формат для функции
        if hasattr(start, 'to_pydatetime'):
            start_date = start.to_pydatetime().date()
        else:
            start_date = start
            
        if hasattr(end, 'to_pydatetime'):
            end_date = end.to_pydatetime().date()
        else:
            end_date = end

        working_days_total = get_working_days_count(start, end)

        # Метрики
        col1, col2, col3, col4 = st.columns(4)
        with col1:
            st.metric('👥 Сотрудников', active_employees)
        with col2:
            st.metric('⏱️ Всего часов', f'{total_hours:.0f}')
        with col3:
            st.metric('📊 Среднее часов в рабочий день', f'{avg_hours_per_day:.1f}')
        with col4:
            st.metric('📅 Рабочих дней', f'{working_days_total:.0f}')
        
        # Вкладки
        tab1, tab2, tab3 = st.tabs(['📈 ABC анализ', '📊 XYZ анализ', '🎯 ABC-XYZ матрица'])
        
        with tab1:
            # Первая строка - круговая диаграмма
            fig_pie, abc_data = create_abc_chart(abc_stats, total_hours)
            st.plotly_chart(fig_pie, use_container_width=True)
            
            # Вторая строка - переключатель категорий и столбчатая диаграмма
            st.subheader('📊 Детализация по категориям')
            
            # Создаем три колонки для переключателей
            col_a, col_b, col_c = st.columns(3)
            
            with col_a:
                show_a = st.checkbox('Категория A', value=True, key='show_a')
            with col_b:
                show_b = st.checkbox('Категория B', value=False, key='show_b')
            with col_c:
                show_c = st.checkbox('Категория C', value=False, key='show_c')
            
            # Определяем, какую категорию показывать
            if show_a:
                selected_category = 'A'
            elif show_b:
                selected_category = 'B'
            elif show_c:
                selected_category = 'C'
            else:
                selected_category = None  # по умолчанию
            
            # Создаем и отображаем график для выбранной категории
            fig_bar = create_category_bar_chart(abc_data, selected_category)
            st.plotly_chart(fig_bar, use_container_width=True)
            
            # Статистика по категориям
            with st.expander('📋 Статистика по категориям ABC'):
                abc_summary = abc_stats.groupby('ABC').agg({
                    'Ф.И.': 'count',
                    'Часы': ['sum', 'mean']
                }).round(2)
                abc_summary.columns = ['Количество', 'Всего часов', 'Среднее часов']
                st.dataframe(abc_summary, use_container_width=True)
            
            with st.expander('📋 Детали ABC анализа (все сотрудники)'):
                st.dataframe(
                    abc_stats[['Ф.И.', 'Подразделение', 'Часы', 'Доля', 'Накоплено', 'ABC']],
                    use_container_width=True,
                    hide_index=True
                )
        
        with tab2:
            col1, col2 = st.columns(2)
            fig_pie, fig_scatter = create_xyz_chart(xyz_stats)
            
            with col1:
                st.plotly_chart(fig_pie, use_container_width=True)
            with col2:
                st.plotly_chart(fig_scatter, use_container_width=True)
            
            with st.expander('📋 Детали XYZ анализа'):
                st.dataframe(
                    xyz_stats[['Ф.И.', 'Среднее', 'Стд', 'CV', 'XYZ']],
                    use_container_width=True,
                    hide_index=True
                )
        
        with tab3:
            heatmap_fig, combined = create_heatmap(abc_stats, xyz_stats)
            st.plotly_chart(heatmap_fig, use_container_width=True)
            
            col1, col2 = st.columns([1, 1])
            with col1:
                st.info("""
                **📌 Интерпретация матрицы:**
                - **AX, AY, BX** - ключевые сотрудники
                - **AZ, BY** - важные, но нестабильные
                - **CY, CZ** - низкая загрузка
                """)
            

        with col1:
            st.subheader('📊 Распределение по категориям')
    
            # Статистика по комбинациям
            abc_xyz_stats = (combined.groupby(['ABC', 'XYZ'])
                            .size()
                            .reset_index(name='Количество')
                            .sort_values(['ABC', 'XYZ']))
    
            # Добавляем проценты
            total = abc_xyz_stats['Количество'].sum()
            abc_xyz_stats['%'] = (abc_xyz_stats['Количество'] / total * 100).round(1).astype(str) + '%'
    
            # Отображаем статистику
            st.dataframe(abc_xyz_stats, use_container_width=True, hide_index=True)
        with col2:
            st.markdown("---")
            st.subheader('👥 Сотрудники по категориям')
    
            # Создаем аккордеон для каждой категории
            categories_order = ['AX', 'AY', 'AZ', 'BX', 'BY', 'BZ', 'CX', 'CY', 'CZ']
    
            # Группируем сотрудников по комбинациям ABC-XYZ
            for combo in categories_order:
                abc = combo[0]
                xyz = combo[1]
        
                # Фильтруем сотрудников для данной комбинации
                employees_in_combo = combined[(combined['ABC'] == abc) & (combined['XYZ'] == xyz)]
        
                if not employees_in_combo.empty:
                    with st.expander(f"📁 Категория {combo} ({len(employees_in_combo)} чел.)"):
                        # Показываем список сотрудников с часами
                        for _, row in employees_in_combo.iterrows():
                            col_a, col_b, col_c = st.columns([2,3, 1])
                            with col_a:
                                st.write(f"• {row['Ф.И.']}")
                            with col_b:
                                st.write(f"🏢 {row.get('Подразделение', '—')}")
                            with col_c:
                                st.write(f"⏱️ {row['Часы']:.0f} ч")
                else:
                    # Если нет сотрудников, показываем серым цветом
                    with st.expander(f"📁 Категория {combo} (0 чел.)"):
                        st.caption("Нет сотрудников в этой категории")


if __name__ == '__main__':
    show_dashboard()