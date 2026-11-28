# -*- coding: utf-8 -*-
"""Универсальный сборщик отчётов .docx (чистый Python: zipfile + OOXML, без зависимостей).

Оформление отчёта по ГОСТ 7.32-2017 / ГОСТ 2.105-2019:
- Шрифт: Times New Roman 14 pt (основной текст, заголовки), 12 pt (подписи, таблицы),
  Courier New 10 pt (листинги программ).
- Основной текст: выравнивание по ширине (jc='both'), абзацный отступ (красная строка)
  1,25 см (709 dxa), межстрочный интервал полуторный (line=360), отбивки 0 pt.
- Заголовки: 14 pt полужирный с абзацным отступом 1,25 см, отбивка 12 pt сверху и 6 pt снизу,
  свойство keepNext (не отрывать от текста), без точки в конце.
- Рисунки и подписи: по центру, подпись 12 pt («Рисунок N — Название», без точки).
- Листинги кода: моноширинный шрифт 10 pt, одинарный интервал, выравнивание влево без красной строки.
- Поля страницы A4: левое 30 мм, правое 15 мм, верхнее 20 мм, нижнее 20 мм.
- Нумерация страниц: сквозная арабскими цифрами по центру внизу страницы, без точки,
  на титульном листе номер не отображается.
- Титульный лист: типовой для вузов РФ, все данные из файла контекста (--context, по умолчанию _context.json).

Использование:
    py make_docx.py --out Отчет_ЛР2.docx --num 2 --theme "Тема" \
        --content ЛР2/content.json [--context _context.json] [--no-title]

--context — JSON с данными титульного листа; обязателен, если строится титульник.
    Обязательные поля: university (список строк шапки титульника по порядку),
    discipline, student, group, teacher, city, year.
    teacher_title необязателен: если образец вуза не печатает должность и звание
    принимающего, поле можно не заполнять — строка «Принял» останется с фамилией.
    Необязательные поля переопределяют типовые формулировки титульника:
    performed_prefix ("Выполнил: ст. гр.  "), accepted_prefix ("Принял: "),
    report_label ("ЛАБОРАТОРНАЯ РАБОТА №%d"), discipline_label ("по дисциплине"),
    theme_label ("по теме") — используйте их вместо правки кода, если вуз
    отличается формулировками. Допустимы любые доп. поля (напр. variant) —
    они просто игнорируются тут.
--no-title — без титульного листа и шапки (для служебных документов, напр. text.docx).

Синхронизация с проектом: `scripts/make_docx.py` в папке скилла — канон, а
`_tools/make_docx.py` в проекте — генерируемая копия (её обновляет действие
`sync-builder`, правки вносятся в канон). Различия вузов выражаются данными
`_context.json` (university, report_label, discipline_label, theme_label,
performed_prefix, accepted_prefix, student_title, teacher_title, city, year),
а не правкой title_page(): структура титульника у проверенных вузов одна.

content.json — список элементов:
    {"h":  "Заголовок раздела"}               — полужирный Times New Roman 14 pt, красная строка 1,25 см, интервал 1.5
    {"p":  "текст"}                            — обычный абзац Times New Roman 14 pt, по ширине, отступ 1,25 см, 1.5 интервал
    {"code": "текст программы"}                — листинг Courier New 10 pt, одинарный интервал, без отступа
    {"codefile": "путь/к/файлу"}               — листинг из файла (UTF-8)
    "shaded": true                             — необязательный флаг для code/codefile:
                                                 серая подложка, акцентная левая граница
                                                 и рамка сверху/снизу
    {"img": "путь.png", "caption": "Подпись"}  — рисунок по центру + подпись 12 pt;
                                                  номер «Рисунок N — ...» ставится автоматически,
                                                  если подпись не начинается с «Рисунок N»
    "key": "ключ"                              — необязательный ключ блока img, table и formula:
                                                  на него ссылаются {E:ключ}, {T:ключ} и {F:ключ}
                                                  в любом тексте отчёта (абзацы, заголовки,
                                                  списки, ячейки, подписи)
    {"table": {"rows": [[...]], "widths": [dxa...], "header": true, "caption": "..."}}
                                               — таблица 12 pt; подпись «Таблица N — ...»
                                                  помещается над таблицей. Ячейка — строка
                                                  или {"text": "...", "colspan": 2, "rowspan": 2};
                                                  widths задаются по колонкам сетки, а без них
                                                  колонки подбираются по содержимому
    {"formula": "\\frac{a}{b}", "numbered": true}
                                               — формула OMML по центру, номер (N) справа;
                                                 поддержаны ^, _, \\frac{}, \\sqrt{}, греческие
                                                 буквы и математические символы
    {"formula": {"tex": "x^2", "key": "f_1"}}  — то же со ссылкой {F:f_1}: ключ живёт
                                                 в объекте формулы
    {"h2": "Подраздел"}                        — заголовок второго уровня (Heading2)
    {"ul": ["пункт", ...]} / {"ol": [...]}     — маркированный или нумерованный список
    {"link": "https://...", "text": "..."}     — внешняя гиперссылка
    {"pb": true}                               — разрыв страницы
Относительные пути в content.json разрешаются от каталога самого content.json.
"""
import sys, os, json, re, struct, zipfile, argparse
from collections import namedtuple
from pathlib import Path

# Каталог скрипта — в path явно: модуль импортируют и как `make_docx` (runner,
# тесты), и как `_tools/make_docx.py` из проекта, где рядом лежит копия таблиц.
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import report_tables
from report_tables import layout, normalize_cells, soft_wrap, text_width_twips

fit_table_widths = report_tables.fit

if sys.platform == "win32":
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    if hasattr(sys.stderr, "reconfigure"):
        sys.stderr.reconfigure(encoding="utf-8", errors="replace")

W = "http://schemas.openxmlformats.org/wordprocessingml/2006/main"
R = "http://schemas.openxmlformats.org/officeDocument/2006/relationships"
WP = "http://schemas.openxmlformats.org/drawingml/2006/wordprocessingDrawing"
A = "http://schemas.openxmlformats.org/drawingml/2006/main"
PIC = "http://schemas.openxmlformats.org/drawingml/2006/picture"

TNR = '<w:rFonts w:ascii="Times New Roman" w:hAnsi="Times New Roman" w:cs="Times New Roman"/>'
COURIER = '<w:rFonts w:ascii="Courier New" w:hAnsi="Courier New" w:cs="Courier New"/>'
TABLE_WIDTH = 9355

# Полоса набора A4 с полями 30/15/20/20 мм: полезная ширина 16,5 см, высота 22,5 см.
PAGE_TEXT_WIDTH_CM = 16.5
PAGE_TEXT_HEIGHT_CM = 22.5
IMAGE_DPI = 96.0
# PNG снимается при devicePixelRatio 2 (см. references/report-format.md), поэтому
# экранная ширина кадра вдвое меньше пиксельной; печать сравнивается с ней.
IMAGE_DEVICE_SCALE = 2.0
# Ниже этого отношения подписи на схеме печатаются мельче 6 pt — нечитаемо.
MIN_IMAGE_SCALE = 0.66
EMU_PER_CM = 360000

ImageFit = namedtuple("ImageFit",
                      "width_cm height_cm reason scale limit_width_cm limit_height_cm")

def esc(s):
    """Escape XML and drop control characters that make Word reject the file."""
    text = "".join(character for character in str(s)
                   if character in "\t\n\r" or ord(character) >= 0x20)
    return (text.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")
                 .replace('"', "&quot;"))

def run(text, font=TNR, sz=28, b=False, br_type=None, i=False):
    """Один run: sz в полукеглях (28 = 14 pt), b — полужирный, i — курсив, br_type — тип <w:br/>."""
    rpr = "<w:rPr>%s%s%s<w:sz w:val=\"%d\"/><w:szCs w:val=\"%d\"/></w:rPr>" % (
        font, "<w:b/>" if b else "", "<w:i/>" if i else "", sz, sz)
    br = '<w:br w:type="%s"/>' % br_type if br_type else ""
    return "<w:r>%s%s<w:t xml:space=\"preserve\">%s</w:t></w:r>" % (rpr, br, esc(text))

def para(runs, jc=None, spacing=True, ind=None, first_line=None,
         spacing_before=None, spacing_after=None, line=None, keep_next=False,
         style=None, hanging=None):
    """Абзац: runs — строка XML run'ов или их список.

    Поддерживает параметры оформления по ГОСТ 7.32 / ГОСТ 2.105:
    - jc: выравнивание ('both' — по ширине, 'center' — по центру, 'left', 'right')
    - first_line: абзацный отступ (красная строка) в dxa (709 dxa = 1,25 см)
    - ind: кортеж (left, right) в dxa
    - line: межстрочный интервал в dxa (240 = 1.0, 360 = 1.5)
    - spacing_before / spacing_after: отбивки до и после абзаца в dxa (120 dxa = 6 pt, 240 dxa = 12 pt)
    - keep_next: не отрывать абзац от следующего (для заголовков)
    """
    body = "".join(runs) if isinstance(runs, list) else runs
    ppr = ["<w:pPr>"]
    if style:
        ppr.append('<w:pStyle w:val="%s"/>' % style)
    if keep_next:
        ppr.append("<w:keepNext/>")
    if spacing:
        sb = 120 if spacing_before is None else spacing_before
        sa = 120 if spacing_after is None else spacing_after
        ln = 240 if line is None else line
        ppr.append('<w:spacing w:before="%d" w:after="%d" w:line="%d" w:lineRule="auto"/>' % (sb, sa, ln))
    elif spacing_before is not None or spacing_after is not None or line is not None:
        sb = 0 if spacing_before is None else spacing_before
        sa = 0 if spacing_after is None else spacing_after
        ln = 240 if line is None else line
        ppr.append('<w:spacing w:before="%d" w:after="%d" w:line="%d" w:lineRule="auto"/>' % (sb, sa, ln))
    ind_attrs = []
    if ind:
        ind_attrs.append('w:left="%d" w:right="%d"' % ind)
    if first_line is not None:
        ind_attrs.append('w:firstLine="%d"' % first_line)
    if hanging is not None:
        ind_attrs.append('w:hanging="%d"' % hanging)
    if ind_attrs:
        ppr.append('<w:ind %s/>' % " ".join(ind_attrs))
    if jc:
        ppr.append('<w:jc w:val="%s"/>' % jc)
    ppr.append("</w:pPr>")
    return "<w:p>%s%s</w:p>" % ("".join(ppr), body)

# Обязательные поля файла контекста для титульного листа.
# teacher_title необязателен: в образцах титульников многих вузов должность и
# звание принимающего не печатаются, и требовать их значило заставлять агента
# выдумывать значение или подменять его символом-пустышкой.
TITLE_FIELDS = ("university", "discipline", "student", "group",
                "teacher", "city", "year")

def load_context(path):
    """Читает файл контекста и проверяет обязательные поля титульного листа."""
    try:
        with open(path, encoding="utf-8-sig") as f:
            ctx = json.load(f)
    except FileNotFoundError:
        raise SystemExit("%s не найден — создайте файл контекста "
                         "(данные титульного листа) по ответам пользователя" % path)
    missing = [k for k in TITLE_FIELDS if not ctx.get(k)]
    if missing:
        raise SystemExit("в %s отсутствуют/пусты поля: %s — заполните по ответам "
                         "пользователя, не выдумывайте" % (path, ", ".join(missing)))
    if isinstance(ctx["university"], str):
        ctx["university"] = [ctx["university"]]
    return ctx

def title_line(left, right):
    """Title-page line: label on the left, value right-aligned via a tab stop."""
    return ('<w:p><w:pPr><w:tabs><w:tab w:val="right" w:pos="9355"/></w:tabs>'
            '<w:spacing w:after="120" w:line="240" w:lineRule="auto"/>'
            '<w:jc w:val="left"/></w:pPr>'
            '<w:r><w:rPr>%s<w:sz w:val="28"/><w:szCs w:val="28"/></w:rPr>'
            '<w:t xml:space="preserve">%s</w:t></w:r>'
            '<w:r><w:tab/></w:r>'
            '<w:r><w:rPr>%s<w:sz w:val="28"/><w:szCs w:val="28"/></w:rPr>'
            '<w:t xml:space="preserve">%s</w:t></w:r></w:p>'
            % (TNR, esc(left), TNR, esc(right)))


def title_page(num, theme, ctx):
    """Титульный лист — типовой для вузов РФ, все данные из ctx.

    Обязательные поля — TITLE_FIELDS. Необязательные поля (performed_prefix,
    accepted_prefix, report_label, discipline_label, theme_label, teacher_title)
    переопределяют типовые формулировки без правки кода. `teacher_title` можно не
    заполнять: если образец вуза не печатает должность и звание принимающего,
    строка «Принял» останется с одной фамилией. Структура титульника у
    проверенных вузов одна, различаются только строки, поэтому вуз настраивается
    данными `_context.json`, а эта функция не правится: `_tools/make_docx.py` —
    копия канона, `sync-builder` её перезаписывает.
    Ширины строк «Выполнил»/«Принял»: имя прижимается к правому краю."""
    done_left = ctx.get("performed_prefix", "Выполнил: ст. гр.  ") + ctx["group"]
    took_left = (ctx.get("accepted_prefix", "Принял: ")
                 + (ctx.get("teacher_title") or "")).rstrip()
    p = []
    for line in ctx["university"]:                                   # шапка вуза
        p.append(para(run(line), jc="center"))
    for _ in range(5):                                               # P04-P08
        p.append(para(run(""), jc="center"))
    p.append(para(run(ctx.get("report_label", "ЛАБОРАТОРНАЯ РАБОТА №%d") % num),
                   jc="center"))                                                # P09
    p.append(para(run(ctx.get("discipline_label", "по дисциплине")), jc="center"))  # P10
    p.append(para(run(ctx["discipline"]), jc="center", ind=(567, 566)))           # P11
    p.append(para(run(" "), jc="center", ind=(567, 566)))                        # P12
    p.append(para(run(ctx.get("theme_label", "по теме")), jc="center", ind=(567, 566)))  # P13
    p.append('<w:p><w:pPr><w:spacing w:after="0" w:line="240" w:lineRule="auto"/>'
             '<w:jc w:val="center"/></w:pPr>%s</w:p>' % run("«%s»" % theme))     # P14
    for _ in range(4):                                               # P15-P18
        p.append(para(run(""), jc="center"))
    p.append(title_line(done_left, str(ctx.get("student_title", ctx["student"]))))  # P19
    p.append(para(run(""), jc="both"))                                          # P20
    p.append(title_line(took_left, str(ctx["teacher"])))                        # P21
    for _ in range(6):                                                # P22-P27
        p.append(para(run(""), jc="both"))
    p.append(para(run("%s %s" % (ctx["city"], ctx["year"])), jc="center"))       # P28
    p.append('<w:p>%s</w:p>' % run("", br_type="page"))                          # P29
    return "".join(p)

def heading(text, level=1):
    """Заголовок раздела по ГОСТ 7.32:
    - Times New Roman 14 pt полужирный (sz=28, b=True)
    - абзацный отступ 1,25 см (first_line=709)
    - выравнивание влево (jc='left')
    - полуторный интервал (line=360)
    - отбивки: 12 pt сверху (240 dxa), 6 pt снизу (120 dxa)
    - keepNext: заголовок не отрывается от текста следующего абзаца
    - style Heading1/Heading2: навигация и оглавление в Word
    """
    style = "Heading2" if level >= 2 else "Heading1"
    return para(run(text, sz=28, b=True), jc="left", first_line=709,
                spacing_before=240, spacing_after=120, line=360, keep_next=True,
                style=style)

def body_para(text):
    """Основной текст по ГОСТ 7.32:
    - Times New Roman 14 pt (sz=28)
    - выравнивание по ширине (jc='both')
    - абзацный отступ (красная строка) 1,25 см (first_line=709)
    - полуторный межстрочный интервал (line=360)
    - отбивки: 0 pt
    """
    lines = [p for p in text.split("\n") if p.strip()] if "\n" in text else [text]
    return "".join(
        para(run(line, sz=28), jc="both", first_line=709,
             spacing_before=0, spacing_after=0, line=360)
        for line in lines
    )

def _code_line(text, shaded, first, last):
    """One listing line; optional grey fill, accent border and a frame."""
    # pPr children follow the OOXML order: pBdr, shd, spacing, ind, jc.
    ppr = []
    if shaded:
        borders = []
        if first:
            borders.append('<w:top w:val="single" w:sz="6" w:space="4" w:color="A0A0A0"/>')
        borders.append('<w:left w:val="single" w:sz="12" w:space="4" w:color="A0A0A0"/>')
        if last:
            borders.append('<w:bottom w:val="single" w:sz="6" w:space="4" w:color="A0A0A0"/>')
        ppr.append('<w:pBdr>%s</w:pBdr>' % "".join(borders))
        ppr.append('<w:shd w:val="clear" w:color="auto" w:fill="F2F2F2"/>')
    ppr.append('<w:spacing w:before="0" w:after="0" w:line="240" w:lineRule="auto"/>')
    if shaded:
        ppr.append('<w:ind w:left="120" w:right="120"/>')
    ppr.append('<w:jc w:val="left"/>')
    return '<w:p><w:pPr>%s</w:pPr>%s</w:p>' % (
        "".join(ppr), run(text if text else " ", font=COURIER, sz=20))


def code_block(code, shaded=False):
    """Листинг программы:
    - моноширинный шрифт Courier New 10 pt (sz=20)
    - одинарный межстрочный интервал (line=240)
    - выравнивание по левому краю без красной строки (jc='left', first_line=None)
    - нулевые отбивки между строками листинга (spacing_before=0, spacing_after=0)
    - shaded=True добавляет серую подложку, акцентную левую границу и рамку
      сверху/снизу; таблица для этого не нужна, подсчёт таблиц не меняется
    """
    lines = code.rstrip("\n").split("\n")
    return "".join(
        _code_line(line, shaded, index == 0, index == len(lines) - 1)
        for index, line in enumerate(lines)
    )

def fit_image_size(width_px, height_px, width_cm=None):
    """Печатный размер рисунка на полосе набора A4.

    width_px × height_px — пиксели PNG, width_cm — необязательный предел ширины
    из content.json. Возвращает ImageFit:

    - width_cm, height_cm — печатный размер: ширина не больше полосы 16,5 см
      (или width_cm, если он меньше), высота не больше 22,5 см;
    - reason — чем размер ограничен: None (вписался как есть), "width" (ужат по
      ширине полосы), "manual" (ужат по width_cm), "height" (ужат по высоте:
      кадр выше листа, его нужно переснять областью);
    - scale — печатная ширина к экранной: PNG снят при 2×, то есть его экранная
      ширина вдвое меньше пиксельной; scale < MIN_IMAGE_SCALE значит, что
      подписи на схеме напечатаются мельче 6 pt;
    - limit_width_cm, limit_height_cm — размер до ограничения по высоте: это те
      числа, которыми сообщение объясняет обрезку (1280×3451 при 16,5 см ширины
      занял бы 44,5 см). Для остальных случаев совпадают с width_cm/height_cm.

    Одни и те же числа используют сборщик (image_xml) и проверка доказательства
    (lab_runner.check_screenshot), поэтому DOCX и гейт не расходятся.
    """
    if (not isinstance(width_px, int) or not isinstance(height_px, int)
            or isinstance(width_px, bool) or isinstance(height_px, bool)
            or width_px < 1 or height_px < 1):
        raise ValueError("размер PNG должен быть целым и положительным: %r×%r"
                         % (width_px, height_px))
    if width_cm is not None:
        if (isinstance(width_cm, bool) or not isinstance(width_cm, (int, float))
                or width_cm <= 0):
            raise ValueError("width_cm должен быть положительным числом: %r" % (width_cm,))
        width_cm = float(width_cm)
    natural_w = width_px / IMAGE_DPI * 2.54
    limit = PAGE_TEXT_WIDTH_CM
    reason = "width" if natural_w > limit else None
    if width_cm is not None and width_cm < limit:
        limit = width_cm
        reason = "manual"
    printed_w = min(natural_w, limit)
    height_at_limit = printed_w * height_px / width_px
    printed_h = height_at_limit
    if printed_h > PAGE_TEXT_HEIGHT_CM:
        printed_h = PAGE_TEXT_HEIGHT_CM
        printed_w = printed_h * width_px / height_px
        reason = "height"
    screen_w = width_px / IMAGE_DEVICE_SCALE / IMAGE_DPI * 2.54
    return ImageFit(printed_w, printed_h, reason, printed_w / screen_w,
                    height_at_limit * width_px / height_px, height_at_limit)


def image_xml(png_path, rid, img_id, width_cm=None):
    """Рисунок по центру + подпись. Возвращает (XML, данные PNG).

    Размер считает fit_image_size(): ширина ≤ 16,5 см, высота ≤ 22,5 см. Кадр
    выше листа и слишком мелкий масштаб дают предупреждение с числами — те же
    числа проверяет quality-gate (lab_runner.check_screenshot).
    """
    with open(png_path, "rb") as f:
        data = f.read()
    if len(data) < 24 or data[:8] != b"\x89PNG\r\n\x1a\n" or data[12:16] != b"IHDR":
        raise ValueError("рисунок должен быть корректным PNG: %s" % png_path)
    wpx, hpx = struct.unpack(">II", data[16:24])
    fit = fit_image_size(wpx, hpx, width_cm)
    if fit.reason == "height":
        print("WARNING: рисунок %s (%d×%d px): при ширине %.1f см высота %.1f см — "
              "больше полосы 22,5 см; высота ограничена 22,5 см, ширина стала "
              "%.1f см. Снимите окно или область, а не всю страницу"
              % (png_path, wpx, hpx, fit.limit_width_cm, fit.limit_height_cm,
                 fit.width_cm))
    elif fit.scale < MIN_IMAGE_SCALE:
        print("WARNING: рисунок %s сжимается до %d%% экранного размера "
              "(печать %.1f см): подписи на схеме будут мельче 6 pt, "
              "перерисуйте её компактнее"
              % (png_path, round(fit.scale * 100), fit.width_cm))
    emu_w = int(round(fit.width_cm * EMU_PER_CM))
    emu_h = int(round(fit.height_cm * EMU_PER_CM))
    drawing = (
        '<w:r><w:drawing><wp:inline xmlns:wp="%(wp)s" distT="0" distB="0" distL="0" distR="0">'
        '<wp:extent cx="%(w)d" cy="%(h)d"/><wp:effectExtent l="0" t="0" r="0" b="0"/>'
        '<wp:docPr id="%(id)d" name="Рисунок %(id)d"/>'
        '<wp:cNvGraphicFramePr><a:graphicFrameLocks xmlns:a="%(a)s" noChangeAspect="1"/></wp:cNvGraphicFramePr>'
        '<a:graphic xmlns:a="%(a)s"><a:graphicData uri="%(pic)s">'
        '<pic:pic xmlns:pic="%(pic)s"><pic:nvPicPr>'
        '<pic:cNvPr id="%(id)d" name="Рисунок %(id)d"/><pic:cNvPicPr/></pic:nvPicPr>'
        '<pic:blipFill><a:blip r:embed="%(rid)s"/><a:stretch><a:fillRect/></a:stretch></pic:blipFill>'
        '<pic:spPr><a:xfrm><a:off x="0" y="0"/><a:ext cx="%(w)d" cy="%(h)d"/></a:xfrm>'
        '<a:prstGeom prst="rect"><a:avLst/></a:prstGeom></pic:spPr></pic:pic>'
        '</a:graphicData></a:graphic></wp:inline></w:drawing></w:r>'
    ) % {"wp": WP, "a": A, "pic": PIC, "w": emu_w, "h": emu_h, "id": img_id, "rid": rid}
    return drawing, data


def _normalize_table_cells(row, row_number):
    """Оставить прежнее имя: реализация переехала в `report_tables`."""
    return normalize_cells(row, row_number)


def _layout_table(rows):
    """Оставить прежнее имя: реализация переехала в `report_tables`."""
    return layout(rows)


def table_xml(spec, resolve=None, warn=True):
    """Return OOXML for {rows, widths?, header?, caption?} with cell spans.

    A cell is either a string or {"text": ..., "colspan": N, "rowspan": M}.
    `resolve` подставляет номера вместо ссылок {T:ключ} в тексте ячеек, `warn`
    печатает предупреждения автоширин (preflight их не печатает: там важны
    только ошибки).
    """
    rows_spec = spec.get("rows")
    if not isinstance(rows_spec, list) or not rows_spec or not all(isinstance(row, list) for row in rows_spec):
        raise ValueError("table.rows должен быть непустым списком строк")
    if not any(rows_spec):
        raise ValueError("table.rows не может состоять только из пустых строк")
    rows = [_normalize_table_cells(row, index + 1) for index, row in enumerate(rows_spec)]
    if resolve is not None:
        for row in rows:
            for cell in row:
                cell["text"] = resolve(str(cell["text"]))
    width, starts, _occupied = _layout_table(rows)

    widths = spec.get("widths")
    if widths is None:
        # Ширины по содержимому: длинные идентификаторы не распирают колонку,
        # а неразрывные обозначения получают нужную им ширину. Шапка жирная —
        # её меряем с надбавкой, иначе последняя буква заголовка уезжает на
        # вторую строку.
        bold_rows = {0} if spec.get("header", True) else ()
        fitted = fit_table_widths(rows, TABLE_WIDTH, bold_rows)
        widths = fitted.widths
        if warn:
            for message in fitted.warnings:
                print("WARNING: %s" % message)
    if (not isinstance(widths, list) or len(widths) != width or
            any(not isinstance(value, int) or isinstance(value, bool) or value <= 0 for value in widths)):
        raise ValueError("table.widths должен содержать положительную ширину для каждой из %d колонок" % width)
    if sum(widths) > TABLE_WIDTH:
        raise ValueError("сумма table.widths не должна превышать %d dxa" % TABLE_WIDTH)
    header = spec.get("header", True)
    # Рамка таблицы: все шесть линий одной толщины, 0,75 pt (sz=6).
    # 0,5 pt на залитой шапке на печати и на экране читается как отсутствующая
    # линия, а разная толщина контура и внутренних линий даёт «жирные» бока при
    # тонкой верхней границе. Одинаковая толщина убирает оба эффекта.
    borders = ('<w:tblBorders>'
               '<w:top w:val="single" w:sz="6" w:color="auto"/>'
               '<w:left w:val="single" w:sz="6" w:color="auto"/>'
               '<w:bottom w:val="single" w:sz="6" w:color="auto"/>'
               '<w:right w:val="single" w:sz="6" w:color="auto"/>'
               '<w:insideH w:val="single" w:sz="6" w:color="auto"/>'
               '<w:insideV w:val="single" w:sz="6" w:color="auto"/>'
               '</w:tblBorders>')
    # Фиксированная разметка колонок: без tblLayout=fixed Word пересчитывает
    # ширины по содержимому и длинные слова выходят за границы ячеек.
    cell_margins = ('<w:tblCellMar>'
                    '<w:top w:w="40" w:type="dxa"/><w:left w:w="108" w:type="dxa"/>'
                    '<w:bottom w:w="40" w:type="dxa"/><w:right w:w="108" w:type="dxa"/>'
                    '</w:tblCellMar>')
    # Порядок детей w:tblPr — по схеме CT_TblPr: tblW, tblBorders, tblLayout,
    # tblCellMar, tblLook. Word терпит перестановку, остальные просмотрщики нет;
    # tblLook снимает с таблицы стилевые полосы, которые Word иначе дорисовывает.
    out = ['<w:tbl><w:tblPr><w:tblW w:w="%d" w:type="dxa"/>%s'
           '<w:tblLayout w:type="fixed"/>%s'
           '<w:tblLook w:val="0000" w:firstRow="0" w:lastRow="0" w:firstColumn="0" '
           'w:lastColumn="0" w:noHBand="0" w:noVBand="0"/>'
           '</w:tblPr>' % (sum(widths), borders, cell_margins)]
    out.append('<w:tblGrid>%s</w:tblGrid>' % ''.join(
        '<w:gridCol w:w="%d"/>' % value for value in widths))
    for row_index in range(len(rows)):
        cells = []
        column = 0
        while column < width:
            cell = starts[row_index].get(column)
            if cell is None:
                cells.append(
                    '<w:tc><w:tcPr><w:tcW w:w="%d" w:type="dxa"/><w:vMerge/></w:tcPr><w:p/></w:tc>'
                    % widths[column]
                )
                column += 1
                continue
            properties = ['<w:tcW w:w="%d" w:type="dxa"/>'
                          % sum(widths[column:column + cell["colspan"]])]
            if cell["colspan"] > 1:
                properties.append('<w:gridSpan w:val="%d"/>' % cell["colspan"])
            if cell["rowspan"] > 1:
                properties.append('<w:vMerge w:val="restart"/>')
            if header and row_index == 0:
                # Головка таблицы: те же границы, что у всех, плюс заливка и
                # полужирное начертание.
                properties.append('<w:shd w:val="clear" w:fill="D9EAD3"/>')
            paragraphs = []
            for line in str(cell["text"]).split("\n"):
                paragraphs.append(para(
                    run(soft_wrap(line) if line else " ", sz=24,
                        b=bool(header and row_index == 0)),
                    jc="left", first_line=None, spacing_before=40, spacing_after=40, line=240,
                    keep_next=bool(header and row_index == 0),
                ))
            cells.append('<w:tc><w:tcPr>%s</w:tcPr>%s</w:tc>' % ("".join(properties), "".join(paragraphs)))
            column += cell["colspan"]
        row_properties = '<w:cantSplit/>'
        if header and row_index == 0:
            # Повтор шапки на каждой странице таблицы: ГОСТ 7.32 требует
            # повторять головку, а keepNext не оставляет её одну внизу листа.
            row_properties = '<w:tblHeader/>' + row_properties
        out.append('<w:tr><w:trPr>%s</w:trPr>%s</w:tr>' % (row_properties, ''.join(cells)))
    return ''.join(out) + '</w:tbl>'


CONTENT_TYPES = """<?xml version="1.0" encoding="UTF-8" standalone="yes"?>
<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types">
<Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/>
<Default Extension="png" ContentType="image/png"/>
<Default Extension="xml" ContentType="application/xml"/>
<Override PartName="/word/document.xml" ContentType="application/vnd.openxmlformats-officedocument.wordprocessingml.document.main+xml"/>
<Override PartName="/word/styles.xml" ContentType="application/vnd.openxmlformats-officedocument.wordprocessingml.styles+xml"/>
<Override PartName="/word/footer1.xml" ContentType="application/vnd.openxmlformats-officedocument.wordprocessingml.footer+xml"/>
<Override PartName="/word/settings.xml" ContentType="application/vnd.openxmlformats-officedocument.wordprocessingml.settings+xml"/>
</Types>"""

RELS = """<?xml version="1.0" encoding="UTF-8" standalone="yes"?>
<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">
<Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/officeDocument" Target="word/document.xml"/>
</Relationships>"""

DOC_RELS = """<?xml version="1.0" encoding="UTF-8" standalone="yes"?>
<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">
<Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/styles" Target="styles.xml"/>
<Relationship Id="rId2" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/footer" Target="footer1.xml"/>
%s</Relationships>"""

STYLES = """<?xml version="1.0" encoding="UTF-8" standalone="yes"?>
<w:styles xmlns:w="%(w)s">
<w:docDefaults><w:rPrDefault><w:rPr>%(tnr)s<w:sz w:val="28"/><w:szCs w:val="28"/><w:lang w:val="ru-RU"/></w:rPr></w:rPrDefault>
<w:pPrDefault><w:pPr><w:spacing w:before="0" w:after="0" w:line="360" w:lineRule="auto"/></w:pPr></w:pPrDefault></w:docDefaults>
<w:style w:type="paragraph" w:default="1" w:styleId="Normal"><w:name w:val="Normal"/><w:qFormat/></w:style>
<w:style w:type="paragraph" w:styleId="Heading1"><w:name w:val="heading 1"/><w:basedOn w:val="Normal"/><w:next w:val="Normal"/><w:qFormat/><w:pPr><w:keepNext/><w:outlineLvl w:val="0"/></w:pPr><w:rPr><w:b/></w:rPr></w:style>
<w:style w:type="paragraph" w:styleId="Heading2"><w:name w:val="heading 2"/><w:basedOn w:val="Normal"/><w:next w:val="Normal"/><w:qFormat/><w:pPr><w:keepNext/><w:outlineLvl w:val="1"/></w:pPr><w:rPr><w:b/></w:rPr></w:style>
</w:styles>"""

FOOTER = ('<?xml version="1.0" encoding="UTF-8" standalone="yes"?>\n'
          '<w:ftr xmlns:w="%s">%s</w:ftr>') % (
    W,
    para('<w:r><w:fldChar w:fldCharType="begin"/></w:r>'
         '<w:r><w:instrText xml:space="preserve"> PAGE </w:instrText></w:r>'
         '<w:r><w:fldChar w:fldCharType="end"/></w:r>',
         jc="center", first_line=None, spacing_before=0, spacing_after=0, line=240))

SECT_BASE = ('<w:sectPr><w:footerReference w:type="default" r:id="rId2"/>'
             '<w:pgSz w:w="11906" w:h="16838"/><w:pgMar w:top="1134" w:right="850" '
             'w:bottom="1134" w:left="1701" w:header="708" w:footer="708" w:gutter="0"/>%s'
             '</w:sectPr>')
SECT_PR = SECT_BASE % "<w:titlePg/>"
# text.docx has no title page: without titlePg its first page gets a number.
SECT_PR_PLAIN = SECT_BASE % ""

# Верхний колонтитул: подпись автора на каждом листе (по требованию методичек).
SETTINGS = ('<?xml version="1.0" encoding="UTF-8" standalone="yes"?>\n'
            '<w:settings xmlns:w="%s">'
            '<w:defaultTabStop w:val="708"/>'
            '<w:autoHyphenation w:val="true"/>'
            '<w:consecutiveHyphenLimit w:val="2"/>'
            '<w:hyphenationZone w:val="357"/>'
            '<w:doNotHyphenateCaps w:val="true"/>'
            '</w:settings>') % W

HEADER_OVERRIDE = ('<Override PartName="/word/header1.xml" ContentType='
                   '"application/vnd.openxmlformats-officedocument'
                   '.wordprocessingml.header+xml"/>')


def header_part(text):
    """Верхний колонтитул: подпись автора — полужирный курсив, мелкий кегль, справа."""
    return ('<?xml version="1.0" encoding="UTF-8" standalone="yes"?>\n'
            '<w:hdr xmlns:w="%s">%s</w:hdr>') % (
        W, para(run(text, sz=20, b=True, i=True), jc="right", first_line=None,
                spacing_before=0, spacing_after=0, line=240))

# --- Ссылки на формулы, рисунки и таблицы ---------------------------------
# Плейсхолдер {F:ключ} разворачивается в номер формулы, {T:ключ} — таблицы,
# {E:ключ} — рисунка. Номер берётся из той же карты, что и подпись, поэтому
# вставка формулы в середину отчёта перенумеровывает и подписи, и ссылки.
NUMBER_KINDS = {"F": "formula", "T": "table", "E": "figure"}
PLACEHOLDER = re.compile(r"\{(?P<code>[FTE]):(?P<key>[^{}\s]*)\}")
KEY_PATTERN = re.compile(r"^[A-Za-z0-9_.\-]+$")
Numbering = namedtuple("Numbering", "by_index keys problems")

CONTENT_KINDS = ("h", "h2", "p", "code", "codefile", "table", "ul", "ol",
                 "link", "formula", "img", "pb")
OPTIONAL_FIELDS = {"caption": ("img", "table"), "width_cm": ("img",),
                   "shaded": ("code", "codefile"), "numbered": ("formula",),
                   "key": ("formula", "img", "table")}


def block_key(item, kind):
    """Ключ блока: поле `key` рядом с типом или внутри объекта формулы."""
    value = item.get(kind)
    if isinstance(value, dict) and "key" in value:
        return value.get("key")
    return item.get("key")


def numbering(content):
    """Первый проход: номера блоков и карта «ключ → номер».

    Счётчики формул, таблиц и рисунков независимы и растут в порядке блоков —
    так же, как их нумерует сборка. Номер ненумерованной формулы (`"numbered":
    false`) остаётся `None`: ссылаться на неё нечем.
    """
    counters = {"formula": 0, "table": 0, "figure": 0}
    counter_of = {"formula": "formula", "table": "table", "img": "figure"}
    by_index = {}
    keys = {"formula": {}, "table": {}, "figure": {}}
    owners = {}
    problems = []

    for index, item in enumerate(content):
        if not isinstance(item, dict):
            continue
        kind = None
        for candidate in ("formula", "table", "img"):
            if candidate in item:
                kind = candidate
                break
        if kind is None:
            continue
        counter = counter_of[kind]
        number = None
        if kind == "formula":
            value = item[kind]
            numbered = (value.get("numbered", item.get("numbered", True))
                        if isinstance(value, dict) else item.get("numbered", True))
            if numbered is not False:
                counters[counter] += 1
                number = counters[counter]
        else:
            counters[counter] += 1
            number = counters[counter]
        by_index[index] = {"kind": kind, "number": number}

        key = block_key(item, kind)
        if key is None:
            continue
        if not isinstance(key, str) or not key.strip():
            problems.append((index, "ключ должен быть непустой строкой"))
        elif not KEY_PATTERN.match(key.strip()):
            problems.append((index, "ключ %r: допустимы буквы, цифры, «_», «-» и «.»" % key))
        elif number is None:
            problems.append((index, "ключ %r у ненумерованной формулы: на неё нельзя "
                                    "сослаться {F:%s}; уберите numbered: false или ключ"
                             % (key, key)))
        elif key in owners:
            problems.append((index, "ключ %r уже объявлен в блоке %d" % (key, owners[key] + 1)))
        else:
            owners[key] = index
            keys[counter][key] = number
    return Numbering(by_index, keys, problems)


def references(text, keys):
    """Подставить номера вместо `{F:ключ}`, `{T:ключ}` и `{E:ключ}`."""
    def replace(match):
        code = match.group("code")
        key = match.group("key")
        table = keys[NUMBER_KINDS[code]]
        if not key:
            raise ValueError("ссылка {%s:} без ключа: укажите ключ блока" % code)
        if key not in table:
            raise ValueError("ссылка {%s:%s} не найдена: такого ключа нет ни в одном блоке"
                             % (code, key))
        return str(table[key])
    return PLACEHOLDER.sub(replace, str(text))


def text_values(item):
    """Пары (поле, текст), где допустимы ссылки: абзацы, заголовки, списки, ячейки, подписи."""
    if not isinstance(item, dict):
        return
    for field in ("h", "h2", "p"):
        value = item.get(field)
        if isinstance(value, str):
            yield field, value
    for field in ("ul", "ol"):
        value = item.get(field)
        if isinstance(value, list):
            for entry in value:
                if isinstance(entry, str):
                    yield field, entry
    if isinstance(item.get("caption"), str):
        yield "caption", item["caption"]
    table = item.get("table")
    if isinstance(table, dict):
        if isinstance(table.get("caption"), str):
            yield "table.caption", table["caption"]
        if isinstance(table.get("rows"), list):
            for row in table["rows"]:
                if not isinstance(row, list):
                    continue
                for cell in row:
                    if isinstance(cell, str):
                        yield "table.rows", cell
                    elif isinstance(cell, dict) and isinstance(cell.get("text"), str):
                        yield "table.rows", cell["text"]


def caption_number_problem(index, caption, pattern, expected, label):
    """Ручной номер подписи должен совпадать с вычисленным (счётчик один)."""
    match = pattern.match(str(caption))
    if not match:
        return None
    actual = int(re.search(r"\d+", match.group(0)).group(0))
    if actual == expected:
        return None
    return (index, "подпись «%s %d …»: ручной номер не совпадает с вычисленным (%d) — "
                   "нумерация сквозная, номер ставит сборщик; уберите номер из подписи"
            % (label, actual, expected))


def reference_problems(content, numbers):
    """Все проблемы ссылок и подписей: ключи, неразрешённые плейсхолдеры, ручные номера."""
    found = list(numbers.problems)
    for index, item in enumerate(content):
        for field, text in text_values(item):
            for match in PLACEHOLDER.finditer(text):
                code, key = match.group("code"), match.group("key")
                if key and key in numbers.keys[NUMBER_KINDS[code]]:
                    continue
                if not key:
                    found.append((index, "поле %s: ссылка {%s:} без ключа — укажите ключ блока"
                                          % (field, code)))
                else:
                    found.append((index, "поле %s: ссылка {%s:%s} не найдена — такого ключа нет "
                                         "ни в одном блоке; проверьте опечатку или добавьте key"
                                         % (field, code, key)))
    for index, item in enumerate(content):
        info = numbers.by_index.get(index)
        if not info or info["number"] is None:
            continue
        if "img" in item and isinstance(item.get("caption"), str):
            message = caption_number_problem(index, item["caption"], FIGURE_CAPTION,
                                             info["number"], "Рисунок")
        elif "table" in item and isinstance(item.get("table"), dict):
            caption = item["table"].get("caption")
            message = (caption_number_problem(index, caption, TABLE_CAPTION,
                                              info["number"], "Таблица")
                       if isinstance(caption, str) else None)
        else:
            message = None
        if message:
            found.append(message)
    found.sort(key=lambda pair: pair[0])
    return ["блок %d: %s" % (index + 1, message) for index, message in found]



def _is_text(value):
    return isinstance(value, str) and bool(value.strip())


def _png_dimensions(path):
    with open(path, "rb") as stream:
        head = stream.read(24)
    if len(head) < 24 or head[:8] != b"\x89PNG\r\n\x1a\n" or head[12:16] != b"IHDR":
        return None
    return struct.unpack(">II", head[16:24])


def content_problems(content, workdir=".", num=None, theme=None, title=True):
    """Collect every content.json problem at once: block number, field and reason.

    Сборка отчёта раньше падала на первой же ошибке, и каждая правка требовала
    нового прогона. Preflight возвращает список всех проблем, чтобы их можно было
    исправить за один заход; `build()` и `--validate` используют его же.
    Геометрия `img` проверяется через fit_image_size(): кадр выше листа — ошибка,
    потому что отчёт обрежет его молча.
    """
    def problem(index, message):
        return "блок %d: %s" % (index + 1, message)

    def resolve(value):
        path = Path(str(value))
        return path if path.is_absolute() else Path(workdir) / path

    problems = []
    if not isinstance(content, list):
        return ["content.json: ожидается JSON-массив блоков, получено %s"
                % type(content).__name__]
    if not content:
        return ["content.json: список блоков пуст"]
    # Номера считаются до проверки блоков: таблица проверяется уже с номерами
    # вместо ссылок, поэтому ширины и текст совпадают со сборкой.
    numbers = numbering(content)

    def substitute(text):
        try:
            return references(text, numbers.keys)
        except ValueError:
            return text

    for index, item in enumerate(content):
        if not isinstance(item, dict):
            problems.append(problem(index, "блок должен быть объектом, а не %s"
                                    % type(item).__name__))
            continue
        kinds = [key for key in CONTENT_KINDS if key in item]
        if not kinds:
            problems.append(problem(index, "не указан тип блока; допустимые ключи: %s"
                                    % ", ".join(CONTENT_KINDS)))
            continue
        if len(kinds) > 1:
            problems.append(problem(index, "несколько типов в одном блоке: %s"
                                    % ", ".join(kinds)))
            continue
        kind = kinds[0]
        value = item[kind]
        if kind in ("h", "h2", "p", "code"):
            # пустая и пробельная строка — допустимый отступ-разделитель
            if not isinstance(value, str):
                problems.append(problem(index, "%s должен быть строкой, а не %s"
                                        % (kind, type(value).__name__)))
                continue
        elif kind == "codefile":
            if not _is_text(value):
                problems.append(problem(index, "codefile должен быть путём к файлу"))
                continue
            path = resolve(value)
            if not path.is_file():
                problems.append(problem(index, "codefile не найден: %s" % path))
                continue
            try:
                path.read_text(encoding="utf-8")
            except (UnicodeDecodeError, OSError) as exc:
                problems.append(problem(index, "codefile не читается как UTF-8: %s (%s)"
                                        % (path, exc)))
                continue
        elif kind == "img":
            if not _is_text(value):
                problems.append(problem(index, "img должен быть путём к PNG"))
                continue
            path = resolve(value)
            if not path.is_file():
                problems.append(problem(index, "img не найден: %s" % path))
                continue
            if path.suffix.casefold() != ".png":
                problems.append(problem(index, "img должен быть PNG, а не %s: %s"
                                        % (path.suffix or "файл без расширения", path)))
                continue
            dimensions = _png_dimensions(path)
            if dimensions is None:
                problems.append(problem(index, "img не является корректным PNG: %s" % path))
                continue
            try:
                fit = fit_image_size(dimensions[0], dimensions[1], item.get("width_cm"))
            except ValueError as exc:
                problems.append(problem(index, "img %s: %s" % (path, exc)))
                continue
            if fit.reason == "height":
                max_width = int(PAGE_TEXT_HEIGHT_CM * dimensions[0] / dimensions[1] * 10) / 10
                problems.append(problem(
                    index,
                    "img %s (%d×%d) при ширине %.1f см занимает %.1f см по высоте — "
                    "больше полосы 22,5 см; снимите окно или область или задайте "
                    "width_cm не больше %.1f"
                    % (path, dimensions[0], dimensions[1], fit.limit_width_cm,
                       fit.limit_height_cm, max_width)))
                continue
        elif kind == "table":
            try:
                table_xml(value, resolve=substitute, warn=False)
            except (ValueError, AttributeError, TypeError) as exc:
                problems.append(problem(index, "table: %s" % exc))
                continue
        elif kind in ("ul", "ol"):
            if (not isinstance(value, list) or not value
                    or not all(_is_text(entry) for entry in value)):
                problems.append(problem(index, "%s должен быть непустым списком строк" % kind))
                continue
        elif kind == "link":
            if not _is_text(value):
                problems.append(problem(index, "link должен быть непустой строкой"))
                continue
            if item.get("text") is not None and not isinstance(item["text"], str):
                problems.append(problem(index, "link.text должен быть строкой"))
                continue
        elif kind == "formula":
            source = value.get("tex") if isinstance(value, dict) else value
            if isinstance(value, dict):
                extra = sorted(set(value) - {"tex", "key", "numbered"})
                if extra:
                    problems.append(problem(index, "в объекте формулы лишние поля: %s"
                                            % ", ".join(extra)))
                    continue
            if not _is_text(source):
                problems.append(problem(index, "formula должна быть непустой строкой "
                                                "(или объектом с полем tex)"))
                continue
            try:
                formula_xml(source, 1)
            except (ValueError, KeyError, IndexError) as exc:
                problems.append(problem(index, "formula: %s" % exc))
                continue
        for field, owners in OPTIONAL_FIELDS.items():
            if field in item and kind not in owners:
                problems.append(problem(index, "поле %s не относится к блоку %s" % (field, kind)))
    problems.extend(reference_problems(content, numbers))
    if title and num is not None and theme is not None and len(content) >= 2:
        automatic_title = "Лабораторная работа №%d" % num
        automatic_theme = "по теме «%s»" % theme
        first, second = content[0], content[1]
        if (isinstance(first, dict) and isinstance(second, dict)
                and first.get("h") == automatic_title
                and second.get("h") in (theme, automatic_theme)):
            problems.append(
                "блоки 1-2: дубль автоматической шапки отчёта (её ставит сборщик "
                "по --num/--theme); начинайте с содержательного раздела")
    return problems


def validate_content(content, num, theme, title, workdir="."):
    """Raise one error listing every content problem, so the report is never half-checked."""
    problems = content_problems(content, workdir, num, theme, title)
    if problems:
        raise ValueError("content.json: %d проблем(ы)\n  - %s"
                         % (len(problems), "\n  - ".join(problems)))

MATH_NAMESPACE = "http://schemas.openxmlformats.org/officeDocument/2006/math"
MATH_SYMBOLS = {
    "alpha": "α", "beta": "β", "gamma": "γ", "delta": "δ", "epsilon": "ε",
    "zeta": "ζ", "eta": "η", "theta": "θ", "lambda": "λ", "mu": "μ",
    "nu": "ν", "xi": "ξ", "pi": "π", "rho": "ρ", "sigma": "σ", "tau": "τ",
    "phi": "φ", "chi": "χ", "psi": "ψ", "omega": "ω",
    "Gamma": "Γ", "Delta": "Δ", "Theta": "Θ", "Lambda": "Λ", "Xi": "Ξ",
    "Pi": "Π", "Sigma": "Σ", "Phi": "Φ", "Psi": "Ψ", "Omega": "Ω",
    "cdot": "·", "times": "×", "pm": "±", "le": "≤", "ge": "≥", "ne": "≠",
    "approx": "≈", "infty": "∞", "sum": "∑", "int": "∫", "partial": "∂",
    "to": "→",
}


def _math_run(text):
    return '<m:r><m:t xml:space="preserve">%s</m:t></m:r>' % esc(text)


def _math_command(text, index):
    cursor = index + 1
    while cursor < len(text) and text[cursor].isalpha():
        cursor += 1
    if cursor == index + 1:
        return text[index + 1:index + 2], index + 2
    return text[index + 1:cursor], cursor


def _math_group(text, index):
    depth = 0
    start = index + 1
    while index < len(text):
        if text[index] == "{":
            depth += 1
        elif text[index] == "}":
            depth -= 1
            if depth == 0:
                return text[start:index], index + 1
        index += 1
    raise ValueError("в формуле не закрыта фигурная скобка")


def _math_required_group(text, index):
    if index >= len(text) or text[index] != "{":
        raise ValueError("в формуле ожидается группа {...}")
    return _math_group(text, index)


def _math_atom(text, index):
    if index >= len(text):
        raise ValueError("в формуле пропущен индекс или степень")
    if text[index] == "{":
        group, index = _math_group(text, index)
        return "".join(_math_nodes(group)), index
    if text[index] == "\\":
        name, index = _math_command(text, index)
        return _math_run(MATH_SYMBOLS.get(name, name)), index
    return _math_run(text[index]), index + 1


def _math_nodes(text):
    nodes = []
    buffer = ""
    index = 0

    def flush():
        nonlocal buffer
        if buffer:
            nodes.append(_math_run(buffer))
            buffer = ""

    while index < len(text):
        character = text[index]
        if character == "\\":
            flush()
            name, index = _math_command(text, index)
            if name == "frac":
                numerator, index = _math_required_group(text, index)
                denominator, index = _math_required_group(text, index)
                nodes.append('<m:f><m:num>%s</m:num><m:den>%s</m:den></m:f>' % (
                    "".join(_math_nodes(numerator)), "".join(_math_nodes(denominator))))
            elif name == "sqrt":
                radicand, index = _math_required_group(text, index)
                nodes.append('<m:rad><m:radPr><m:degHide m:val="1"/></m:radPr>'
                             '<m:deg/><m:e>%s</m:e></m:rad>' % "".join(_math_nodes(radicand)))
            else:
                nodes.append(_math_run(MATH_SYMBOLS.get(name, name)))
        elif character in "^_":
            flush()
            if not nodes:
                raise ValueError("в формуле скрипт без основания: %s" % text)
            base = nodes.pop()
            index += 1
            script, index = _math_atom(text, index)
            if index < len(text) and text[index] in "^_" and text[index] != character:
                other = text[index]
                index += 1
                second, index = _math_atom(text, index)
                subscript, superscript = (second, script) if character == "^" else (script, second)
                nodes.append('<m:sSubSup><m:e>%s</m:e><m:sub>%s</m:sub><m:sup>%s</m:sup></m:sSubSup>' %
                             (base, subscript, superscript))
            elif character == "^":
                nodes.append('<m:sSup><m:e>%s</m:e><m:sup>%s</m:sup></m:sSup>' % (base, script))
            else:
                nodes.append('<m:sSub><m:e>%s</m:e><m:sub>%s</m:sub></m:sSub>' % (base, script))
        elif character == "{":
            flush()
            group, index = _math_group(text, index)
            nodes.append("".join(_math_nodes(group)))
        else:
            buffer += character
            index += 1
    flush()
    return nodes


def formula_xml(value, number=None):
    """Build a centred OMML formula line with an optional right-aligned number."""
    if not isinstance(value, str) or not value.strip():
        raise ValueError("formula должна быть непустой строкой")
    nodes = _math_nodes(value.strip())
    if not nodes:
        raise ValueError("formula не содержит выражения")
    trailing = ""
    if number is not None:
        trailing = '<w:r><w:tab/></w:r><w:r><w:t>(%d)</w:t></w:r>' % number
    return ('<w:p><w:pPr><w:tabs><w:tab w:val="center" w:pos="4677"/>'
            '<w:tab w:val="right" w:pos="9355"/></w:tabs>'
            '<w:spacing w:before="120" w:after="120" w:line="360" w:lineRule="auto"/></w:pPr>'
            '<w:r><w:tab/></w:r><m:oMath>%s</m:oMath>%s</w:p>'
            % ("".join(nodes), trailing))


FIGURE_CAPTION = re.compile(r"^\s*(рисунок|рис\.)\s*\d+", re.IGNORECASE)
TABLE_CAPTION = re.compile(r"^\s*таблица\s*\d+", re.IGNORECASE)


def numbered_caption(text, label, number, pattern):
    """Prefix a caption with its number unless the text is already numbered."""
    value = str(text).strip()
    if not value or pattern.match(value):
        return value
    return "%s %d — %s" % (label, number, value)


def list_block(items, numbered=False):
    """Render a ul/ol list as paragraphs with a hanging indent."""
    if not isinstance(items, list) or not items:
        raise ValueError("список ul/ol должен быть непустым списком строк")
    out = []
    for index, value in enumerate(items, 1):
        if not isinstance(value, str) or not value.strip():
            raise ValueError("элементы списка ul/ol должны быть непустыми строками")
        marker = ("%d." % index) if numbered else "–"
        out.append(para(run("%s %s" % (marker, value.strip()), sz=28), jc="both",
                        ind=(709, 0), hanging=360,
                        spacing_before=0, spacing_after=0, line=360))
    return "".join(out)


def hyperlink_xml(url, text, rid):
    """Paragraph with an external hyperlink; the relationship is added in build()."""
    label = text if isinstance(text, str) and text.strip() else url
    return ('<w:p><w:pPr><w:spacing w:before="0" w:after="0" w:line="360" w:lineRule="auto"/>'
            '<w:jc w:val="both"/></w:pPr><w:hyperlink r:id="%s">'
            '<w:r><w:rPr>%s<w:color w:val="0563C1"/><w:u w:val="single"/>'
            '<w:sz w:val="28"/><w:szCs w:val="28"/></w:rPr>'
            '<w:t xml:space="preserve">%s</w:t></w:r></w:hyperlink></w:p>'
            % (rid, TNR, esc(label)))


def build(out, num, theme, content, workdir, ctx=None, title=True, header=None):
    validate_content(content, num, theme, title, workdir)
    def resolve(p):
        return os.path.normpath(os.path.join(workdir, p))
    # Второй проход: номера блоков и ключи уже посчитаны preflight'ом, ссылки
    # {F:…}/{T:…}/{E:…} разворачиваются из той же карты, что и подписи.
    numbers = numbering(content)

    def cite(text):
        return references(text, numbers.keys)

    paras = []
    if title:
        paras.append(title_page(num, theme, ctx))
        # Шапка отчёта (вторая страница) по ГОСТ: 14 pt, полужирный, по центру
        paras.append(para(run("Лабораторная работа №%d" % num, sz=28, b=True),
                          jc="center", first_line=None, spacing_before=0, spacing_after=120, line=360))
        paras.append(para(run("по теме «%s»" % theme, sz=28, b=True),
                          jc="center", first_line=None, spacing_before=0, spacing_after=240, line=360))
        paras.append(para(run(" ", sz=28), first_line=None, spacing_before=0, spacing_after=0, line=240))
    media, img_rels = {}, []
    link_rels = []
    rid_n = 100
    link_n = 200
    for index, item in enumerate(content):
        number = (numbers.by_index.get(index) or {}).get("number")
        if "h" in item:
            paras.append(heading(cite(item["h"])))
        elif "h2" in item:
            paras.append(heading(cite(item["h2"]), level=2))
        elif "p" in item:
            paras.append(body_para(cite(item["p"])))
        elif "codefile" in item:
            with open(resolve(item["codefile"]), encoding="utf-8") as f:
                paras.append(code_block(f.read(), shaded=bool(item.get("shaded"))))
        elif "code" in item:
            paras.append(code_block(item["code"], shaded=bool(item.get("shaded"))))
        elif "table" in item:
            spec = item["table"]
            caption = spec.get("caption") if isinstance(spec, dict) else None
            if caption:
                table_caption = numbered_caption(cite(caption), "Таблица", number, TABLE_CAPTION)
                paras.append(para(run(table_caption, sz=24), jc="left", first_line=None,
                                  spacing_before=120, spacing_after=60, line=240, keep_next=True))
            paras.append(table_xml(spec, resolve=cite))
        elif "ul" in item:
            paras.append(list_block([cite(entry) for entry in item["ul"]]))
        elif "ol" in item:
            paras.append(list_block([cite(entry) for entry in item["ol"]], numbered=True))
        elif "link" in item:
            url = item["link"]
            if not isinstance(url, str) or not url.strip():
                raise ValueError("link должен быть непустой строкой")
            rid = "rIdLink%d" % link_n
            link_n += 1
            link_rels.append(
                '<Relationship Id="%s" Type="http://schemas.openxmlformats.org'
                '/officeDocument/2006/relationships/hyperlink" Target="%s" '
                'TargetMode="External"/>' % (rid, esc(url.strip()))
            )
            paras.append(hyperlink_xml(url.strip(), item.get("text"), rid))
        elif "formula" in item:
            value = item["formula"]
            source = value.get("tex") if isinstance(value, dict) else value
            paras.append(formula_xml(source, number))
        elif "img" in item:
            rid = "rIdImg%d" % rid_n
            drawing, data = image_xml(resolve(item["img"]), rid, rid_n,
                                      item.get("width_cm"))
            paras.append(para(drawing, jc="center", first_line=None, keep_next=True,
                              spacing_before=120, spacing_after=60, line=240))
            if item.get("caption"):
                figure_caption = numbered_caption(cite(item["caption"]), "Рисунок", number,
                                                  FIGURE_CAPTION)
                paras.append(para(run(figure_caption, sz=24), jc="center", first_line=None,
                                  spacing_before=60, spacing_after=120, line=240))
            media["word/media/image%d.png" % rid_n] = data
            img_rels.append('<Relationship Id="%s" Type="http://schemas.openxmlformats.org'
                            '/officeDocument/2006/relationships/image" '
                            'Target="media/image%d.png"/>' % (rid, rid_n))
            rid_n += 1
        elif item.get("pb"):
            paras.append('<w:p>%s</w:p>' % run("", br_type="page"))
    sect = SECT_PR if title else SECT_PR_PLAIN
    header_rel = ""
    if header:
        sect = sect.replace('<w:footerReference',
                            '<w:headerReference w:type="default" r:id="rIdHdr"/>'
                            '<w:footerReference', 1)
        header_rel = ('<Relationship Id="rIdHdr" Type="http://schemas.openxmlformats.org'
                      '/officeDocument/2006/relationships/header" Target="header1.xml"/>')
    document = ('<?xml version="1.0" encoding="UTF-8" standalone="yes"?>\n'
                '<w:document xmlns:w="%s" xmlns:r="%s" xmlns:m="%s">'
                '<w:body>%s%s</w:body></w:document>'
                % (W, R, MATH_NAMESPACE, "".join(paras), sect))
    ct = CONTENT_TYPES
    if header:
        ct = ct.replace("</Types>", HEADER_OVERRIDE + "\n</Types>")
    with zipfile.ZipFile(out, "w", zipfile.ZIP_DEFLATED) as z:
        z.writestr("[Content_Types].xml", ct)
        z.writestr("_rels/.rels", RELS)
        z.writestr("word/document.xml", document)
        z.writestr("word/_rels/document.xml.rels",
                   DOC_RELS % "".join(img_rels + link_rels + [header_rel]))
        z.writestr("word/styles.xml", STYLES % {"w": W, "tnr": TNR})
        z.writestr("word/settings.xml", SETTINGS)
        z.writestr("word/footer1.xml", FOOTER)
        if header:
            z.writestr("word/header1.xml", header_part(header))
        for name, data in media.items():
            z.writestr(name, data)
    print("OK %s (%d байт, рисунков: %d)" % (out, os.path.getsize(out), len(media)))

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--out")
    ap.add_argument("--num", type=int)
    ap.add_argument("--theme")
    ap.add_argument("--content", required=True, help="JSON-файл содержимого")
    ap.add_argument("--context", default="_context.json",
                    help="JSON-файл данных титульного листа (по умолчанию _context.json)")
    ap.add_argument("--no-title", action="store_true",
                    help="без титульного листа и шапки (служебные документы)")
    ap.add_argument("--header", default=None,
                    help="текст верхнего колонтитула на каждом листе (полужирный курсив)")
    ap.add_argument("--validate", action="store_true",
                    help="только preflight content.json: перечислить все проблемы и выйти")
    a = ap.parse_args()
    with open(a.content, encoding="utf-8-sig") as f:
        content = json.load(f)
    if a.validate:
        problems = content_problems(content, os.path.dirname(os.path.abspath(a.content)),
                                    a.num, a.theme, title=not a.no_title)
        if problems:
            print("CONTENT PROBLEMS: %d" % len(problems))
            for problem in problems:
                print("  - %s" % problem)
            raise SystemExit("content.json не прошёл preflight: %d проблем(ы)" % len(problems))
        print("CONTENT OK (%d блоков)" % len(content))
        return
    missing = [name for name, value in (("--out", a.out), ("--num", a.num), ("--theme", a.theme))
               if value is None]
    if missing:
        raise SystemExit("для сборки обязательны: %s" % ", ".join(missing))
    ctx = None if a.no_title else load_context(a.context)
    workdir = os.path.dirname(os.path.abspath(a.content))
    build(a.out, a.num, a.theme, content, workdir, ctx, title=not a.no_title,
          header=a.header)

if __name__ == "__main__":
    main()
