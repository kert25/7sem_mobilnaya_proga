"""Смысловая проверка проекта ЛР12: анимации, разметка, код и отчёт совпадают.

Гейт проверяет форму отчёта, но не смысл. Этот скрипт сверяет четыре источника:
1) res/anim/*.xml — что пять анимаций описывают именно те движения, о которых
   говорит отчёт: длительность 10 000 мс, сохранение последнего кадра и
   конкретные значения смещений, масштаба и углов поворота;
2) res/layout/activity_main.xml — что в сцене есть все пять анимируемых
   компонентов и что каждый ссылается на существующий drawable;
3) MainActivity.kt — что загружены ровно пять анимаций, что они запущены у
   компонентов и что слушатель окончания назначен до запуска;
4) content.json — что таблицы отчёта перечисляют те же файлы и те же числа,
   которые есть в XML и в разметке.

Запуск из корня проекта: py ЛР12/check_lr12.py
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
ANIM = APP / "res" / "anim"
DRAWABLE = APP / "res" / "drawable"
STRINGS_XML = APP / "res" / "values" / "strings.xml"
LAYOUT_XML = APP / "res" / "layout" / "activity_main.xml"
ACTIVITY_KT = (APP / "java" / "ru" / "tulsu" / "mobileprogramming" / "animation"
               / "MainActivity.kt")

# id компонента -> drawable, на который он должен ссылаться
SCENE_VIEWS = {
    "sky": "sky",
    "sun": "sun",
    "cloud": "cloud",
    "bird": "bird",
    "grass": "grass",
    "clock": "clock",
    "hourHand": "hour_hand",
}

problems = []


def fail(message):
    problems.append(message)


def attr(node, name):
    return node.get(ANDROID + name)


def attr_float(node, name):
    value = attr(node, name)
    if value is None:
        return None
    # '52%p' -> 52.0, '-38%p' -> -38.0: проценты и суффикс p отбрасываются,
    # важно только само число.
    return float(value.rstrip("%p"))


def attr_int(node, name):
    value = attr(node, name)
    if value is None:
        return None
    return int(value)


def attr_bool(node, name):
    return attr(node, name) == "true"


def ref_name(value):
    """'@drawable/sun' -> 'sun', '@+id/sun' -> 'sun'."""
    if not value:
        return ""
    return value.rsplit("/", 1)[-1]


def close(actual, expected, tolerance=1e-6):
    # expected = None означает «эту ось сверять не надо».
    if expected is None:
        return True
    return actual is not None and abs(actual - expected) <= tolerance


def read_strings():
    root = ET.parse(STRINGS_XML).getroot()
    return {node.get("name"): (node.text or "") for node in root.findall("string")}


def check_sun_rise():
    path = ANIM / "sun_rise.xml"
    if not path.exists():
        fail("нет файла анимации sun_rise.xml")
        return None
    root = ET.parse(path).getroot()
    if root.tag != "set":
        fail("sun_rise.xml: корневой элемент %r, ожидался set" % root.tag)
        return None
    for name in ("fillAfter", "fillEnabled"):
        if not attr_bool(root, name):
            fail("sun_rise.xml: у набора не выставлен %s" % name)
    if attr_int(root, "duration") != 10000:
        fail("sun_rise.xml: длительность набора %r, ожидалось 10000"
             % attr(root, "duration"))

    tags = [child.tag for child in root]
    for expected in ("scale", "translate", "alpha"):
        if expected not in tags:
            fail("sun_rise.xml: в наборе нет блока %s" % expected)
    if len(tags) != 3:
        fail("sun_rise.xml: в наборе %d блоков, ожидалось три" % len(tags))
    if "scale" in tags and "translate" in tags and tags.index("scale") > tags.index("translate"):
        fail("sun_rise.xml: translate стоит раньше scale — перемещение "
             "будет отмасштабировано и солнце уйдёт за верхний край")

    params = {}
    for child in root:
        # Без fillAfter у дочерней анимации набор вернёт её начальное
        # значение, и солнце после завершения снова станет прозрачным.
        for name in ("fillAfter", "fillEnabled"):
            if not attr_bool(child, name):
                fail("sun_rise.xml: у блока %s не выставлен %s" % (child.tag, name))
        if attr_int(child, "duration") != 10000:
            fail("sun_rise.xml: у блока %s длительность %r, ожидалось 10000"
                 % (child.tag, attr(child, "duration")))
        if child.tag == "scale":
            params["from_scale"] = attr_float(child, "fromXScale")
            params["to_scale"] = attr_float(child, "toXScale")
            if not close(attr_float(child, "fromXScale"), attr_float(child, "fromYScale")):
                fail("sun_rise.xml: scale меняет X и Y по-разному")
            if attr(child, "pivotX") != "50%" or attr(child, "pivotY") != "50%":
                fail("sun_rise.xml: центр масштабирования не в середине объекта")
        elif child.tag == "translate":
            delta = attr(child, "toYDelta") or ""
            if not delta.endswith("%p"):
                fail("sun_rise.xml: смещение по Y задано в долях объекта (%r), "
                     "ожидались доли родителя с суффиксом p" % delta)
            params["rise"] = float(delta.rstrip("%p"))
            if attr(child, "fromYDelta") not in ("0%p", "0"):
                fail("sun_rise.xml: начальное смещение по Y %r, ожидалось 0"
                     % attr(child, "fromYDelta"))
        elif child.tag == "alpha":
            params["from_alpha"] = attr_float(child, "fromAlpha")
            params["to_alpha"] = attr_float(child, "toAlpha")

    if params.get("from_alpha") != 0.0 or params.get("to_alpha") != 1.0:
        fail("sun_rise.xml: прозрачность идёт %r -> %r, ожидалось 0 -> 1"
             % (params.get("from_alpha"), params.get("to_alpha")))
    if not close(params.get("rise"), -38.0):
        fail("sun_rise.xml: подъём солнца %r %%p, ожидалось -38" % params.get("rise"))
    if not close(params.get("from_scale"), 0.45) or not close(params.get("to_scale"), 1.6):
        fail("sun_rise.xml: масштаб %r -> %r, ожидалось 0,45 -> 1,6"
             % (params.get("from_scale"), params.get("to_scale")))
    print("ANIM sun_rise: set из %s, подъём %s %%p, масштаб %s -> %s"
          % (", ".join(tags), params.get("rise"), params.get("from_scale"),
             params.get("to_scale")))
    return params


def check_translate(name, from_x, to_x, from_y=None, to_y=None):
    path = ANIM / ("%s.xml" % name)
    if not path.exists():
        fail("нет файла анимации %s.xml" % name)
        return
    root = ET.parse(path).getroot()
    if root.tag != "translate":
        fail("%s.xml: корневой элемент %r, ожидался translate" % (name, root.tag))
        return
    if attr_int(root, "duration") != 10000:
        fail("%s.xml: длительность %r, ожидалось 10000" % (name, attr(root, "duration")))
    if not attr_bool(root, "fillAfter"):
        fail("%s.xml: не выставлен fillAfter" % name)
    if "linear" not in (attr(root, "interpolator") or ""):
        fail("%s.xml: интерполятор %r, ожидался линейный" % (name, attr(root, "interpolator")))
    pairs = (
        ("по X", attr_float(root, "fromXDelta"), attr_float(root, "toXDelta"), from_x, to_x),
        ("по Y", attr_float(root, "fromYDelta"), attr_float(root, "toYDelta"), from_y, to_y),
    )
    for axis, start, end, wanted_start, wanted_end in pairs:
        if wanted_start is None and wanted_end is None:
            continue
        if not close(start, wanted_start):
            fail("%s.xml: начальное смещение %s %r, ожидалось %s"
                 % (name, axis, start, wanted_start))
        if not close(end, wanted_end):
            fail("%s.xml: конечное смещение %s %r, ожидалось %s"
                 % (name, axis, end, wanted_end))
    for value, axis in ((attr(root, "fromXDelta"), "X"), (attr(root, "toXDelta"), "X"),
                        (attr(root, "fromYDelta"), "Y"), (attr(root, "toYDelta"), "Y")):
        if value is not None and not value.endswith("%p"):
            fail("%s.xml: смещение по %s задано в долях объекта (%r), "
                 "ожидались доли родителя" % (name, axis, value))
    print("ANIM %s: смещение X %s -> %s, Y %s -> %s"
          % (name, attr(root, "fromXDelta"), attr(root, "toXDelta"),
             attr(root, "fromYDelta"), attr(root, "toYDelta")))


def check_rotate(name, expected_from, expected_to):
    path = ANIM / ("%s.xml" % name)
    if not path.exists():
        fail("нет файла анимации %s.xml" % name)
        return
    root = ET.parse(path).getroot()
    if root.tag != "rotate":
        fail("%s.xml: корневой элемент %r, ожидался rotate" % (name, root.tag))
        return
    if attr_int(root, "duration") != 10000:
        fail("%s.xml: длительность %r, ожидалось 10000" % (name, attr(root, "duration")))
    if not attr_bool(root, "fillAfter"):
        fail("%s.xml: не выставлен fillAfter" % name)
    if attr(root, "pivotX") != "50%" or attr(root, "pivotY") != "50%":
        fail("%s.xml: центр вращения не в середине изображения" % name)
    start = attr_float(root, "fromDegrees")
    end = attr_float(root, "toDegrees")
    if not close(start, expected_from) or not close(end, expected_to):
        fail("%s.xml: поворот %r -> %r, ожидалось %s -> %s"
             % (name, start, end, expected_from, expected_to))
    print("ANIM %s: поворот %s° -> %s°" % (name, start, end))


def check_layout(strings):
    if not LAYOUT_XML.exists():
        fail("нет разметки activity_main.xml")
        return {}
    root = ET.parse(LAYOUT_XML).getroot()
    if root.tag != "FrameLayout":
        fail("activity_main.xml: корень %r, ожидался FrameLayout" % root.tag)
    if not attr_bool(root, "fitsSystemWindows"):
        fail("activity_main.xml: у корня нет fitsSystemWindows — сцена уйдёт "
             "под ActionBar на Android 15")
    found = {}
    for view in root.iter("ImageView"):
        view_id = ref_name(attr(view, "id"))
        if view_id:
            found[view_id] = view
    for view_id, drawable in SCENE_VIEWS.items():
        if view_id not in found:
            fail("activity_main.xml: нет ImageView с id %s" % view_id)
            continue
        src = ref_name(attr(found[view_id], "src"))
        if src != drawable:
            fail("activity_main.xml: у %s src=@drawable/%s, ожидался %s"
                 % (view_id, src, drawable))
        if not (DRAWABLE / ("%s.xml" % drawable)).exists():
            fail("нет файла res/drawable/%s.xml" % drawable)
        if not attr(found[view_id], "contentDescription"):
            fail("activity_main.xml: у %s нет contentDescription" % view_id)
    ids = {ref_name(attr(node, "id")) for node in root.iter() if attr(node, "id")}
    for view_id in ("statusLabel", "replayButton"):
        if view_id not in ids:
            fail("activity_main.xml: нет компонента с id %s" % view_id)
    for value in re.findall(r"@string/([A-Za-z0-9_]+)", LAYOUT_XML.read_text(encoding="utf-8")):
        if value not in strings:
            fail("activity_main.xml: ссылка на несуществующую строку @string/%s" % value)
    print("LAYOUT: %d ImageView, %d ссылок на ресурсы проверено"
          % (len(found), len(SCENE_VIEWS)))


def strip_comments(source):
    """Убирает комментарии Kotlin: иначе слова «startAnimation» и «fillAfter»
    из пояснений к коду считаются вызовами и портят проверки порядка."""
    source = re.sub(r"/\*.*?\*/", "", source, flags=re.S)
    return re.sub(r"//[^\n]*", "", source)


def check_activity():
    if not ACTIVITY_KT.exists():
        fail("нет файла MainActivity.kt")
        return []
    source = strip_comments(ACTIVITY_KT.read_text(encoding="utf-8"))
    names = []
    for name in ("sun_rise", "cloud_drift", "bird_flight", "minute_turn", "hour_turn"):
        if "R.anim.%s" % name not in source:
            fail("MainActivity.kt: не загружается анимация R.anim.%s" % name)
        else:
            names.append(name)
    starts = re.findall(r"(\w+)\.startAnimation\(", source)
    if len(starts) != 5:
        fail("MainActivity.kt: startAnimation вызывается %d раз, ожидалось пять" % len(starts))
    listener = source.find("setAnimationListener")
    first_start = source.find("startAnimation")
    if listener == -1:
        fail("MainActivity.kt: нет обработчика окончания анимации")
    elif first_start != -1 and listener > first_start:
        fail("MainActivity.kt: слушатель назначен после startAnimation и может не сработать")
    if "R.id.replayButton" not in source:
        fail("MainActivity.kt: кнопка повтора не подключена")
    if "onAnimationEnd" not in source:
        fail("MainActivity.kt: не переопределён onAnimationEnd")
    for view in ("sun", "cloud", "bird", "clock", "hourHand", "statusLabel"):
        if "R.id.%s" % view not in source:
            fail("MainActivity.kt: не находится компонент R.id.%s" % view)
    print("ACTIVITY: %d анимаций, запусков %d, слушатель до запуска"
          % (len(names), len(starts)))
    return names


def content_blocks():
    path = LAB / "content.json"
    if not path.exists():
        fail("нет файла content.json")
        return [], {}
    blocks = json.loads(path.read_text(encoding="utf-8"))
    tables = {}
    for block in blocks:
        if isinstance(block, dict) and "table" in block:
            tables[block.get("key") or "table%d" % len(tables)] = block["table"]
    return blocks, tables


def cell(value):
    return str(value).replace("\u2212", "-").replace(",", ".").strip()


def numbers(text):
    return [float(value) for value in re.findall(r"-?\d+(?:\.\d+)?", cell(text))]


def check_drawables_table(tables):
    key = "t_drawables"
    if key not in tables:
        fail("в content.json нет таблицы %s (изображения сцены)" % key)
        return
    rows = tables[key]["rows"][1:]
    if len(rows) != len(SCENE_VIEWS):
        fail("таблица %s: %d строк, а изображений сцены %d"
             % (key, len(rows), len(SCENE_VIEWS)))
    for row in rows:
        name = cell(row[0]).replace(".xml", "")
        if not (DRAWABLE / ("%s.xml" % name)).exists():
            fail("таблица %s: файла res/drawable/%s.xml нет" % (key, name))
    print("TABLE %s: %d строк" % (key, len(rows)))


def check_anim_table(tables, sun_params):
    key = "t_anim"
    if key not in tables:
        fail("в content.json нет таблицы %s (анимации приложения)" % key)
        return
    rows = tables[key]["rows"][1:]
    expected = {
        "sun_rise.xml": [-38.0, 0.45, 1.6],
        "cloud_drift.xml": [-30.0, 52.0],
        "bird_flight.xml": [21.0, -34.0],
        "minute_turn.xml": [0.0, 720.0],
        "hour_turn.xml": [180.0, 240.0],
    }
    if len(rows) != len(expected):
        fail("таблица %s: %d строк, а анимаций %d" % (key, len(rows), len(expected)))
    described = set()
    for row in rows:
        name = cell(row[0])
        if name not in expected:
            fail("таблица %s: строка про неизвестный файл %r" % (key, name))
            continue
        described.add(name)
        values = numbers(row[2])
        for want in expected[name]:
            if not any(abs(value - want) < 1e-6 for value in values):
                fail("таблица %s: в строке %s нет значения %s (есть %s)"
                     % (key, name, want, values))
        block = cell(row[1])
        root = ET.parse(ANIM / name).getroot()
        if name == "sun_rise.xml":
            for tag in ("scale", "translate", "alpha"):
                if tag not in block:
                    fail("таблица %s: в строке %s не указан блок %s" % (key, name, tag))
        elif root.tag not in block:
            fail("таблица %s: блок %r не совпадает с %s" % (key, name, root.tag))
    missing = set(expected) - described
    if missing:
        fail("таблица %s: не описаны %s" % (key, sorted(missing)))
    if sun_params and sun_params.get("rise") is not None:
        rows_sun = [row for row in rows if cell(row[0]) == "sun_rise.xml"]
        if rows_sun and -38.0 not in numbers(rows_sun[0][2]):
            fail("таблица %s: подъём солнца не совпадает с sun_rise.xml" % key)
    print("TABLE %s: %d строк, значения сверены с XML" % (key, len(rows)))


def check_figures(blocks):
    images = [block["img"] for block in blocks
              if isinstance(block, dict) and "img" in block]
    if not images:
        fail("в content.json нет ни одного рисунка")
    for image in images:
        if not (LAB / image).exists():
            fail("рисунок %s объявлен в content.json, но файла нет" % image)
    print("FIGURES: %d снимков на месте" % len(images))


def main():
    strings = read_strings()
    sun_params = check_sun_rise()
    check_translate("cloud_drift", -30.0, 52.0)
    check_translate("bird_flight", 0.0, 21.0, 0.0, -34.0)
    check_rotate("minute_turn", 0.0, 720.0)
    check_rotate("hour_turn", 180.0, 240.0)
    check_layout(strings)
    check_activity()

    blocks, tables = content_blocks()
    check_drawables_table(tables)
    check_anim_table(tables, sun_params)
    check_figures(blocks)

    if problems:
        for problem in problems:
            print("FAIL " + problem)
        print("CHECK FAILED: %d расхождений" % len(problems))
        return 1
    print("CHECK OK: анимации, разметка, код и таблицы отчёта совпадают")
    return 0


if __name__ == "__main__":
    sys.exit(main())
