import os
import json
import time
import shutil
from pathlib import Path
from typing import Literal
from dotenv import load_dotenv
from openai import OpenAI
from pydantic import BaseModel, ConfigDict, Field

# Задание 1. .env хранит настройки отдельно от кода.
# BASE_URL — адрес сервера, MODEL — название модели.
# Ключ нельзя сдавать: он даёт доступ к выделенной квоте.
BASE_DIR = Path(__file__).resolve().parent
load_dotenv(BASE_DIR / '.env')
api_key = os.getenv('LLM_API_KEY')
base_url = os.getenv('LLM_BASE_URL')
model_name = os.getenv('LLM_MODEL')
if not all(v and v.strip() for v in (api_key, base_url, model_name)):
    raise RuntimeError('Заполните настройки в .env')
client = OpenAI(api_key=api_key, base_url=base_url)
output = BASE_DIR / 'output'
output.mkdir(exist_ok=True)

# Задание 2. instructions задаёт правила ответа, input — вопрос.
# responses.create отправляет запрос, output_text содержит текст.
response = client.responses.create(
    model=model_name,
    instructions='Отвечай по-русски ровно одним коротким предложением.',
    input='Что такое API?',
)
print(response.output_text)
(output / 'first_answer.txt').write_text(response.output_text, encoding='utf-8')

# Задание 3. perf_counter измеряет длительность вызова API.
# Среднее — сумма трёх измерений, делённая на три.
# Фактические времена: впишите сюда после запуска.
# Токены находятся в response.usage: input_tokens, output_tokens, total_tokens.
# Статус completed означает успешное завершение; фактический статус выводится ниже.
# Трёх измерений мало: влияют сеть, нагрузка сервера и длина ответа.
questions = ['Что такое API-запрос?', 'Что такое API-ответ?', 'Зачем программе обращаться к API?']
times = []
for question in questions:
    started_at = time.perf_counter()
    response = client.responses.create(model=model_name, instructions='Отвечай кратко по-русски.', input=question)
    elapsed = time.perf_counter() - started_at
    times.append(elapsed)
    print(question, elapsed)
    if len(times) == 1:
        print('ID:', response.id, 'Статус:', response.status)
        print(response.output_text)
        if response.usage is None:
            print('Нет сведений о токенах')
        else:
            print('Входные:', response.usage.input_tokens)
            print('Выходные:', response.usage.output_tokens)
            print('Всего:', response.usage.total_tokens)
average_seconds = sum(times) / len(times)
print('Среднее:', average_seconds)
(output / 'timing_report.json').write_text(json.dumps({'questions': questions, 'times': times, 'average_seconds': average_seconds}, ensure_ascii=False, indent=2), encoding='utf-8')

# Задание 4. Literal ограничивает варианты, Field — срок аренды.
# None обозначает неизвестное значение, ready — готовность данных.
# question содержит уточнение при неполных данных.
# extra='forbid' запрещает поля, отсутствующие в схеме.
class LaptopRental(BaseModel):
    model_config = ConfigDict(extra='forbid')
    model: Literal['basic', 'pro', 'graphic'] | None
    days: int | None = Field(ge=1, le=14)
    mouse: Literal['да', 'нет'] | None
    bag: Literal['да', 'нет'] | None
    ready: bool
    question: str | None

Entity = LaptopRental
messages = [
    'Нужен ноутбук pro на 5 дней с мышью и без сумки',
    'Возьму basic на 2 дня без мыши, с сумкой',
    'Хочу взять ноутбук на неделю',
]
entities = []
for message in messages:
    structured_response = client.responses.parse(
        model=model_name,
        instructions='Извлеки только данные аренды ноутбука. Не добавляй поля вне схемы. Не угадывай неизвестные сведения: ставь null. Неделя означает 7 дней. Если все четыре поля известны, ready=true и question=null. Иначе ready=false и задай один уточняющий вопрос по недостающим сведениям.',
        input=message,
        text_format=Entity,
    )
    result = structured_response.output_parsed
    if result is None:
        raise RuntimeError('Структурированный ответ не получен')
    print(result)
    entities.append(result.model_dump())
(output / 'entities_data.json').write_text(json.dumps(entities, ensure_ascii=False, indent=2), encoding='utf-8')

# Задание 5. previous_response_id связывает запросы в диалог.
# instructions повторяются, поскольку не наследуются автоматически.
# Токены расходуются на обработку контекста и генерацию нового ответа.
first = client.responses.create(model=model_name, instructions='Отвечай кратко на русском языке.', input='Что такое API?')
second = client.responses.create(model=model_name, instructions='Отвечай кратко на русском языке.', previous_response_id=first.id, input='Приведи один бытовой пример API.')
print(first.output_text)
print(second.output_text)
(output / 'dialogue_answer.txt').write_text(second.output_text, encoding='utf-8')
shutil.make_archive(str(BASE_DIR / 'output'), 'zip', root_dir=BASE_DIR, base_dir='output')
