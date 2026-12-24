# -*- coding: utf-8 -*-
"""Сайт «Ювелирный магазин» (Flask + Microsoft Access)."""
import datetime as dt
from flask import Flask, render_template, request, redirect, url_for, flash, abort
from db import q, q1, session, ENGINE, DB_PATH

app = Flask(__name__)
app.secret_key = "jewelry-demo"
STATUSES = ["В наличии", "Резерв", "Продано"]
PAYMENTS = ["Банковская карта", "Наличные", "СБП"]

# ---------- фильтры шаблонов ----------
@app.template_filter("money")
def money(v):
    if v is None: return "—"
    v = float(v)
    s = ("{:,.0f}" if abs(v - round(v)) < 0.005 else "{:,.2f}").format(v)
    return s.replace(",", "\u00a0") + "\u00a0₽"

@app.template_filter("date")
def fdate(v):
    if v is None or v == "": return "—"
    if isinstance(v, str): v = dt.date.fromisoformat(v[:10])
    return v.strftime("%d.%m.%Y")

@app.template_filter("num")
def fnum(v, nd=2):
    if v is None: return "—"
    return ("{:." + str(nd) + "f}").format(float(v)).rstrip("0").rstrip(".").replace(".", ",")

@app.context_processor
def inject():
    return dict(ENGINE=ENGINE, DB_FILE=DB_PATH.replace("\\", "/").split("/")[-1], STATUSES=STATUSES, PAYMENTS=PAYMENTS)

def fnum_in(name, default=None):
    v = (request.form.get(name) or "").strip().replace(",", ".").replace("\u00a0", "").replace(" ", "")
    if v == "": return default
    return float(v)

def sval(name):
    v = (request.form.get(name) or "").strip()
    return v or None

ITEM_SELECT = """
SELECT i.[КодИзделия], i.[УИН], i.[Артикул], i.[Название] AS [Изделие], i.[Размер], i.[Вес], i.[ЦенаЗакупки], i.[ЦенаПродажи], i.[Статус],
       k.[Название] AS [Категория], m.[Металл], m.[Проба], m.[Цвет] AS [ЦветМеталла]
FROM ([Изделие] AS i INNER JOIN [Категория] AS k ON i.[КодКатегории] = k.[КодКатегории])
     INNER JOIN [Материал] AS m ON i.[КодМатериала] = m.[КодМатериала]
"""

# ---------- главная ----------
@app.route("/")
def index():
    with session() as s:
        st = dict(
            stock=s.scalar("SELECT COUNT(*) FROM [Изделие] WHERE [Статус] = 'В наличии'"),
            stock_sum=s.scalar("SELECT SUM([ЦенаПродажи]) FROM [Изделие] WHERE [Статус] = 'В наличии'"),
            sales=s.scalar("SELECT COUNT(*) FROM [Продажа]"),
            revenue=s.scalar("SELECT SUM([ИтоговаяСумма]) FROM [Продажа]"),
            returns=s.scalar("SELECT COUNT(*) FROM [Возврат]"),
            returns_sum=s.scalar("SELECT SUM([Сумма]) FROM [Возврат]"),
            clients=s.scalar("SELECT COUNT(*) FROM [Клиент]"),
        )
        last = s.all("""SELECT p.[НомерЧека], p.[ДатаПродажи], p.[ИтоговаяСумма], c.[ФИО] AS [Клиент], e.[ФИО] AS [Продавец]
            FROM ([Продажа] AS p LEFT JOIN [Клиент] AS c ON p.[КодКлиента] = c.[КодКлиента])
                 INNER JOIN [Сотрудник] AS e ON p.[КодСотрудника] = e.[КодСотрудника]
            ORDER BY p.[ДатаПродажи] DESC, p.[НомерЧека] DESC""")[:6]
        fresh = s.all(ITEM_SELECT + " WHERE i.[Статус] = 'В наличии' ORDER BY i.[КодИзделия] DESC")[:6]
    return render_template("index.html", st=st, last=last, fresh=fresh)

# ---------- каталог ----------
@app.route("/items")
def items():
    qs = (request.args.get("q") or "").strip()
    cat = request.args.get("cat", ""); mat = request.args.get("mat", ""); stt = request.args.get("st", "")
    where, par = [], []
    if qs:
        where.append("(i.[Название] LIKE ? OR i.[Артикул] LIKE ? OR i.[УИН] LIKE ?)"); par += ["%" + qs + "%"] * 3
    if cat.isdigit(): where.append("i.[КодКатегории] = ?"); par.append(int(cat))
    if mat.isdigit(): where.append("i.[КодМатериала] = ?"); par.append(int(mat))
    if stt in STATUSES: where.append("i.[Статус] = ?"); par.append(stt)
    sql = ITEM_SELECT + (" WHERE " + " AND ".join(where) if where else "") + " ORDER BY i.[КодИзделия]"
    with session() as s:
        rows = s.all(sql, par)
        cats = s.all("SELECT [КодКатегории], [Название] FROM [Категория] ORDER BY [КодКатегории]")
        mats = s.all("SELECT [КодМатериала], [Металл], [Проба], [Цвет] FROM [Материал] ORDER BY [КодМатериала]")
    return render_template("items.html", rows=rows, cats=cats, mats=mats, f=dict(q=qs, cat=cat, mat=mat, st=stt))

@app.route("/items/<int:iid>")
def item_detail(iid):
    with session() as s:
        it = s.one("""SELECT i.*, k.[Название] AS [Категория], m.[Металл], m.[Проба], m.[Цвет] AS [ЦветМеталла],
                d.[НомерНакладной], d.[ДатаПоставки], d.[КодПоставки] AS [НомерПоставки], sp.[Название] AS [Поставщик]
            FROM ((([Изделие] AS i INNER JOIN [Категория] AS k ON i.[КодКатегории] = k.[КодКатегории])
                 INNER JOIN [Материал] AS m ON i.[КодМатериала] = m.[КодМатериала])
                 INNER JOIN [Поставка] AS d ON i.[КодПоставки] = d.[КодПоставки])
                 INNER JOIN [Поставщик] AS sp ON d.[КодПоставщика] = sp.[КодПоставщика]
            WHERE i.[КодИзделия] = ?""", (iid,))
        if not it: abort(404)
        stones = s.all("""SELECT v.[КодВставки], c.[Название], c.[Цвет], c.[ТипКамня], v.[Количество], v.[МассаКарат]
            FROM [ВставкаИзделия] AS v INNER JOIN [Камень] AS c ON v.[КодКамня] = c.[КодКамня]
            WHERE v.[КодИзделия] = ? ORDER BY v.[КодВставки]""", (iid,))
        hist = s.all("""SELECT pp.[КодПозиции], pp.[НомерЧека], p.[ДатаПродажи], pp.[Цена], pp.[Скидка], r.[ДатаВозврата], r.[Причина]
            FROM ([ПозицияПродажи] AS pp INNER JOIN [Продажа] AS p ON pp.[НомерЧека] = p.[НомерЧека])
                 LEFT JOIN [Возврат] AS r ON r.[КодПозиции] = pp.[КодПозиции]
            WHERE pp.[КодИзделия] = ? ORDER BY p.[ДатаПродажи]""", (iid,))
        all_stones = s.all("SELECT [КодКамня], [Название] FROM [Камень] ORDER BY [Название]")
    return render_template("item_detail.html", it=it, stones=stones, hist=hist, all_stones=all_stones)

def item_lookups(s):
    return dict(cats=s.all("SELECT [КодКатегории], [Название] FROM [Категория] ORDER BY [КодКатегории]"),
                mats=s.all("SELECT [КодМатериала], [Металл], [Проба], [Цвет] FROM [Материал] ORDER BY [КодМатериала]"),
                dlvs=s.all("""SELECT d.[КодПоставки], d.[НомерНакладной], d.[ДатаПоставки] FROM [Поставка] AS d ORDER BY d.[ДатаПоставки] DESC"""))

@app.route("/items/new", methods=["GET", "POST"])
@app.route("/items/<int:iid>/edit", methods=["GET", "POST"])
def item_form(iid=None):
    with session(write=request.method == "POST") as s:
        it = s.one("SELECT * FROM [Изделие] WHERE [КодИзделия] = ?", (iid,)) if iid else {}
        if iid and not it: abort(404)
        if request.method == "POST":
            try:
                vals = (int(request.form["cat"]), int(request.form["mat"]), int(request.form["dlv"]),
                        request.form["uin"].strip(), request.form["art"].strip(), request.form["name"].strip(), sval("size"),
                        fnum_in("weight"), fnum_in("buy"), fnum_in("sell"), request.form["status"])
                if None in (vals[7], vals[8], vals[9]) or not all(vals[3:6]): raise ValueError
            except (ValueError, KeyError):
                flash("Заполните все обязательные поля корректно.", "err")
                return render_template("item_form.html", it={"КодКатегории": request.form.get("cat"), "КодМатериала": request.form.get("mat"), "КодПоставки": request.form.get("dlv"),
                    "УИН": request.form.get("uin"), "Артикул": request.form.get("art"), "Название": request.form.get("name"), "Размер": request.form.get("size"),
                    "Вес": request.form.get("weight"), "ЦенаЗакупки": request.form.get("buy"), "ЦенаПродажи": request.form.get("sell"),
                    "Статус": request.form.get("status")}, **item_lookups(s))
            if iid:
                s.run("""UPDATE [Изделие] SET [КодКатегории]=?, [КодМатериала]=?, [КодПоставки]=?, [УИН]=?, [Артикул]=?, [Название]=?,
                         [Размер]=?, [Вес]=?, [ЦенаЗакупки]=?, [ЦенаПродажи]=?, [Статус]=? WHERE [КодИзделия]=?""", vals + (iid,))
            else:
                iid = s.insert("""INSERT INTO [Изделие] ([КодКатегории],[КодМатериала],[КодПоставки],[УИН],[Артикул],[Название],
                         [Размер],[Вес],[ЦенаЗакупки],[ЦенаПродажи],[Статус]) VALUES (?,?,?,?,?,?,?,?,?,?,?)""", vals)
            flash("Изделие сохранено.", "ok")
            return redirect(url_for("item_detail", iid=iid))
        return render_template("item_form.html", it=it, **item_lookups(s))

@app.post("/items/<int:iid>/delete")
def item_delete(iid):
    with session(write=True) as s:
        if s.scalar("SELECT COUNT(*) FROM [ПозицияПродажи] WHERE [КодИзделия] = ?", (iid,)):
            flash("Нельзя удалить: изделие есть в чеках продаж.", "err"); return redirect(url_for("item_detail", iid=iid))
        s.run("DELETE FROM [ВставкаИзделия] WHERE [КодИзделия] = ?", (iid,))
        s.run("DELETE FROM [Изделие] WHERE [КодИзделия] = ?", (iid,))
    flash("Изделие удалено.", "ok"); return redirect(url_for("items"))

@app.post("/items/<int:iid>/stones")
def stone_add(iid):
    try:
        kid, qty, ct = int(request.form["stone"]), int(request.form["qty"]), fnum_in("carat")
        if qty < 1 or ct is None: raise ValueError
    except (ValueError, KeyError):
        flash("Укажите камень, количество и массу.", "err"); return redirect(url_for("item_detail", iid=iid))
    with session(write=True) as s:
        s.run("INSERT INTO [ВставкаИзделия] ([КодИзделия],[КодКамня],[Количество],[МассаКарат]) VALUES (?,?,?,?)", (iid, kid, qty, ct))
    return redirect(url_for("item_detail", iid=iid))

@app.post("/stones/<int:vid>/delete")
def stone_delete(vid):
    with session(write=True) as s:
        row = s.one("SELECT [КодИзделия] FROM [ВставкаИзделия] WHERE [КодВставки] = ?", (vid,))
        if not row: abort(404)
        s.run("DELETE FROM [ВставкаИзделия] WHERE [КодВставки] = ?", (vid,))
    return redirect(url_for("item_detail", iid=row["КодИзделия"]))

# ---------- продажи ----------
SALE_SELECT = """SELECT p.[НомерЧека], p.[ДатаПродажи], p.[СпособОплаты], p.[ИтоговаяСумма], c.[ФИО] AS [Клиент], e.[ФИО] AS [Продавец],
        (SELECT COUNT(*) FROM [ПозицияПродажи] AS x WHERE x.[НомерЧека] = p.[НомерЧека]) AS [Позиций]
    FROM ([Продажа] AS p LEFT JOIN [Клиент] AS c ON p.[КодКлиента] = c.[КодКлиента])
         INNER JOIN [Сотрудник] AS e ON p.[КодСотрудника] = e.[КодСотрудника] """

@app.route("/sales")
def sales():
    rows = q(SALE_SELECT + "ORDER BY p.[ДатаПродажи] DESC, p.[НомерЧека] DESC")
    return render_template("sales.html", rows=rows, total=sum(float(r["ИтоговаяСумма"]) for r in rows))

@app.route("/sales/new", methods=["GET", "POST"])
def sale_new():
    with session(write=request.method == "POST") as s:
        if request.method == "POST":
            ids = [int(x) for x in request.form.getlist("item")]
            if not ids:
                flash("Выберите хотя бы одно изделие.", "err"); return redirect(url_for("sale_new"))
            client = int(request.form["client"]) if request.form.get("client") else None
            disc = float(s.scalar("SELECT [Скидка] FROM [Клиент] WHERE [КодКлиента] = ?", (client,)) or 0) if client else 0.0
            pay = request.form.get("pay") if request.form.get("pay") in PAYMENTS else PAYMENTS[0]
            cheque = s.insert("INSERT INTO [Продажа] ([КодКлиента],[КодСотрудника],[ДатаПродажи],[СпособОплаты],[ИтоговаяСумма]) VALUES (?,?,?,?,?)",
                              (client, int(request.form["emp"]), dt.date.today(), pay, 0))
            total = 0
            for iid in ids:
                it = s.one("SELECT [ЦенаПродажи], [Статус] FROM [Изделие] WHERE [КодИзделия] = ?", (iid,))
                if not it or it["Статус"] != "В наличии":
                    raise ValueError("Изделие %s недоступно для продажи" % iid)
                price = round(float(it["ЦенаПродажи"]) * (1 - disc / 100.0))
                s.run("INSERT INTO [ПозицияПродажи] ([НомерЧека],[КодИзделия],[Цена],[Скидка]) VALUES (?,?,?,?)", (cheque, iid, price, disc))
                s.run("UPDATE [Изделие] SET [Статус] = 'Продано' WHERE [КодИзделия] = ?", (iid,))
                total += price
            s.run("UPDATE [Продажа] SET [ИтоговаяСумма] = ? WHERE [НомерЧека] = ?", (total, cheque))
            flash("Чек №%d оформлен." % cheque, "ok")
            return redirect(url_for("sale_detail", num=cheque))
        stock = s.all(ITEM_SELECT + " WHERE i.[Статус] = 'В наличии' ORDER BY i.[КодИзделия]")
        clients = s.all("SELECT [КодКлиента], [ФИО], [Скидка] FROM [Клиент] ORDER BY [ФИО]")
        emps = s.all("SELECT [КодСотрудника], [ФИО], [Должность] FROM [Сотрудник] ORDER BY [КодСотрудника]")
        pre = request.args.get("item", type=int)
    return render_template("sale_new.html", stock=stock, clients=clients, emps=emps, pre=pre)

@app.route("/sales/<int:num>")
def sale_detail(num):
    with session() as s:
        sale = s.one(SALE_SELECT + "WHERE p.[НомерЧека] = ?", (num,))
        if not sale: abort(404)
        pos = s.all("""SELECT pp.[КодПозиции], pp.[КодИзделия], i.[Артикул], i.[Название] AS [Изделие], i.[ЦенаПродажи], pp.[Цена], pp.[Скидка],
                r.[КодВозврата], r.[ДатаВозврата], r.[Причина], r.[Сумма] AS [СуммаВозврата]
            FROM ([ПозицияПродажи] AS pp INNER JOIN [Изделие] AS i ON pp.[КодИзделия] = i.[КодИзделия])
                 LEFT JOIN [Возврат] AS r ON r.[КодПозиции] = pp.[КодПозиции]
            WHERE pp.[НомерЧека] = ? ORDER BY pp.[КодПозиции]""", (num,))
        emps = s.all("SELECT [КодСотрудника], [ФИО] FROM [Сотрудник] ORDER BY [КодСотрудника]")
    return render_template("sale_detail.html", sale=sale, pos=pos, emps=emps)

@app.post("/positions/<int:pid>/return")
def make_return(pid):
    reason = (request.form.get("reason") or "").strip()
    with session(write=True) as s:
        pos = s.one("SELECT [НомерЧека], [КодИзделия], [Цена] FROM [ПозицияПродажи] WHERE [КодПозиции] = ?", (pid,))
        if not pos: abort(404)
        if not reason:
            flash("Укажите причину возврата.", "err")
        elif s.scalar("SELECT COUNT(*) FROM [Возврат] WHERE [КодПозиции] = ?", (pid,)):
            flash("Эта позиция уже возвращена.", "err")
        else:
            s.run("INSERT INTO [Возврат] ([КодПозиции],[КодСотрудника],[ДатаВозврата],[Причина],[Сумма]) VALUES (?,?,?,?,?)",
                  (pid, int(request.form["emp"]), dt.date.today(), reason, float(pos["Цена"])))
            s.run("UPDATE [Изделие] SET [Статус] = 'В наличии' WHERE [КодИзделия] = ?", (pos["КодИзделия"],))
            flash("Возврат оформлен, изделие снова в наличии.", "ok")
    return redirect(url_for("sale_detail", num=pos["НомерЧека"]))

# ---------- поставки ----------
@app.route("/supplies")
def supplies():
    rows = q("""SELECT d.[КодПоставки], d.[НомерНакладной], d.[ДатаПоставки], d.[Сумма], sp.[Название] AS [Поставщик], e.[ФИО] AS [Принял],
            (SELECT COUNT(*) FROM [Изделие] AS x WHERE x.[КодПоставки] = d.[КодПоставки]) AS [Изделий]
        FROM ([Поставка] AS d INNER JOIN [Поставщик] AS sp ON d.[КодПоставщика] = sp.[КодПоставщика])
             INNER JOIN [Сотрудник] AS e ON d.[КодСотрудника] = e.[КодСотрудника]
        ORDER BY d.[ДатаПоставки] DESC""")
    sup = q("SELECT * FROM [Поставщик] ORDER BY [КодПоставщика]")
    return render_template("supplies.html", rows=rows, sup=sup)

@app.route("/supplies/<int:did>")
def supply_detail(did):
    with session() as s:
        d = s.one("""SELECT d.*, sp.[Название] AS [Поставщик], sp.[ИНН], sp.[Телефон] AS [ТелефонПоставщика], e.[ФИО] AS [Принял]
            FROM ([Поставка] AS d INNER JOIN [Поставщик] AS sp ON d.[КодПоставщика] = sp.[КодПоставщика])
                 INNER JOIN [Сотрудник] AS e ON d.[КодСотрудника] = e.[КодСотрудника] WHERE d.[КодПоставки] = ?""", (did,))
        if not d: abort(404)
        rows = s.all(ITEM_SELECT + " WHERE i.[КодПоставки] = ? ORDER BY i.[КодИзделия]", (did,))
    return render_template("supply_detail.html", d=d, rows=rows)

# ---------- клиенты ----------
@app.route("/clients")
def clients():
    rows = q("""SELECT c.[КодКлиента], c.[ФИО], c.[Телефон], c.[Email], c.[Скидка],
        (SELECT COUNT(*) FROM [Продажа] AS p WHERE p.[КодКлиента] = c.[КодКлиента]) AS [Покупок],
        (SELECT SUM(p.[ИтоговаяСумма]) FROM [Продажа] AS p WHERE p.[КодКлиента] = c.[КодКлиента]) AS [Потрачено]
        FROM [Клиент] AS c ORDER BY c.[ФИО]""")
    return render_template("clients.html", rows=rows)

@app.route("/clients/new", methods=["GET", "POST"])
@app.route("/clients/<int:cid>/edit", methods=["GET", "POST"])
def client_form(cid=None):
    with session(write=request.method == "POST") as s:
        c = s.one("SELECT * FROM [Клиент] WHERE [КодКлиента] = ?", (cid,)) if cid else {}
        if cid and not c: abort(404)
        purchases = s.all(SALE_SELECT + "WHERE p.[КодКлиента] = ? ORDER BY p.[ДатаПродажи] DESC", (cid,)) if cid else []
        if request.method == "POST":
            disc = fnum_in("disc", 0.0)
            if not request.form.get("fio", "").strip() or not request.form.get("phone", "").strip() or not 0 <= disc <= 100:
                flash("Укажите ФИО, телефон и скидку от 0 до 100%.", "err")
                return render_template("client_form.html", c=dict(c or {}), purchases=purchases)
            vals = (request.form["fio"].strip(), request.form["phone"].strip(), sval("email"), disc)
            if cid: s.run("UPDATE [Клиент] SET [ФИО]=?, [Телефон]=?, [Email]=?, [Скидка]=? WHERE [КодКлиента]=?", vals + (cid,))
            else: s.insert("INSERT INTO [Клиент] ([ФИО],[Телефон],[Email],[Скидка]) VALUES (?,?,?,?)", vals)
            flash("Клиент сохранён.", "ok"); return redirect(url_for("clients"))
        return render_template("client_form.html", c=c, purchases=purchases)

@app.post("/clients/<int:cid>/delete")
def client_delete(cid):
    with session(write=True) as s:
        if s.scalar("SELECT COUNT(*) FROM [Продажа] WHERE [КодКлиента] = ?", (cid,)):
            flash("Нельзя удалить: у клиента есть покупки.", "err"); return redirect(url_for("client_form", cid=cid))
        s.run("DELETE FROM [Клиент] WHERE [КодКлиента] = ?", (cid,))
    flash("Клиент удалён.", "ok"); return redirect(url_for("clients"))

# ---------- возвраты, сотрудники, справочники ----------
@app.route("/returns")
def returns():
    rows = q("""SELECT r.[КодВозврата], r.[ДатаВозврата], r.[Причина], r.[Сумма], pp.[НомерЧека], i.[КодИзделия], i.[Артикул], i.[Название] AS [Изделие], e.[ФИО] AS [Оформил]
        FROM ((([Возврат] AS r INNER JOIN [ПозицияПродажи] AS pp ON r.[КодПозиции] = pp.[КодПозиции])
              INNER JOIN [Изделие] AS i ON pp.[КодИзделия] = i.[КодИзделия])
              INNER JOIN [Сотрудник] AS e ON r.[КодСотрудника] = e.[КодСотрудника])
        ORDER BY r.[ДатаВозврата] DESC""")
    return render_template("returns.html", rows=rows)

@app.route("/employees")
def employees():
    rows = q("""SELECT e.[КодСотрудника], e.[ФИО], e.[Должность], e.[Телефон], e.[ДатаПриема],
        (SELECT COUNT(*) FROM [Продажа] AS p WHERE p.[КодСотрудника] = e.[КодСотрудника]) AS [Продаж],
        (SELECT COUNT(*) FROM [Поставка] AS d WHERE d.[КодСотрудника] = e.[КодСотрудника]) AS [Поставок],
        (SELECT COUNT(*) FROM [Возврат] AS r WHERE r.[КодСотрудника] = e.[КодСотрудника]) AS [Возвратов]
        FROM [Сотрудник] AS e ORDER BY e.[КодСотрудника]""")
    return render_template("employees.html", rows=rows)

@app.route("/reference")
def reference():
    return render_template("reference.html",
        cats=q("""SELECT k.[КодКатегории], k.[Название], k.[Описание], (SELECT COUNT(*) FROM [Изделие] AS i WHERE i.[КодКатегории] = k.[КодКатегории]) AS [Изделий]
                  FROM [Категория] AS k ORDER BY k.[КодКатегории]"""),
        mats=q("""SELECT m.[КодМатериала], m.[Металл], m.[Проба], m.[Цвет], (SELECT COUNT(*) FROM [Изделие] AS i WHERE i.[КодМатериала] = m.[КодМатериала]) AS [Изделий]
                  FROM [Материал] AS m ORDER BY m.[КодМатериала]"""),
        stones=q("""SELECT c.[КодКамня], c.[Название], c.[Цвет], c.[ТипКамня], (SELECT COUNT(*) FROM [ВставкаИзделия] AS v WHERE v.[КодКамня] = c.[КодКамня]) AS [Вставок]
                  FROM [Камень] AS c ORDER BY c.[КодКамня]"""))

# ---------- отчёты ----------
@app.route("/reports")
def reports():
    with session() as s:
        by_cat = s.all("""SELECT k.[Название] AS [Категория], COUNT(*) AS [Продано], SUM(pp.[Цена]) AS [Выручка]
            FROM (([ПозицияПродажи] AS pp INNER JOIN [Изделие] AS i ON pp.[КодИзделия] = i.[КодИзделия])
                  INNER JOIN [Категория] AS k ON i.[КодКатегории] = k.[КодКатегории])
            GROUP BY k.[Название] ORDER BY SUM(pp.[Цена]) DESC""")
        by_emp = s.all("""SELECT e.[ФИО] AS [Сотрудник], COUNT(*) AS [Чеков], SUM(p.[ИтоговаяСумма]) AS [Выручка]
            FROM [Продажа] AS p INNER JOIN [Сотрудник] AS e ON p.[КодСотрудника] = e.[КодСотрудника]
            GROUP BY e.[ФИО] ORDER BY SUM(p.[ИтоговаяСумма]) DESC""")
        stock = s.all("""SELECT k.[Название] AS [Категория], COUNT(*) AS [Шт], SUM(i.[ЦенаЗакупки]) AS [Закупка], SUM(i.[ЦенаПродажи]) AS [Розница]
            FROM [Изделие] AS i INNER JOIN [Категория] AS k ON i.[КодКатегории] = k.[КодКатегории]
            WHERE i.[Статус] = 'В наличии' GROUP BY k.[Название] ORDER BY k.[Название]""")
        profit = s.one("""SELECT SUM(pp.[Цена]) AS [Выручка], SUM(i.[ЦенаЗакупки]) AS [Себестоимость]
            FROM [ПозицияПродажи] AS pp INNER JOIN [Изделие] AS i ON pp.[КодИзделия] = i.[КодИзделия]""")
        ret = s.scalar("SELECT SUM([Сумма]) FROM [Возврат]")
        sales_list = s.all("SELECT [ДатаПродажи], [ИтоговаяСумма] FROM [Продажа]")
    months = {}
    for r in sales_list:
        d = r["ДатаПродажи"]; d = dt.date.fromisoformat(d[:10]) if isinstance(d, str) else d
        m = months.setdefault(d.strftime("%Y-%m"), [0, 0.0]); m[0] += 1; m[1] += float(r["ИтоговаяСумма"])
    by_month = [dict(m=k, n=v[0], s=v[1]) for k, v in sorted(months.items())]
    return render_template("reports.html", by_cat=by_cat, by_emp=by_emp, stock=stock, profit=profit, ret=ret, by_month=by_month)

if __name__ == "__main__":
    print("БД: %s (%s)" % (DB_PATH, ENGINE))
    app.run(debug=True, port=5000)
