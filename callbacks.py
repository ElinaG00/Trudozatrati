# callbacks.py
import pandas as pd
import numpy as np
import plotly.express as px
import plotly.graph_objects as go
from datetime import datetime, date
from workalendar.europe import Russia
from utils.data_loader import df, df2


# Инициализация производственного календаря
production_calendar = Russia()

def is_working_day(date_obj):
    """Проверка, является ли день рабочим"""
    if isinstance(date_obj, pd.Timestamp):
        date_obj = date_obj.to_pydatetime().date()
    elif hasattr(date_obj, 'to_pydatetime'):
        date_obj = date_obj.to_pydatetime().date()
    elif isinstance(date_obj, datetime):
        date_obj = date_obj.date()
    return production_calendar.is_working_day(date_obj)

def get_working_days_count(start_date, end_date):
    """Подсчет количества рабочих дней в диапазоне"""
    # Приводим к типу date
    if hasattr(start_date, 'to_pydatetime'):
        start_date = start_date.to_pydatetime().date()
    elif isinstance(start_date, pd.Timestamp):
        start_date = start_date.to_pydatetime().date()
    elif isinstance(start_date, datetime):
        start_date = start_date.date()
        
    if hasattr(end_date, 'to_pydatetime'):
        end_date = end_date.to_pydatetime().date()
    elif isinstance(end_date, pd.Timestamp):
        end_date = end_date.to_pydatetime().date()
    elif isinstance(end_date, datetime):
        end_date = end_date.date()
    
    working_days = 0
    current = start_date
    from datetime import timedelta
    
    while current <= end_date:
        if production_calendar.is_working_day(current):
            working_days += 1
        current += timedelta(days=1)
    
    return working_days

def get_holidays(year):
    """Получение списка праздников за год"""
    holidays = production_calendar.holidays(year)
    return [(date_obj, name) for date_obj, name in holidays]

def load_and_merge_data(start_date, end_date, departments):
    """Загрузка и объединение данных с фильтрацией"""
    # Фильтр по дате
    mask = (df['Дата'] >= pd.to_datetime(start_date)) & (df['Дата'] <= pd.to_datetime(end_date))
    # Количество рабочих дней в периоде
    working_days_total = get_working_days_count(start_date, end_date)

    filtered_df = df.loc[mask].copy()
    
    actual_employees = df2['Ф.И.'].dropna().unique()
    filtered_df = filtered_df[filtered_df['Ф.И.'].isin(actual_employees)]
    
    # Объединение с df2 по Ф.И.
    merged = filtered_df.merge(df2, on='Ф.И.', how='left')
    
    # Фильтр по подразделениям
    if departments and 'Все' not in departments:
        merged = merged[merged['Подразделение'].isin(departments)]
    
    # Общее количество часов по всем сотрудникам
    total_hours = merged['Часы'].sum()
    # Среднее количество часов в рабочий день
    avg_hours_per_working_day = total_hours / working_days_total if working_days_total > 0 else 0
    
    return merged, avg_hours_per_working_day

def get_active_employees_count(departments=None):
    """Получение количества актуальных сотрудников из df2 с учетом фильтра по подразделениям"""
    if departments and 'Все' not in departments:
        return len(df2[df2['Подразделение'].isin(departments)])
    else:
        return len(df2)

def calculate_abc(data):
    """ABC анализ по сумме часов"""
    # Группировка по сотрудникам
    stats = data.groupby('Ф.И.').agg({
        'Часы': 'sum',
        'Фамилия': 'first',
        'Имя': 'first',
        'Подразделение': 'first'
    }).reset_index()
    
    # Расчет долей
    total = stats['Часы'].sum()
    stats = stats.sort_values('Часы', ascending=False)
    stats['Доля'] = (stats['Часы'] / total * 100).round(2)
    stats['Накоплено'] = stats['Доля'].cumsum()
    
    # Категории ABC
    stats['ABC'] = 'C'
    stats.loc[stats['Накоплено'] <= 80, 'ABC'] = 'A'
    stats.loc[(stats['Накоплено'] > 80) & (stats['Накоплено'] <= 95), 'ABC'] = 'B'
    
    return stats, total

def calculate_xyz(data):
    """XYZ анализ по вариабельности часов"""
    stats = data.groupby('Ф.И.').agg({
        'Часы': ['std', 'mean']
    }).round(2)
    stats.columns = ['Стд', 'Среднее']
    stats = stats.reset_index()
    
    # Коэффициент вариации
    stats['CV'] = (stats['Стд'] / stats['Среднее'] * 100).round(2)
    stats['CV'] = stats['CV'].fillna(0).replace([np.inf, -np.inf], 0)
    
    # Категории XYZ
    stats['XYZ'] = 'Z'
    stats.loc[stats['CV'] <= 10, 'XYZ'] = 'X'
    stats.loc[(stats['CV'] > 10) & (stats['CV'] <= 25), 'XYZ'] = 'Y'
    
    return stats

def create_abc_chart(data, total):
    """График ABC анализа"""
    # Pie chart
    # Создаем словарь с пояснениями
    category_descriptions = {
        'A': 'A (Обеспечивают 80% часов компании)',
        'B': 'B (Обеспечивают 15% часов компании)',
        'C': 'C (Обеспечивают 5% часов компании)'
    }
    abc_counts = data['ABC'].value_counts().reset_index()
    abc_counts.columns = ['Категория', 'Количество']
    abc_counts['Категория_с_описанием'] = abc_counts['Категория'].map(category_descriptions)

    fig_pie = go.Figure(data=[go.Pie(
        labels=abc_counts['Категория_с_описанием'], 
        values=abc_counts['Количество'],
        marker=dict(colors=['#2ecc71', '#f1c40f', '#e74c3c']),
        textinfo='percent',
        texttemplate='%{percent:.0%}',
        hole=.3,
        hovertemplate='<b>%{label}</b><br>Количество: %{value}<br>Процент: %{percent}<extra></extra>'
    )])
    fig_pie.update_layout(title='Распределение по категориям ABC', height=350)
    return fig_pie, data


def create_category_bar_chart(data, category):
    """Создание столбчатой диаграммы для выбранной категории ABC"""
    # Фильтруем данные по категории
    category_data = data[data['ABC'] == category].copy()
    
    if category_data.empty:
        # Если нет данных, возвращаем пустой график с сообщением
        fig = go.Figure()
        fig.add_annotation(
            text=f"Нет сотрудников в категории {category}",
            xref="paper", yref="paper",
            x=0.5, y=0.5, showarrow=False
        )
        fig.update_layout(height=350)
        return fig
    
    # Сортируем по часам
    category_data = category_data.sort_values('Часы', ascending=False)
    
    # Цвета для категорий
    colors = {'A': '#2ecc71', 'B': '#f1c40f', 'C': '#e74c3c'}
    
    # Создаем график
    fig = go.Figure(data=[go.Bar(
        x=category_data['Ф.И.'], 
        y=category_data['Часы'],
        marker_color=colors[category],
        text=category_data['Часы'].round(0),
        textposition='outside',
        hovertemplate='<b>%{x}</b><br>Часы: %{y:.0f}<br>Доля: %{customdata:.1f}%<extra></extra>',
        customdata=category_data['Доля']
    )])
    
    # Добавляем среднюю линию
    avg_hours = category_data['Часы'].mean()
    fig.add_hline(
        y=avg_hours, 
        line_dash='dash', 
        line_color='gray',
        annotation_text=f'Среднее: {avg_hours:.0f} ч',
        annotation_position='bottom right'
    )
    
    fig.update_layout(
        title=f'Сотрудники категории {category} (всего: {category_data["Часы"].sum():.0f} ч)',
        xaxis_tickangle=-45,
        height=400,
        yaxis_title='Часы'
    )
    
    return fig

def create_xyz_chart(data):
    """График XYZ анализа"""
    # Pie chart
    category_descriptions = {
        'X': 'A (Коэффициент вариации до 10%)',
        'Y': 'B (Коэффициент вариации до 25%)',
        'Z': 'C (Коэффициент вариации более 25%)'
    }
    xyz_counts = data['XYZ'].value_counts().reset_index()
    xyz_counts.columns = ['Категория', 'Количество']
    xyz_counts['Категория_с_описанием'] = xyz_counts['Категория'].map(category_descriptions)

    fig_pie = go.Figure(data=[go.Pie(
        labels=xyz_counts['Категория_с_описанием'], 
        values=xyz_counts['Количество'],
        marker=dict(colors=['#e74c3c', '#f1c40f', '#2ecc71']),
        textinfo='percent',
        texttemplate='%{percent:.0%}', 
        hovertemplate='<b>%{label}</b><br>Количество: %{value}<br>Процент: %{percent}<extra></extra>'
    )])
    fig_pie.update_layout(title='Распределение по категориям XYZ', height=350)
    
    # Scatter plot CV
    fig_scatter = go.Figure()
    fig_scatter.add_trace(go.Scatter(
        x=data['Ф.И.'], 
        y=data['CV'], 
        mode='markers',
        marker=dict(
            size=12, 
            color=data['CV'], 
            colorscale='Viridis',
            showscale=True,
            colorbar_title="CV (%)"
        ),
        text=data['Ф.И.'],
        hovertemplate='<b>%{text}</b><br>CV: %{y:.1f}%<extra></extra>'
    ))
    
    # Линии границ
    fig_scatter.add_hline(y=10, line_dash='dash', line_color='green', 
                          annotation_text='X (<10%)', annotation_position='bottom right')
    fig_scatter.add_hline(y=25, line_dash='dash', line_color='red', 
                          annotation_text='Z (>25%)', annotation_position='top right')
    
    fig_scatter.update_layout(
        title='Коэффициент вариации по сотрудникам',
        xaxis_tickangle=-45,
        height=350,
        yaxis_title='CV (%)'
    )
    
    return fig_pie, fig_scatter

def create_heatmap(abc_data, xyz_data):
    """Тепловая карта ABC-XYZ"""
    # Объединение данных
    merged = abc_data.merge(xyz_data[['Ф.И.', 'XYZ', 'CV']], on='Ф.И.')
    
    # Создание матрицы
    matrix = pd.crosstab(merged['ABC'], merged['XYZ'])
    
    # Добавляем все возможные категории
    for abc in ['A', 'B', 'C']:
        if abc not in matrix.index:
            matrix.loc[abc] = 0
    for xyz in ['X', 'Y', 'Z']:
        if xyz not in matrix.columns:
            matrix[xyz] = 0
    
    # Сортируем
    matrix = matrix.reindex(['A', 'B', 'C']).reindex(['X', 'Y', 'Z'], axis=1)

    # Цвета для каждой ячейки (9 разных цветов)
    cell_colors = [
        ['#00ff00', '#80f035', '#def513'],  # A: X, Y, Z
        ['#def513', '#def513', '#f8aa1a'],  # B: X, Y, Z
        ['#f8aa1a', '#f8aa1a', '#F80505']   # C: X, Y, Z
    ]
    
    # Создаем фигуру
    fig = go.Figure()
    
    # Добавляем тепловую карту с явными цветами через customdata
    for i in range(3):
        for j in range(3):
            fig.add_trace(go.Scatter(
                x=[j],
                y=[i],
                mode='markers+text',
                marker=dict(
                    size=100,
                    color=cell_colors[i][j],
                    line=dict(color='white', width=2)
                ),
                text=[str(matrix.iloc[i, j])],
                textposition='middle center',
                textfont=dict(size=20, color='black'),
                showlegend=False,
                hoverinfo='text',
                hovertext=f"{matrix.index[i]}{matrix.columns[j]}: {matrix.iloc[i, j]} сотрудников"
            ))
    
    # Настраиваем оси
    fig.update_xaxes(
        tickmode='array',
        tickvals=[0, 1, 2],
        ticktext=['X', 'Y', 'Z'],
        range=[-0.5, 2.5]
    )
    
    fig.update_yaxes(
        tickmode='array',
        tickvals=[0, 1, 2],
        ticktext=['A', 'B', 'C'],
        range=[-0.5, 2.5],
        autorange='reversed'
    )
    
    fig.update_layout(
        title={
            'text': 'ABC-XYZ матрица',
            'x': 0.5,
            'xanchor': 'center',
            'font': {'size': 24}
        },
        xaxis_title='XYZ категория',
        yaxis_title='ABC категория',
        height=500,
        width=600,
        plot_bgcolor='white'
    )
    
    return fig, merged