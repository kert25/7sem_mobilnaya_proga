"""Смысловая проверка проекта ЛР10: меню, ресурсы и отчёт должны совпадать.

Гейт проверяет форму отчёта, но не смысл. Этот скрипт сверяет три источника:
1) res/menu/menu_main.xml — фактические пункты меню (идентификатор, заголовок,
   группа, orderInCategory, showAsAction);
2) ресурсы и код — что все @string/R.string, R.color и R.id из меню, разметки и
   MainActivity.kt действительно объявлены, а размеры шрифта в коде совпадают
   со значениями перечисления TextSize;
3) content.json — что таблица 1 отчёта описывает ровно те пункты, которые есть
   в файле меню, в том порядке, в котором они выводятся на экране, и что
   таблица 2 приводит фактические цвета из colors.xml.

Запуск из корня проекта: py ЛР10/check_lr10.py
Код возврата 0 — всё сошлось, 1 — есть расхождения (они печатаются).
"""
import json
import re
import sys
import xml.etree.ElementTree as ET
from pathlib import Path

ANDROID = "{http://schemas.android.com/apk/res/android}"
LAB = Path(__file__).resolve().parent
APP = LAB / "app" / "src" / "main"
MENU_XML = APP / "res" / "menu" / "menu_main.xml"
LAYOUT_XML = APP / "res" / "layout" / "activity_main.xml"
STRINGS_XML = APP / "res" / "values" / "strings.xml"
COLORS_XML = APP / "res" / "values" / "colors.xml"
ACTIVITY_KT = APP / "java" / "ru" / "tulsu" / "mobileprogramming" / "menudemo" / "MainActivity.kt"

GROUP_TITLES = {
    "group_theme": "фон экрана",
    "group_size": "размер текста",
}

problems = []


def fail(message):
    problems.append(message)


def read_strings():
    root = ET.parse(STRINGS_XML).getroot()
    return {node.get("name"): (node.text or "") for node in root.findall("string")}


def read_colors():
    root = ET.parse(COLORS_XML).getroot()
    return {node.get("name"): (node.text or "").strip() for node in root.findall("color")}


def read_menu():
    root = ET.parse(MENU_XML).getroot()
    items = []
    for group in root.findall("group"):
        group_id = group.get(ANDROID + "id", "").replace("@+id/", "")
        for item in group.findall("item"):
            items.append((item, group_id))
    for item in root.findall("item"):
        items.append((item, None))

    result = []
    for item, group_id in items:
        raw_id = item.get(ANDROID + "id", "").replace("@+id/", "")
        raw_title = item.get(ANDROID + "title", "")
        raw_order = item.get(ANDROID + "orderInCategory", "")
        raw_action = item.get(ANDROID + "showAsAction", "")
        if not raw_title.startswith("@string/"):
            fail("пункт %s: заголовок должен ссылаться на @string, а не %r" % (raw_id, raw_title))
            continue
        if not raw_order.isdigit():
            fail("пункт %s: orderInCategory должен быть числом, а не %r" % (raw_id, raw_order))
            continue
        result.append({
            "id": raw_id,
            "string": raw_title[len("@string/"):],
            "order": int(raw_order),
            "showAsAction": raw_action,
            "group": GROUP_TITLES.get(group_id, "—") if group_id else "—",
        })
    return result


def check_order(items):
    orders = [item["order"] for item in items]
    if len(orders) != len(set(orders)):
        fail("orderInCategory повторяется: %s" % orders)
    shown = [item["order"] for item in sorted(items, key=lambda entry: entry["order"])]
    if shown != sorted(orders):
        fail("порядок пунктов на экране не совпадает с сортировкой по orderInCategory")
    print("ORDER %s -> %s" % (orders, shown))


def check_resources(items, strings, colors):
    for item in items:
        if item["string"] not in strings:
            fail("пункт %s ссылается на несуществующую строку %s" % (item["id"], item["string"]))
    for name in re.findall(r"R\.string\.(\w+)", ACTIVITY_KT.read_text(encoding="utf-8")):
        if name not in strings:
            fail("MainActivity.kt использует R.string.%s, которой нет в strings.xml" % name)
    for name in re.findall(r"R\.color\.(\w+)", ACTIVITY_KT.read_text(encoding="utf-8")):
        if name not in colors:
            fail("MainActivity.kt использует R.color.%s, которой нет в colors.xml" % name)

    declared_ids = set()
    for path in (MENU_XML, LAYOUT_XML):
        text = path.read_text(encoding="utf-8")
        declared_ids.update(re.findall(r'@\+id/(\w+)', text))
    for name in re.findall(r"R\.id\.(\w+)", ACTIVITY_KT.read_text(encoding="utf-8")):
        if name not in declared_ids:
            fail("MainActivity.kt использует R.id.%s, которого нет ни в меню, ни в разметке" % name)
    for required in ("rootLayout", "title", "stateLabel", "sampleText", "hint"):
        if required not in declared_ids:
            fail("в разметке нет обязательного идентификатора %s" % required)


def check_font_sizes(tables):
    sizes = sorted(int(value) for value in
                   re.findall(r"(\d+), R\.string\.size_", ACTIVITY_KT.read_text(encoding="utf-8")))
    rows = tables[0]["rows"][1:]
    described = []
    for row in rows:
        if str(row[1]) != "размер текста":
            continue
        found = re.findall(r"(\d+) sp", str(row[4]))
        described.append(int(found[0]) if found else None)
    described = sorted(value for value in described if value is not None)
    if described != sizes:
        fail("размеры шрифта в перечислении TextSize %s не совпадают с таблицей 1 %s"
             % (sizes, described))
    print("SIZES %s -> %s" % (sizes, described))


def content_tables():
    content = json.loads((LAB / "content.json").read_text(encoding="utf-8"))
    tables = [block["table"] for block in content if isinstance(block, dict) and "table" in block]
    return content, tables


def check_report(items, strings, colors, tables):
    menu_table, color_table = tables[0], tables[1]
    rows = [[str(cell) if not isinstance(cell, dict) else str(cell.get("text", "")) for cell in row]
            for row in menu_table["rows"][1:]]
    if len(rows) != len(items):
        fail("таблица 1 описывает %d пунктов, а в меню их %d" % (len(rows), len(items)))
    for row, item in zip(rows, sorted(items, key=lambda entry: entry["order"])):
        expected = (strings[item["string"]], item["group"], str(item["order"]), item["showAsAction"])
        if tuple(row[:4]) != expected:
            fail("таблица 1: строка %s не совпадает с меню %s" % (row[:4], expected))
    print("TABLE 1 rows: %d" % len(rows))

    rows = [[str(cell) for cell in row] for row in color_table["rows"][1:]]
    palette = {
        "Светлый": ("bg_light", "ink_light", "muted_light"),
        "Тёмный": ("bg_dark", "ink_dark", "muted_dark"),
        "Синий": ("bg_blue", "ink_blue", "muted_blue"),
    }
    for row in rows:
        if row[0] not in palette:
            fail("таблица 2: неизвестный набор %r" % row[0])
            continue
        expected = tuple(colors[name] for name in palette[row[0]])
        if tuple(row[1:4]) != expected:
            fail("таблица 2: набор %s приведён как %s, а в colors.xml %s" % (row[0], row[1:4], expected))
    print("TABLE 2 rows: %d" % len(rows))


def check_report_mentions(strings, content):
    report_text = " ".join(block["p"] for block in content if isinstance(block, dict) and "p" in block)
    for name in ("reset_toast", "about_toast"):
        if strings[name] not in report_text:
            fail("сообщение %s (%r) не упомянуто в отчёте" % (name, strings[name]))
    for menu_title in ("Светлый фон", "Тёмный фон", "Синий фон"):
        if strings.get(menu_title) is None and menu_title not in report_text:
            fail("название пункта %r не упомянуто в отчёте" % menu_title)


def main():
    strings = read_strings()
    colors = read_colors()
    items = read_menu()
    check_order(items)
    check_resources(items, strings, colors)
    content, tables = content_tables()
    if len(tables) < 2:
        fail("в content.json меньше двух таблиц: нечего сверять")
    else:
        check_font_sizes(tables)
        check_report(items, strings, colors, tables)
    check_report_mentions(strings, content)

    if problems:
        for problem in problems:
            print("FAIL " + problem)
        print("CHECK FAILED: %d расхождений" % len(problems))
        return 1
    print("CHECK OK: меню (%d пунктов), ресурсы, размеры и таблицы отчёта совпадают" % len(items))
    return 0


if __name__ == "__main__":
    sys.exit(main())
