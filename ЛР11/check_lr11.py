"""Смысловая проверка проекта ЛР11: меню, разметка и отчёт должны совпадать.

Гейт проверяет форму отчёта, но не смысл. Этот скрипт сверяет четыре источника:
1) res/menu/popup_menu_image.xml — шесть пунктов двух групп, свойства пунктов
   (значок, подменю, недоступность, переключатель) и их заголовки;
2) res/menu/popup_menu_colors.xml и res/menu/popup_menu_size.xml — пункты меню
   цвета со значками и iconTint, а также меню размера шрифта с группой
   checkableBehavior="single";
3) разметку и MainActivity.kt — что три компонента-якоря существуют в обеих
   разметках, что создаются три PopupMenu, что вызывается setForceShowIcon и
   что размеры шрифта в коде совпадают с пунктами меню;
4) content.json — что таблицы 1–3 отчёта описывают ровно те пункты и значения,
   которые есть в XML и в коде.

Запуск из корня проекта: py ЛР11/check_lr11.py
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
MENU_IMAGE = APP / "res" / "menu" / "popup_menu_image.xml"
MENU_COLORS = APP / "res" / "menu" / "popup_menu_colors.xml"
MENU_SIZE = APP / "res" / "menu" / "popup_menu_size.xml"
STRINGS_XML = APP / "res" / "values" / "strings.xml"
LAYOUT_XML = APP / "res" / "layout" / "activity_main.xml"
LAYOUT_LAND_XML = APP / "res" / "layout-land" / "activity_main.xml"
ACTIVITY_KT = (APP / "java" / "ru" / "tulsu" / "mobileprogramming" / "popupmenu"
               / "MainActivity.kt")

problems = []


def fail(message):
    problems.append(message)


def read_strings():
    root = ET.parse(STRINGS_XML).getroot()
    return {node.get("name"): (node.text or "") for node in root.findall("string")}


def attr(node, name):
    return node.get(ANDROID + name)


def ref_name(value):
    """'@+id/menu1' -> 'menu1', '@string/popup_item_1' -> 'popup_item_1'."""
    if not value:
        return ""
    return value.rsplit("/", 1)[-1]


def read_image_menu(strings):
    root = ET.parse(MENU_IMAGE).getroot()
    items = []
    for group in root.findall("group"):
        group_id = ref_name(attr(group, "id"))
        for item in group.findall("item"):
            entry = {
                "id": ref_name(attr(item, "id")),
                "title": ref_name(attr(item, "title")),
                "group": group_id,
                "icon": attr(item, "icon") or "",
                "checkable": attr(item, "checkable") == "true",
                "checked": attr(item, "checked") == "true",
                "enabled": attr(item, "enabled") != "false",
                "submenu": item.find("menu") is not None,
            }
            if attr(item, "title", ) and not attr(item, "title").startswith("@string/"):
                fail("пункт %s: заголовок должен ссылаться на @string" % entry["id"])
                continue
            entry["text"] = strings.get(entry["title"], "")
            if not entry["text"]:
                fail("пункт %s ссылается на несуществующую строку %s"
                     % (entry["id"], entry["title"]))
            items.append(entry)
            submenu = item.find("menu")
            if submenu is not None:
                for sub_item in submenu.findall("item"):
                    sub = {
                        "id": ref_name(attr(sub_item, "id")),
                        "title": ref_name(attr(sub_item, "title")),
                        "group": "—",
                        "icon": "",
                        "checkable": False,
                        "checked": False,
                        "enabled": True,
                        "submenu": False,
                        "text": strings.get(ref_name(attr(sub_item, "title")), ""),
                    }
                    items.append(sub)
    return items


def check_image_menu(items):
    expected = [
        ("menu1", "menugroup1", True, True, False),
        ("menu2", "menugroup1", False, True, False),
        ("menu3", "menugroup1", False, True, False),
        ("submenu", "—", False, True, False),
        ("menu4", "menugroup2", True, True, True),
        ("menu5", "menugroup2", False, False, False),
        ("menu6", "menugroup2", False, True, False),
    ]
    if len(items) != len(expected):
        fail("в первом меню %d пунктов, ожидалось %d" % (len(items), len(expected)))
        return
    for item, (item_id, group, icon, enabled, checkable) in zip(items, expected):
        if item["id"] != item_id or item["group"] != group:
            fail("пункт %r в группе %r, ожидался %r в группе %r"
                 % (item["id"], item["group"], item_id, group))
            continue
        if bool(item["icon"]) != icon:
            fail("пункт %s: значок %s" % (item_id, "есть" if icon else "не нужен"))
        if item["enabled"] != enabled:
            fail("пункт %s: enabled должен быть %s" % (item_id, enabled))
        if item["checkable"] and not item["checked"]:
            fail("пункт %s объявлен переключателем, но не отмечен" % item_id)
        if item["checkable"] != checkable:
            fail("пункт %s: checkable должен быть %s" % (item_id, checkable))
        if item["submenu"] != (item_id == "menu3"):
            fail("пункт %s: подменю объявлено не там, где нужно" % item_id)
    print("MENU 1: %d пунктов, свойства совпадают" % len(items))


def read_colors_menu(strings):
    root = ET.parse(MENU_COLORS).getroot()
    result = []
    for item in root.findall("item"):
        tint = attr(item, "iconTint") or ""
        if not tint.startswith("#"):
            fail("пункт %s: iconTint должен быть цветом вида #RRGGBB" % ref_name(attr(item, "id")))
        if attr(item, "iconTintMode") != "src_in":
            fail("пункт %s: iconTintMode должен быть src_in" % ref_name(attr(item, "id")))
        icon = attr(item, "icon") or ""
        if not icon.startswith("@android:drawable/"):
            fail("пункт %s: значок должен браться из системных @android:drawable"
                 % ref_name(attr(item, "id")))
        result.append({
            "id": ref_name(attr(item, "id")),
            "text": strings.get(ref_name(attr(item, "title")), ""),
            "icon": icon.replace("@android:drawable/", ""),
            "tint": tint,
        })
    return result


def check_colors_menu(items):
    expected = [
        ("red", "presence_video_busy", "#F44336"),
        ("yellow", "presence_video_away", "#FFB300"),
        ("green", "presence_video_online", "#4CAF50"),
    ]
    if len(items) != len(expected):
        fail("во втором меню %d пунктов, ожидалось %d" % (len(items), len(expected)))
        return
    for item, (item_id, icon, tint) in zip(items, expected):
        if (item["id"], item["icon"], item["tint"]) != (item_id, icon, tint):
            fail("второе меню: пункт %r со значком %s и цветом %s, ожидалось %r/%s/%s"
                 % (item["id"], item["icon"], item["tint"], item_id, icon, tint))
        if not item["text"]:
            fail("второе меню: у пункта %s нет заголовка из strings.xml" % item_id)
    print("MENU 2: %d пункта со значками и iconTint" % len(items))


def read_size_menu():
    root = ET.parse(MENU_SIZE).getroot()
    groups = root.findall("group")
    if len(groups) != 1:
        fail("в третьем меню %d групп, ожидалась одна" % len(groups))
        return [], ""
    behavior = attr(groups[0], "checkableBehavior") or ""
    if behavior != "single":
        fail("третье меню: checkableBehavior должен быть single, а не %r" % behavior)
    ids = [ref_name(attr(item, "id")) for item in groups[0].findall("item")]
    return ids, behavior


def read_code_sizes():
    text = ACTIVITY_KT.read_text(encoding="utf-8")
    return [(int(sp), item_id) for sp, item_id in
            re.findall(r"(\d+),\s*R\.id\.(size_\w+)", text)]


def check_size_menu(ids, code_sizes):
    expected_ids = [item_id for _, item_id in code_sizes]
    if not expected_ids:
        fail("в MainActivity.kt не найдено перечисление размеров шрифта")
        return
    if ids != expected_ids:
        fail("пункты третьего меню %s не совпадают с перечислением TextSize %s"
             % (ids, expected_ids))
    spacing = [sp for sp, _ in code_sizes]
    if spacing != sorted(spacing) or len(set(spacing)) != len(spacing):
        fail("размеры шрифта в коде должны возрастать: %s" % spacing)
    print("MENU 3: %d пункта, размеры %s sp, поведение single" % (len(ids), spacing))


def split_methods(text):
    """Методы вида private fun showXxxMenu(anchor: View) -> тело метода."""
    marks = list(re.finditer(r"private fun (\w+)\(anchor: View\)", text))
    result = {}
    for index, mark in enumerate(marks):
        end = marks[index + 1].start() if index + 1 < len(marks) else len(text)
        result[mark.group(1)] = text[mark.start():end]
    return result


def check_activity(items_by_id, colors, size_ids):
    raw = ACTIVITY_KT.read_text(encoding="utf-8")
    # Комментарии не считаем: в пояснении к классу слово PopupMenu встречается
    # в тексте, и по нему нельзя судить, сколько меню создано в коде.
    text = "\n".join(line for line in raw.splitlines()
                     if not line.lstrip().startswith(("//", "*", "/*")))

    methods = split_methods(text)
    expected = {
        "imageView": ("showImageMenu", "popup_menu_image"),
        "button": ("showColorMenu", "popup_menu_colors"),
        "textView": ("showSizeMenu", "popup_menu_size"),
    }
    for widget, (method, menu) in expected.items():
        listener = re.search(
            r"%s\.setOnClickListener\s*\{\s*anchor\s*->\s*(\w+)\s*\(\s*anchor\s*\)"
            % widget, text)
        if not listener:
            fail("у компонента %s нет обработчика нажатия, открывающего меню" % widget)
            continue
        called = listener.group(1)
        if called != method:
            fail("%s открывает %s, а ожидалось %s" % (widget, called, method))
        body = methods.get(called, "")
        if "R.menu." + menu not in body:
            fail("%s наполняется не из res/menu/%s.xml" % (called, menu))
        if "PopupMenu(this, anchor)" not in body:
            fail("%s не создаёт PopupMenu с якорем-компонентом" % called)
    print("ANCHORS: imageView -> showImageMenu, button -> showColorMenu, "
          "textView -> showSizeMenu")

    if text.count("PopupMenu(this, anchor)") != 3:
        fail("в MainActivity.kt должно быть ровно три конструктора PopupMenu")
    if text.count("setOnMenuItemClickListener") != 3:
        fail("обработчик выбора назначен не всем трём меню")
    if "setForceShowIcon(true)" not in methods.get("showColorMenu", ""):
        fail("setForceShowIcon(true) не вызывается перед показом меню цвета")

    for name in ("imageView", "button", "textView"):
        if "@+id/%s" % name not in LAYOUT_XML.read_text(encoding="utf-8"):
            fail("в res/layout/activity_main.xml нет компонента %s" % name)
        if name not in LAYOUT_LAND_XML.read_text(encoding="utf-8"):
            fail("в res/layout-land/activity_main.xml нет компонента %s" % name)

    # Пункт 3 открывает подменю, пункт 5 недоступен: веток обработки у них нет
    # намеренно, обрабатывается только пункт самого подменю.
    for item in items_by_id:
        if item in ("menu3", "menu5"):
            continue
        if item not in text:
            fail("MainActivity.kt не обрабатывает пункт %s" % item)
    for color in colors:
        if color not in text:
            fail("MainActivity.kt не обрабатывает пункт цвета %s" % color)
    for size in size_ids:
        if size not in text:
            fail("MainActivity.kt не использует пункт размера %s" % size)


def content_tables():
    content = json.loads((LAB / "content.json").read_text(encoding="utf-8"))
    tables = [block["table"] for block in content if isinstance(block, dict) and "table" in block]
    return content, tables


def cell(value):
    return str(value).strip()


def check_tables(items, colors, code_sizes, tables):
    if len(tables) < 3:
        fail("в content.json меньше трёх таблиц: нечего сверять")
        return

    rows = [[cell(c) for c in row] for row in tables[0]["rows"][1:]]
    if len(rows) != len(items):
        fail("таблица 1 описывает %d пунктов, а в меню их %d" % (len(rows), len(items)))
    for row, item in zip(rows, items):
        if row[0] != item["id"] or row[1] != item["text"]:
            fail("таблица 1: строка %r не совпадает с меню %r/%r"
                 % (row[:2], item["id"], item["text"]))
        if row[2] != item["group"]:
            fail("таблица 1: у пункта %s указана группа %r, а в меню %r"
                 % (item["id"], row[2], item["group"]))
        if (item["checkable"] and "checkable" not in row[3]):
            fail("таблица 1: у пункта %s не указан переключатель" % item["id"])
        if (not item["enabled"] and "enabled" not in row[3]):
            fail("таблица 1: у пункта %s не указана недоступность" % item["id"])
        if (item["submenu"] and "подменю" not in row[3].lower()):
            fail("таблица 1: у пункта %s не указано подменю" % item["id"])
    print("TABLE 1: %d строк" % len(rows))

    rows = [[cell(c) for c in row] for row in tables[1]["rows"][1:]]
    if len(rows) != len(colors):
        fail("таблица 2 описывает %d пунктов, а во втором меню их %d"
             % (len(rows), len(colors)))
    for row, color in zip(rows, colors):
        if row[0] != color["id"] or row[1] != color["text"]:
            fail("таблица 2: строка %r не совпадает с меню %r" % (row[:2], color["id"]))
        if row[2] != color["icon"]:
            fail("таблица 2: у пункта %s значок %r, а в меню @android:drawable/%r"
                 % (color["id"], row[2], color["icon"]))
        if row[3] != color["tint"]:
            fail("таблица 2: у пункта %s цвет %r, а в меню %r"
                 % (color["id"], row[3], color["tint"]))
    print("TABLE 2: %d строк" % len(rows))

    rows = [[cell(c) for c in row] for row in tables[2]["rows"][1:]]
    described = [(int(row[2]), row[0]) for row in rows]
    if described != [(sp, item_id) for sp, item_id in code_sizes]:
        fail("таблица 3: размеры %s не совпадают с перечислением TextSize %s"
             % (described, code_sizes))
    print("TABLE 3: %d строк" % len(rows))


def check_report_mentions(strings, content):
    text = " ".join(block["p"] for block in content
                    if isinstance(block, dict) and "p" in block)
    for name in ("popup_submenu_clicked", "color_green_selected", "size_changed"):
        # Из строки шаблона берём часть до подстановки: в отчёт попадает уже
        # подставленное значение, а не сам шаблон с %1$s.
        needle = strings[name].split("%")[0].strip()
        if needle not in text:
            fail("в отчёте не упомянут текст %s (%r)" % (name, needle))
    for image in re.findall(r'"img":\s*"([^"]+)"', json.dumps(content, ensure_ascii=False)):
        if not (LAB / image).exists():
            fail("рисунок %s объявлен в content.json, но файла нет" % image)


def main():
    strings = read_strings()
    items = read_image_menu(strings)
    check_image_menu(items)

    colors = read_colors_menu(strings)
    check_colors_menu(colors)

    size_ids, _ = read_size_menu()
    code_sizes = read_code_sizes()
    check_size_menu(size_ids, code_sizes)

    check_activity([item["id"] for item in items], [c["id"] for c in colors], size_ids)

    content, tables = content_tables()
    check_tables(items, colors, code_sizes, tables)
    check_report_mentions(strings, content)

    if problems:
        for problem in problems:
            print("FAIL " + problem)
        print("CHECK FAILED: %d расхождений" % len(problems))
        return 1
    print("CHECK OK: меню, разметка, код и таблицы отчёта совпадают")
    return 0


if __name__ == "__main__":
    sys.exit(main())
