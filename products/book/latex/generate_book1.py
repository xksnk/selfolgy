#!/usr/bin/env python3
"""Генератор Book 1: Полная книга по программам

Поддержка языков: ru, en, es
Использование: python3 generate_book1.py [--lang ru|en|es]
"""

import json
import re
import argparse

# ============================================
# ЯЗЫКОВЫЕ КОНФИГУРАЦИИ
# ============================================
LANG_CONFIG = {
    'ru': {
        'book_title': '29 программ\\\\самопознания',
        'book_subtitle': 'Вопросы, которые меняют жизнь',
        'time_format': '{0} – {1} мин',  # с пробелами вокруг тире
        'quotes': ('«', '»'),             # кавычки-ёлочки
        'widows': [
            # Союзы
            'и', 'а', 'но', 'да', 'то', 'ни', 'же', 'ли', 'бы', 'что', 'как', 'так', 'раз',
            # Предлоги
            'в', 'к', 'с', 'о', 'у', 'на', 'за', 'из', 'до', 'по', 'об', 'от', 'без', 'для', 'под', 'над', 'при', 'про',
            # Частицы
            'не', 'ведь', 'вот', 'вон', 'уж', 'ну',
            # Местоимения
            'я', 'ты', 'он', 'мы', 'вы', 'все', 'это', 'кто',
        ],
    },
    'en': {
        'book_title': '29 Programs\\\\of Self-Discovery',
        'book_subtitle': 'Questions that change your life',
        'time_format': '{0}–{1} min',     # слитно с en-dash
        'quotes': ('"', '"'),             # английские кавычки
        'widows': [
            # Articles
            'a', 'an', 'the',
            # Prepositions
            'in', 'on', 'at', 'to', 'of', 'by', 'as', 'or', 'if', 'so',
            # Conjunctions
            'and', 'but', 'for', 'nor', 'yet',
            # Pronouns
            'I', 'we', 'he', 'it', 'my', 'me',
        ],
    },
    'es': {
        'book_title': '29 Programas\\\\de Autoconocimiento',
        'book_subtitle': 'Preguntas que cambian tu vida',
        'time_format': '{0}-{1} min',     # обычный дефис (RAE)
        'quotes': ('«', '»'),             # кавычки-ёлочки (как в русском)
        'widows': [
            # Artículos
            'el', 'la', 'lo', 'un', 'una',
            # Preposiciones
            'a', 'de', 'en', 'y', 'o', 'u', 'e', 'al', 'del',
            # Conjunciones
            'que', 'si', 'ni', 'mas', 'pero',
            # Pronombres
            'yo', 'tú', 'él', 'me', 'te', 'se', 'nos', 'os', 'su', 'mi', 'tu',
        ],
    },
}

# Парсинг аргументов
parser = argparse.ArgumentParser(description='Генератор Book 1')
parser.add_argument('--lang', choices=['ru', 'en', 'es'], default='ru', help='Язык книги')
args = parser.parse_args()

LANG = args.lang
CONFIG = LANG_CONFIG[LANG]

# Загрузка данных из соответствующего языкового файла
BASE_PATH = '/home/ksnk/platforms/selfology-bot/intelligent_question_core/data'
DATA_FILES = {
    'ru': f'{BASE_PATH}/selfology_master.json',
    'en': f'{BASE_PATH}/selfology_master_en.json',
    'es': f'{BASE_PATH}/selfology_master_es.json',
}
DATA_FILE = DATA_FILES[LANG]
with open(DATA_FILE) as f:
    data = json.load(f)

print(f"📚 Источник: {DATA_FILE.split('/')[-1]} (v{data.get('version', '?')})")
print(f"🌍 Язык: {LANG}")

# Преамбулы книги - языкоспецифичные
INTRO_TEXTS = {
    'ru': r'''
\thispagestyle{empty}
\vspace*{0.2\textheight}

{\centering\sffamily\bfseries\fontsize{24pt}{28pt}\selectfont Добро пожаловать\par}

\vspace{2em}

Эта книга — не тест и не анкета. Это пространство для встречи с собой.

Здесь нет правильных или неправильных ответов. Есть только ваши — честные, настоящие, живые.

\vspace{1.5em}
{\sffamily\bfseries Как устроена эта книга}

Вы увидите три уровня вопросов:

\textbf{Поверхность} — лёгкие вопросы для разминки. Они помогут настроиться и войти в контакт с собой.

\textbf{Исследование} — вопросы глубже. Здесь начинается настоящая работа. Может быть некомфортно — это нормально.

\textbf{Глубина} — самые важные вопросы. Они требуют сил, времени и безопасного пространства.

\vspace{1.5em}
{\sffamily\bfseries Метафора аквариума}

Представьте, что ваш разум — это аквариум.

Наверху — кристально чистая вода. Там вы ясно видите свои мысли, желания, решения. Но эта часть составляет лишь 10 – 20\%. Это ваше сознание.

Остальные 80 – 90\% — мутная вода на глубине. Там трудно что-то разглядеть. Это ваше подсознание — место, где живут настоящие причины ваших решений, страхов и желаний.

Эта книга — как сито. Вы будете доставать со дна мысли и чувства, которые обычно остаются невидимыми.

\newpage
\thispagestyle{empty}
\vspace*{0.1\textheight}

{\sffamily\bfseries Как проходить}

\textbf{Создайте пространство.} Выберите время, когда вас никто не потревожит.

\textbf{Настройтесь.} Налейте себе любимый напиток. Устройтесь удобно. Дайте себе разрешение на честность.

\textbf{Пишите от руки.} Когда вы пишете рукой, мозг обрабатывает информацию глубже.

\textbf{Не торопитесь.} Дайте себе столько времени, сколько нужно. Один вопрос может занять минуту, а может — полчаса.

\vspace{1.5em}
{\sffamily\bfseries Техника безопасности}

Вам понадобятся силы на это путешествие.

Не пытайтесь пройти всё за один раз. Двигайтесь в своём темпе. Делайте перерывы.

Если какой-то вопрос вызывает сильные эмоции — это знак того, что вы коснулись чего-то важного. Побудьте с этим бережно.

\vspace{2em}
{\centering\itshape Готовы? Тогда начнём.\par}
''',
    'en': r'''
\thispagestyle{empty}
\vspace*{0.2\textheight}

{\centering\sffamily\bfseries\fontsize{24pt}{28pt}\selectfont Welcome\par}

\vspace{2em}

This book is not a test or questionnaire. It's a space for meeting yourself.

There are no right or wrong answers here. Only yours---honest, real, alive.

\vspace{1.5em}
{\sffamily\bfseries How This Book Works}

You'll encounter three levels of questions:

\textbf{Surface} --- light questions to warm up. They help you tune in and connect with yourself.

\textbf{Exploration} --- deeper questions. This is where the real work begins. It may feel uncomfortable---that's normal.

\textbf{Depth} --- the most important questions. They require strength, time, and a safe space.

\vspace{1.5em}
{\sffamily\bfseries The Aquarium Metaphor}

Imagine your mind as an aquarium.

At the top---crystal clear water. There you can see your thoughts, desires, and decisions clearly. But this part makes up only 10--20\%. This is your conscious mind.

The remaining 80--90\% is murky water at the bottom. It's hard to see anything there. This is your subconscious---the place where the real reasons for your decisions, fears, and desires live.

This book is like a sieve. You'll bring up thoughts and feelings from the bottom that usually remain invisible.

\newpage
\thispagestyle{empty}
\vspace*{0.1\textheight}

{\sffamily\bfseries How to Proceed}

\textbf{Create space.} Choose a time when no one will disturb you.

\textbf{Tune in.} Pour yourself your favorite drink. Get comfortable. Give yourself permission to be honest.

\textbf{Write by hand.} When you write by hand, your brain processes information more deeply.

\textbf{Don't rush.} Give yourself as much time as you need. One question might take a minute, or half an hour.

\vspace{1.5em}
{\sffamily\bfseries Safety Guidelines}

You'll need energy for this journey.

Don't try to complete everything in one sitting. Move at your own pace. Take breaks.

If a question triggers strong emotions---that's a sign you've touched something important. Approach it gently.

\vspace{2em}
{\centering\itshape Ready? Let's begin.\par}
''',
    'es': r'''
\thispagestyle{empty}
\vspace*{0.2\textheight}

{\centering\sffamily\bfseries\fontsize{24pt}{28pt}\selectfont Bienvenido\par}

\vspace{2em}

Este libro no es un test ni un cuestionario. Es un espacio para encontrarte contigo mismo.

Aqui no hay respuestas correctas o incorrectas. Solo las tuyas---honestas, reales, vivas.

\vspace{1.5em}
{\sffamily\bfseries Como funciona este libro}

Encontraras tres niveles de preguntas:

\textbf{Superficie} --- preguntas ligeras para calentar. Te ayudan a sintonizar y conectar contigo mismo.

\textbf{Exploracion} --- preguntas mas profundas. Aqui comienza el verdadero trabajo. Puede resultar incomodo---es normal.

\textbf{Profundidad} --- las preguntas mas importantes. Requieren fuerza, tiempo y un espacio seguro.

\vspace{1.5em}
{\sffamily\bfseries La metafora del acuario}

Imagina que tu mente es un acuario.

Arriba---agua cristalina. Alli puedes ver claramente tus pensamientos, deseos y decisiones. Pero esta parte representa solo el 10--20\%. Es tu mente consciente.

El 80--90\% restante es agua turbia en el fondo. Es dificil ver algo alli. Es tu subconsciente---el lugar donde viven las verdaderas razones de tus decisiones, miedos y deseos.

Este libro es como un colador. Sacaras del fondo pensamientos y sentimientos que normalmente permanecen invisibles.

\newpage
\thispagestyle{empty}
\vspace*{0.1\textheight}

{\sffamily\bfseries Como proceder}

\textbf{Crea espacio.} Elige un momento en que nadie te moleste.

\textbf{Sintoniza.} Sirvete tu bebida favorita. Ponte comodo. Date permiso para ser honesto.

\textbf{Escribe a mano.} Cuando escribes a mano, tu cerebro procesa la informacion mas profundamente.

\textbf{No te apresures.} Date todo el tiempo que necesites. Una pregunta puede tomar un minuto o media hora.

\vspace{1.5em}
{\sffamily\bfseries Pautas de seguridad}

Necesitaras energia para este viaje.

No intentes completar todo de una vez. Avanza a tu propio ritmo. Toma descansos.

Si una pregunta despierta emociones fuertes---es una senal de que has tocado algo importante. Acercate con delicadeza.

\vspace{2em}
{\centering\itshape Listo? Comencemos.\par}
''',
}

CONCLUSION_TEXTS = {
    'ru': r'''
\newpage
\thispagestyle{empty}
\vspace*{0.2\textheight}

{\centering\sffamily\bfseries\fontsize{24pt}{28pt}\selectfont В завершение\par}

\vspace{2em}

Вы прошли долгий путь.

Не важно, ответили вы на все вопросы или только на часть. Важно, что вы начали этот разговор с собой.

\vspace{1.5em}
{\sffamily\bfseries Что делать дальше}

\textbf{Перечитайте записи.} Через неделю, через месяц. Вы удивитесь, как изменится восприятие.

\textbf{Замечайте паттерны.} Какие темы повторяются? Какие вопросы было сложнее всего отвечать? Там — ваши точки роста.

\textbf{Возвращайтесь.} Эта книга не одноразовая. Вы меняетесь. Ваши ответы будут меняться вместе с вами.

\textbf{Действуйте.} Понимание — это первый шаг. Но настоящие изменения происходят через действие.

\vspace{2em}
{\centering\itshape Самопознание — это не пункт назначения, а путь.\par}

\vspace{1em}
{\centering\itshape Вы уже на нём.\par}

\vspace{3em}
{\centering\sffamily Selfology — искусство понимать себя.\par}
''',
    'en': r'''
\newpage
\thispagestyle{empty}
\vspace*{0.2\textheight}

{\centering\sffamily\bfseries\fontsize{24pt}{28pt}\selectfont In Closing\par}

\vspace{2em}

You've come a long way.

It doesn't matter whether you answered all the questions or just some. What matters is that you started this conversation with yourself.

\vspace{1.5em}
{\sffamily\bfseries What to Do Next}

\textbf{Reread your notes.} After a week, after a month. You'll be surprised how your perception changes.

\textbf{Notice patterns.} Which themes repeat? Which questions were hardest to answer? Those are your growth points.

\textbf{Return.} This book isn't meant for one-time use. You change. Your answers will change with you.

\textbf{Take action.} Understanding is the first step. But real change happens through action.

\vspace{2em}
{\centering\itshape Self-discovery is not a destination, but a path.\par}

\vspace{1em}
{\centering\itshape You're already on it.\par}

\vspace{3em}
{\centering\sffamily Selfology --- the art of understanding yourself.\par}
''',
    'es': r'''
\newpage
\thispagestyle{empty}
\vspace*{0.2\textheight}

{\centering\sffamily\bfseries\fontsize{24pt}{28pt}\selectfont Para cerrar\par}

\vspace{2em}

Has recorrido un largo camino.

No importa si respondiste todas las preguntas o solo algunas. Lo que importa es que comenzaste esta conversacion contigo mismo.

\vspace{1.5em}
{\sffamily\bfseries Que hacer a continuacion}

\textbf{Relee tus notas.} Despues de una semana, despues de un mes. Te sorprendera como cambia tu percepcion.

\textbf{Observa los patrones.} Que temas se repiten? Que preguntas fueron las mas dificiles de responder? Esos son tus puntos de crecimiento.

\textbf{Regresa.} Este libro no es de un solo uso. Tu cambias. Tus respuestas cambiaran contigo.

\textbf{Actua.} Comprender es el primer paso. Pero el cambio real ocurre a traves de la accion.

\vspace{2em}
{\centering\itshape El autoconocimiento no es un destino, sino un camino.\par}

\vspace{1em}
{\centering\itshape Ya estas en el.\par}

\vspace{3em}
{\centering\sffamily Selfology --- el arte de entenderte a ti mismo.\par}
''',
}

INTRO = INTRO_TEXTS[LANG]
CONCLUSION = CONCLUSION_TEXTS[LANG]

# Время по типу кластера (формат зависит от языка)
def get_time(depth_type):
    """Возвращает время в правильном формате для языка"""
    times = {
        "Foundation": (5, 10),
        "Exploration": (10, 20),
        "Integration": (15, 30),
    }
    t = times.get(depth_type, (10, 15))
    return CONFIG['time_format'].format(t[0], t[1])

# Команда вопроса по типу
DEPTH_QUESTION = {
    "Foundation": "\\questionF",
    "Exploration": "\\questionE",
    "Integration": "\\questionI"
}

def fix_widows(text):
    """Заменяет пробелы после коротких слов на неразрывные (~)

    Предотвращает висячие предлоги, союзы и частицы в конце строки.
    """
    widows = CONFIG['widows']
    for word in widows:
        # Паттерн: слово + пробел (не в начале строки, учитываем регистр)
        # \b не работает с кириллицей, используем (?<!\w) и (?!\w)
        pattern = rf'(\s|^)({re.escape(word)})(\s+)'
        # Заменяем пробел после слова на неразрывный
        text = re.sub(pattern, r'\1\2~', text, flags=re.IGNORECASE)
    return text

def normalize_quotes(text):
    """Нормализует все виды кавычек к формату текущего языка

    Использует CONFIG['quotes'] для правильных кавычек языка.
    """
    open_q, close_q = CONFIG['quotes']

    # 1. Прямые кавычки "текст" → «текст» (или "text" для английского)
    text = re.sub(r'"([^"]*)"', rf'{open_q}\1{close_q}', text)

    # 2. Типографские английские кавычки → кавычки языка
    text = text.replace('"', open_q)   # левая английская
    text = text.replace('"', close_q)  # правая английская

    # 3. Немецкие нижние кавычки → открывающая
    text = text.replace('„', open_q)

    # 4. Если в тексте уже есть ёлочки, но язык другой — конвертируем
    if open_q != '«':
        text = text.replace('«', open_q)
        text = text.replace('»', close_q)

    return text

def unicode_to_latex(text):
    """Конвертирует Unicode-символы в LaTeX-команды

    Тире, многоточие, спецсимволы → LaTeX эквиваленты.
    Кавычки обрабатываются отдельно в normalize_quotes().
    """
    replacements = [
        ('—', '---'),            # em-dash (длинное тире)
        ('–', '--'),             # en-dash (короткое тире, диапазоны)
        ('…', '...'),            # многоточие
        ('№', r'\textnumero{}'), # знак номера
        ('\u2019', "'"),         # апостроф (right single quote)
    ]
    for old, new in replacements:
        text = text.replace(old, new)

    return text

def escape_latex(text):
    """Полная обработка текста для LaTeX

    Порядок важен:
    1. Нормализация кавычек (до изменения текста)
    2. Unicode → LaTeX (тире, спецсимволы)
    3. Висячие предлоги (добавляет ~)
    4. Экранирование LaTeX-символов
    5. Очистка от emoji
    """
    # 1. Экранируем ~ которые УЖЕ есть в тексте
    text = text.replace('~', r'\textasciitilde{}')

    # 2. Нормализуем кавычки под язык (ПЕРВЫМ, пока текст чистый)
    text = normalize_quotes(text)

    # 3. Конвертируем Unicode-типографику в LaTeX
    text = unicode_to_latex(text)

    # 4. Исправляем висячие союзы/предлоги (добавляем ~)
    text = fix_widows(text)

    # 5. Экранируем спецсимволы LaTeX (кроме ~, который теперь наш)
    replacements = {
        '&': r'\&',
        '%': r'\%',
        '$': r'\$',
        '#': r'\#',
        '_': r'\_',
        '{': r'\{',
        '}': r'\}',
        '^': r'\textasciicircum{}',
    }
    for old, new in replacements.items():
        text = text.replace(old, new)

    # 6. Убираем emoji, оставляем: ASCII, кириллицу, ~, кавычки языка
    open_q, close_q = CONFIG['quotes']
    allowed_quotes = f'{open_q}{close_q}'
    text = re.sub(rf'[^\x00-\x7F\u0400-\u04FF~{re.escape(allowed_quotes)}]+', '', text)

    return text.strip()

def generate_program(prog, is_first=True):
    """Генерация LaTeX для одной программы"""
    lines = []

    # Page break перед программой (кроме первой)
    if not is_first:
        lines.append("\\newpage")
        lines.append("")

    # Заголовок программы
    name = escape_latex(prog['name'])
    lines.append(f"\\chapter{{{name}}}")
    lines.append("\\programbreak")
    lines.append("")

    # Кластеры
    for block in prog['blocks']:
        block_name = escape_latex(block['name'])
        block_desc = escape_latex(block['description']) if block.get('description') else ''
        block_type = block['type']
        time = get_time(block_type)
        question_cmd = DEPTH_QUESTION.get(block_type, "\\questionE")

        lines.append(f"\\cluster{{{block_name}}}{{{time}}}{{{block_desc}}}")
        lines.append("")

        # Все вопросы идут в книгу
        question_num = 1
        for q in block['questions']:
            q_text = escape_latex(q['text'])
            lines.append(f"{question_cmd}{{{question_num}. {q_text}}}")
            lines.append("")
            question_num += 1

        lines.append("")

    return "\n".join(lines)

# Генерация
output = []

# Преамбула с использованием стиля
year = __import__('datetime').datetime.now().strftime('%Y')
POLYGLOSSIA_LANG = {'ru': 'russian', 'en': 'english', 'es': 'spanish'}[LANG]

preamble = r'''% Selfology Book 1: Тематические программы
% Полная книга - 29 программ, 190 кластеров
% Сгенерировано: ''' + __import__('datetime').datetime.now().strftime('%Y-%m-%d %H:%M') + f'''
% Язык: {LANG}

\\documentclass[11pt,a4paper,oneside]{{book}}
\\usepackage{{selfology-book}}
\\setdefaultlanguage{{{POLYGLOSSIA_LANG}}}

\\begin{{document}}
'''

output.append(preamble)

# Обложка
book_title = CONFIG['book_title']
book_subtitle = CONFIG['book_subtitle']
output.append(f"\\bookcover{{{book_title}}}{{{book_subtitle}}}{{{year}}}")

# Страница с правами
output.append(f"\\copyrightpage{{{LANG}}}")

# Оглавление
output.append("\\booktoc")

# Вступление
output.append(INTRO)

# Все программы
for i, prog in enumerate(data['programs']):
    output.append(generate_program(prog, is_first=(i == 0)))
    print(f"  ✓ {prog['name']} ({len(prog['blocks'])} кластеров)")

# Заключение
output.append(CONCLUSION)

output.append(r'\end{document}')

# Сохранение - файл зависит от языка
OUTPUT_FILES = {
    'ru': '/home/ksnk/platforms/selfology-bot/products/book/latex/selfology-book1.tex',
    'en': '/home/ksnk/platforms/selfology-bot/products/book/latex/selfology-book1-en.tex',
    'es': '/home/ksnk/platforms/selfology-bot/products/book/latex/selfology-book1-es.tex',
}
OUTPUT_FILE = OUTPUT_FILES[LANG]

with open(OUTPUT_FILE, 'w') as f:
    f.write("\n".join(output))

print(f"\n✅ Сгенерировано: {OUTPUT_FILE.split('/')[-1]}")
print(f"   Программ: {len(data['programs'])}")
print(f"   Кластеров: {data['metadata']['total_blocks']}")
print(f"   Вопросов: {data['metadata']['total_questions']}")
