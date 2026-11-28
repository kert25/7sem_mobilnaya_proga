# -*- coding: utf-8 -*-
"""Вёрстка таблиц отчёта: сетка, автоширины колонок и мягкие переносы.

Модуль не читает `content.json`: на вход — строки таблицы (строка или ячейка
`{"text", "colspan", "rowspan"}`), на выход — ширины колонок в dxa и
предупреждения. Его используют и сборщик DOCX (`make_docx.py`), и preflight,
поэтому проверка и вёрстка не расходятся.

Зачем ширины считаются здесь, а не в Word:

- в отчёте фиксированная сетка (`tblLayout=fixed`), иначе Word пересчитывает
  колонки по содержимому и длинные слова выходят за границы ячеек;
- полезная ширина известна заранее (`TABLE_WIDTH` = 9355 dxa), поэтому колонку
  с длинным обозначением расширяют до сборки, а не переверстывают отчёт руками.

Переносы: после `_`, `(` и `,` вставляется ZWSP — место, где Word может
разорвать строку, не ломая слово. Обозначения по ГОСТ (`ТУЛГ.461234.001.ЭД`)
не рвутся: внутри них ZWSP не ставится, а ширина колонки не может быть меньше
ширины самого длинного неразрывного токена.
"""
import re
from collections import namedtuple

ZWSP = "\u200b"
# После этих символов перенос безопасен: конец части идентификатора
# (ux_index_field_date), аргумент (geometry() и элемент перечисления (a, b).
BREAK_AFTER = "_ (,"
CELL_PADDING = 216      # поля ячейки слева и справа: 108 + 108 dxa
MIN_COLUMN = 600        # колонка уже 0,3 см нечитаема даже с коротким текстом
FONT_SIZE_PT = 12       # кегль ячейки таблицы (sz=24 в OOXML)
TWIPS_PER_PT = 20
DEFAULT_WIDTH = 9355    # полоса набора A4 с полями отчёта
# Запас к расчётной ширине: метрики Times New Roman приближены, и без запаса
# Word переносит последнюю букву слова («Ограничени/е»). 8% — цена двух
# лишних dxa на слово против разорванной шапки.
MEASURE_MARGIN = 1.08
# Шапка таблицы печатается полужирным — она шире того же текста обычным начертанием.
BOLD_FACTOR = 1.06

# Обозначение изделия/документа по ГОСТ 2.201: АБВГ.461234.001, ТУЛГ.461234.001.ЭД.
DESIGNATION = re.compile(r"[А-ЯЁA-Z]{2,4}\.\d{3,6}\.\d{3}(?:\.[А-ЯЁA-Z]{2})?")

Fit = namedtuple("Fit", "widths warnings")

_NARROW = set(".,:;()[]{}/\\-_—–«»\"'")
_CHAR_EM = {" ": 0.25, "\t": 0.25, "_": 0.34}


def char_em(char):
    """Ширина символа в долях кегля (em) для Times New Roman.

    Приближение: точные метрики шрифта не нужны, нужен запас, чтобы колонка не
    оказалась уже самого длинного токена. Заглавные и цифры шире строчных.
    """
    if char in _CHAR_EM:
        return _CHAR_EM[char]
    if char in _NARROW:
        return 0.30
    if char.isdigit():
        return 0.50
    if char.isupper():
        return 0.66
    if char.islower():
        return 0.50
    return 0.55


def text_width_twips(text):
    """Ширина строки в dxa (1/20 pt) при кегле ячейки, с запасом на метрики."""
    em = sum(char_em(char) for char in text) * FONT_SIZE_PT * TWIPS_PER_PT
    return int(round(em * MEASURE_MARGIN))


def soft_wrap(text):
    """Вставить ZWSP после `_`, `(` и `,`; внутри обозначения по ГОСТ — не вставлять."""
    text = str(text)
    protected = [False] * len(text)
    for match in DESIGNATION.finditer(text):
        for position in range(match.start(), match.end()):
            protected[position] = True
    pieces = []
    for position, char in enumerate(text):
        pieces.append(char)
        if char not in BREAK_AFTER or position + 1 >= len(text):
            continue
        if protected[position] or protected[position + 1]:
            continue
        if text[position + 1] in " " + ZWSP:
            continue
        pieces.append(ZWSP)
    return "".join(pieces)


def tokens(line):
    """Неразрывные токены строки: ZWSP — уже разрешённое место переноса."""
    return [token for token in re.split(r"[ %s]+" % ZWSP, line) if token]


def normalize_cells(row, row_number):
    """Turn a row of strings/dicts into cell descriptors with span defaults."""
    cells = []
    for value in row:
        if isinstance(value, dict):
            text_value = value.get("text", "")
            colspan = value.get("colspan", 1)
            rowspan = value.get("rowspan", 1)
        else:
            text_value = value
            colspan = rowspan = 1
        if not isinstance(colspan, int) or isinstance(colspan, bool) or colspan < 1:
            raise ValueError("table: colspan должен быть целым числом >= 1 (строка %d)" % row_number)
        if not isinstance(rowspan, int) or isinstance(rowspan, bool) or rowspan < 1:
            raise ValueError("table: rowspan должен быть целым числом >= 1 (строка %d)" % row_number)
        cells.append({"text": text_value, "colspan": colspan, "rowspan": rowspan})
    return cells


def layout(rows):
    """Place cells on a grid, honouring colspan/rowspan.

    Returns (grid_width, starts, occupied), where starts[row][column] is the
    cell that begins there and occupied[row][column] marks every covered slot
    (including vertical-merge continuations).
    """
    height = len(rows)
    occupied = [dict() for _ in range(height)]
    starts = [dict() for _ in range(height)]
    width = 0
    for row_index, row in enumerate(rows):
        column = 0
        for cell in row:
            while occupied[row_index].get(column):
                column += 1
            if cell["rowspan"] > height - row_index:
                raise ValueError("table: rowspan выходит за пределы таблицы (строка %d)" % (row_index + 1))
            for offset_row in range(cell["rowspan"]):
                for offset_column in range(cell["colspan"]):
                    target_column = column + offset_column
                    if occupied[row_index + offset_row].get(target_column):
                        raise ValueError(
                            "table: объединённые ячейки пересекаются (строка %d)" % (row_index + 1)
                        )
                    occupied[row_index + offset_row][target_column] = True
            starts[row_index][column] = cell
            column += cell["colspan"]
            width = max(width, column)
    for row_index in range(height):
        for column in range(width):
            if not occupied[row_index].get(column):
                raise ValueError(
                    "table: строка %d не заполняет всю ширину таблицы (проверьте colspan/rowspan)"
                    % (row_index + 1)
                )
    return width, starts, occupied


def _metrics(starts, columns, bold_rows):
    """Наибольший неразрывный токен и желаемая ширина на каждую колонку."""
    need = [0] * columns
    want = [0] * columns
    longest = [""] * columns
    longest_width = [0] * columns
    for row_index, row in enumerate(starts):
        factor = BOLD_FACTOR if row_index in bold_rows else 1.0
        for column, cell in row.items():
            if cell["colspan"] > 1:
                continue
            for line in str(cell["text"]).split("\n"):
                wrapped = soft_wrap(line)
                words = tokens(wrapped)
                widest = max((int(text_width_twips(word) * factor) for word in words), default=0)
                if widest > longest_width[column]:
                    longest_width[column] = widest
                    longest[column] = max(words, key=text_width_twips, default="")
                need[column] = max(need[column], widest + CELL_PADDING)
                want[column] = max(
                    want[column], int(text_width_twips(wrapped) * factor) + CELL_PADDING)
    return need, want, longest, longest_width


def fit(rows, total=DEFAULT_WIDTH, bold_rows=()):
    """Ширины колонок по содержимому: сумма ровно `total`, без ручных `widths`.

    Возвращает Fit(widths, warnings):

    - widths — целые dxa по колонкам сетки, сумма равна `total`;
    - warnings — сообщения о колонке, которую распирает неразрывный токен: в них
      номер колонки, сам токен и три варианта действий. Обычные таблицы
      предупреждений не дают.

    `bold_rows` — индексы строк, которые печатаются полужирным (шапка): они
    шире обычных, поэтому меряются с надбавкой.

    Если минимальные ширины (токен + поля ячейки) не влезают в `total`, колонки
    сжимаются от самой «голодной», а в предупреждении сказано, что именно
    разорвёт Word. ValueError — только когда сетка не помещается в принципе
    (`columns * MIN_COLUMN > total`).
    """
    columns, starts, _ = layout(rows)
    need, want, longest, longest_width = _metrics(starts, columns, set(bold_rows))
    fair = total // columns
    for column in range(columns):
        want[column] = max(need[column], min(want[column], need[column] + 3 * fair))

    minimum = sum(need)
    warnings = []
    squeeze = minimum > total
    widths = list(need)
    if squeeze:
        # Таблица шире полосы. Отчёт всё равно собирается (как раньше, с равными
        # колонками), но сжимается по-умному: общий предел ширины колонки
        # опускается до тех пор, пока сетка не влезет, поэтому страдают только
        # самые широкие колонки, а узкие остаются как были.
        if columns * MIN_COLUMN > total:
            raise ValueError(
                "table: %d колонок по %d dxa минимум не влезают в %d dxa — "
                "разбейте таблицу на две или перенесите часть колонок в подпись"
                % (columns, MIN_COLUMN, total))
        low, high = MIN_COLUMN, max(need)
        while low < high:
            middle = (low + high + 1) // 2
            fitted = sum(max(MIN_COLUMN, min(value, middle)) for value in need)
            if fitted <= total:
                low = middle
            else:
                high = middle - 1
        widths = [max(MIN_COLUMN, min(value, low)) for value in need]
        leftover = total - sum(widths)
        order = sorted(range(columns), key=lambda i: (-(want[i] - widths[i]), i))
        for step in range(max(0, leftover)):
            widths[order[step % columns]] += 1
        for column in range(columns):
            if widths[column] >= need[column] or not longest[column]:
                continue
            warnings.append(
                "table: колонка %d: неразрывное значение %r (%d dxa) не влезает — "
                "Word разорвёт его, а колонка сжата до %d dxa. Варианты: разбить "
                "таблицу, вынести значение в отдельную колонку, задать table.widths вручную"
                % (column + 1, longest[column], longest_width[column], widths[column]))
    else:
        extra = total - minimum
        weight = [max(0, want[column] - need[column]) for column in range(columns)]
        if extra > 0:
            if sum(weight) <= 0:
                weight = [1] * columns
            total_weight = sum(weight)
            for column in range(columns):
                widths[column] += extra * weight[column] // total_weight
            remainder = total - sum(widths)
            order = sorted(range(columns), key=lambda i: (-(want[i] - widths[i]), i))
            for step in range(remainder):
                widths[order[step % columns]] += 1

        limit = int(fair * 1.5)
        for column in range(columns):
            if need[column] <= limit or not longest[column]:
                continue
            warnings.append(
                "table: колонка %d: обозначение %r шириной %d dxa не переносится и "
                "занимает %.0f%% ширины таблицы — соседние колонки сжимаются. "
                "Варианты: разбить таблицу, вынести обозначение в отдельную колонку, "
                "задать table.widths вручную"
                % (column + 1, longest[column], longest_width[column],
                   100.0 * need[column] / total))

    if columns * MIN_COLUMN <= total:
        for column in range(columns):
            deficit = MIN_COLUMN - widths[column]
            while deficit > 0:
                donor = max(range(columns), key=lambda i: widths[i])
                take = min(deficit, widths[donor] - MIN_COLUMN)
                if take <= 0:
                    break
                widths[donor] -= take
                widths[column] += take
                deficit -= take

    difference = total - sum(widths)
    if difference:
        widest = max(range(columns), key=lambda i: widths[i])
        widths[widest] += difference
    return Fit(widths, warnings)
