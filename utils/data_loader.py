import gspread
from oauth2client.service_account import ServiceAccountCredentials
import json
import os
import pandas as pd
import numpy as np
# Загружаем конфиг
with open(os.path.join('config', 'config.json'), 'r', encoding='utf-8') as f:
    config = json.load(f)

# Получаем параметры
google_config = config['google']

# Подключаемся
scope = ['https://spreadsheets.google.com/feeds',
         'https://www.googleapis.com/auth/drive']

credentials = ServiceAccountCredentials.from_json_keyfile_name(
    google_config['credentials_file'], scope)
client = gspread.authorize(credentials)

# Выбираем, какую таблицу открыть (админскую или работников)
# Можешь заменить на workers_spreadsheet_id для другой таблицы
spreadsheet_id = google_config['admin_spreadsheet_id']  # или workers_spreadsheet_id
sheet_name = google_config['admin_sheet_name'] 

# Открываем таблицу
spreadsheet = client.open_by_key(spreadsheet_id)
worksheet = spreadsheet.worksheet(sheet_name)

# Получаем данные
data = worksheet.get_all_values()[5:]

# Выводим
#print(f"\n{'='*60}")
#print(f"ТАБЛИЦА: {spreadsheet.title}")
#print(f"ЛИСТ: {worksheet.title}")
#print(f"СТРОК: {len(data)}")
#print(f"КОЛОНОК: {len(data[0]) if data else 0}")
#print(f"{'='*60}\n")

df = pd.DataFrame(data)
df = df.iloc[:, 3:].reset_index(drop=True)
df = df.drop(df.columns[1], axis=1)

df = df.T.reset_index(drop=True)
df = df.replace('', pd.NA).replace(' ', pd.NA)
df = df.dropna(axis=1, how='all')
df = df.drop(df.columns[131:], axis=1)
# Делаем первую строку заголовками
df.columns = df.iloc[0]  # присваиваем первой строке роль заголовков
df = df[1:]  # удаляем первую строку из данных
df = df.reset_index(drop=True)  # сбрасываем индекс
df[['Месяц', 'Год']] = df['ИСПОЛНИТЕЛЬ'].str.split(' ', n=1, expand=True)
df = df.drop(columns=['ИСПОЛНИТЕЛЬ'])
df['Год'] = df['Год'].ffill()
df['Месяц'] = df['Месяц'].ffill()
df['Год'] = df['Год'].fillna('2024')
df = df.iloc[:, 1:].join(df.iloc[:, 0])
last_column_index = len(df.columns) - 1
old_name = df.columns[last_column_index]
df.columns.values[last_column_index] = 'Число'

id_vars = ['Месяц', 'Год', 'Число'] 
existing_id_vars = [col for col in id_vars if col in df.columns]
value_vars = [col for col in df.columns if col not in existing_id_vars]
df = pd.melt(
    df,
    id_vars=existing_id_vars,      # столбцы, которые останутся как есть
    value_vars=value_vars,         # столбцы, которые нужно свернуть
    var_name='ФИО',                # название нового столбца с именами
    value_name='Часы'               # название нового столбца со значениями
)
df = df.dropna(subset=['Часы']).reset_index(drop=True)
df = df[df['Часы'] != "0"]
df['ФИО'] = df['ФИО'].str.split('.', n=1).str[1].str.strip()
# Извлечение фамилии и первой буквы имени из df
#df['Фамилия'] = df['ФИО'].str.split(' ').str[0]
#df['Первая_буква_имени'] = df['ФИО'].str.split(' ').str[1].str[0] + '.'

# Создание ключа для сопоставления в df
df['Ф.И.'] = df['ФИО'].str.split(' ').str[0]+ ' ' + df['ФИО'].str.split(' ').str[1].str[0] + '.'


# Сначала нужно перевести месяцы в числовой формат
month_map = {
    'январь': 1, 'февраль': 2, 'март': 3, 'апрель': 4,
    'май': 5, 'июнь': 6, 'июль': 7, 'август': 8,
    'сентябрь': 9, 'октябрь': 10, 'ноябрь': 11, 'декабрь': 12,
    # С заглавной буквы
    'Январь': 1, 'Февраль': 2, 'Март': 3, 'Апрель': 4,
    'Май': 5, 'Июнь': 6, 'Июль': 7, 'Август': 8,
    'Сентябрь': 9, 'Октябрь': 10, 'Ноябрь': 11, 'Декабрь': 12
}

# Создаем числовой месяц
df['Месяц_число'] = df['Месяц'].map(month_map)

# Создаем строку даты
df['Дата_стр'] = df['Число'].astype(str).str.zfill(2) + '.' + \
                 df['Месяц_число'].astype(str).str.zfill(2) + '.' + \
                 df['Год'].astype(str)

# Преобразуем в datetime
df['Дата'] = pd.to_datetime(df['Дата_стр'], format='%d.%m.%Y', errors='coerce')
df = df.drop(columns=['Дата_стр','Месяц_число'])
df['Часы'] = pd.to_numeric(df['Часы'], errors='coerce')

# Шаг 2: Вычисляем средние и заполняем пропуски
df['Часы'] = df.groupby('ФИО')['Часы'].transform(
    lambda x: x.fillna(x.mean())
).round(1)

# Таблица Сотрудники
spreadsheet_id = google_config['workers_spreadsheet_id']  # или workers_spreadsheet_id
sheet_name = google_config['workers_sheet_name'] 

# Открываем таблицу
spreadsheet = client.open_by_key(spreadsheet_id)
worksheet = spreadsheet.worksheet(sheet_name)

# Получаем данные
data2 = worksheet.get_all_values()

df2 = pd.DataFrame(data2[1:], columns=data2[0])

#df2['Первая_буква_имени'] = df2['Имя'].str[0] + '.'
df2['Ф.И.'] = df2['Фамилия'] + ' ' + df2['Имя'].str[0] + '.'


