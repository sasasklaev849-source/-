# -*- coding: utf-8 -*-
"""Генератор схемы и тестовых данных «Ювелирный магазин» (Access SQL, SQLite, CSV)."""
import random, sqlite3, csv, os, datetime as dt
from decimal import Decimal
rng = random.Random(2026)
HERE = os.path.dirname(os.path.abspath(__file__))
D = dt.date

# ---------- СХЕМА (по ER-диаграмме) ----------
# типы: ID, LONG, T(n), DATE, MONEY, REAL ; '?' в конце — допускает NULL
SCHEMA = [
 ("Поставщик", [("КодПоставщика","ID"),("Название","T100"),("ИНН","T12"),("Телефон","T20"),("Адрес","T150")], []),
 ("Сотрудник", [("КодСотрудника","ID"),("ФИО","T100"),("Должность","T50"),("Телефон","T20"),("ДатаПриема","DATE")], []),
 ("Клиент", [("КодКлиента","ID"),("ФИО","T100"),("Телефон","T20"),("Email","T80?"),("Скидка","REAL")], []),
 ("Категория", [("КодКатегории","ID"),("Название","T50"),("Описание","T200?")], []),
 ("Материал", [("КодМатериала","ID"),("Металл","T30"),("Проба","T10"),("Цвет","T30")], []),
 ("Камень", [("КодКамня","ID"),("Название","T50"),("Цвет","T30"),("ТипКамня","T40")], []),
 ("Поставка", [("КодПоставки","ID"),("КодПоставщика","LONG"),("КодСотрудника","LONG"),("НомерНакладной","T30"),("ДатаПоставки","DATE"),("Сумма","MONEY")],
    [("КодПоставщика","Поставщик"),("КодСотрудника","Сотрудник")]),
 ("Изделие", [("КодИзделия","ID"),("КодКатегории","LONG"),("КодМатериала","LONG"),("КодПоставки","LONG"),("УИН","T20"),("Артикул","T20"),
              ("Название","T120"),("Размер","T20?"),("Вес","REAL"),("ЦенаЗакупки","MONEY"),("ЦенаПродажи","MONEY"),("Статус","T20")],
    [("КодКатегории","Категория"),("КодМатериала","Материал"),("КодПоставки","Поставка")]),
 ("ВставкаИзделия", [("КодВставки","ID"),("КодИзделия","LONG"),("КодКамня","LONG"),("Количество","LONG"),("МассаКарат","REAL")],
    [("КодИзделия","Изделие"),("КодКамня","Камень")]),
 ("Продажа", [("НомерЧека","ID"),("КодКлиента","LONG?"),("КодСотрудника","LONG"),("ДатаПродажи","DATE"),("СпособОплаты","T30"),("ИтоговаяСумма","MONEY")],
    [("КодКлиента","Клиент"),("КодСотрудника","Сотрудник")]),
 ("ПозицияПродажи", [("КодПозиции","ID"),("НомерЧека","LONG"),("КодИзделия","LONG"),("Цена","MONEY"),("Скидка","REAL")],
    [("НомерЧека","Продажа"),("КодИзделия","Изделие")]),
 ("Возврат", [("КодВозврата","ID"),("КодПозиции","LONG"),("КодСотрудника","LONG"),("ДатаВозврата","DATE"),("Причина","T150"),("Сумма","MONEY")],
    [("КодПозиции","ПозицияПродажи"),("КодСотрудника","Сотрудник")]),
]
PK = {t: c[0][0] for t, c, _ in SCHEMA}

def acc_type(t):
    null = t.endswith("?"); t = t.rstrip("?")
    if t == "ID": return "COUNTER PRIMARY KEY"
    base = {"LONG":"LONG","DATE":"DATETIME","MONEY":"CURRENCY","REAL":"DOUBLE"}.get(t) or ("TEXT(%s)" % t[1:])
    return base + ("" if null else " NOT NULL")
def lite_type(t):
    null = t.endswith("?"); t = t.rstrip("?")
    if t == "ID": return "INTEGER PRIMARY KEY AUTOINCREMENT"
    base = {"LONG":"INTEGER","DATE":"TEXT","MONEY":"REAL","REAL":"REAL"}.get(t, "TEXT")
    return base + ("" if null else " NOT NULL")

def access_ddl():
    out = []
    for t, cols, fks in SCHEMA:
        out.append("CREATE TABLE [%s] (%s)" % (t, ", ".join("[%s] %s" % (c, acc_type(ty)) for c, ty in cols)))
    return out
def access_fk_ddl():
    out = []
    for t, cols, fks in SCHEMA:
        for c, ref in fks:
            out.append("ALTER TABLE [%s] ADD CONSTRAINT fk_%s_%s FOREIGN KEY ([%s]) REFERENCES [%s] ([%s])" % (t, t, c, c, ref, PK[ref]))
    out.append("CREATE UNIQUE INDEX ux_Возврат_КодПозиции ON [Возврат] ([КодПозиции])")  # связь 1:1
    return out
def sqlite_ddl():
    out = []
    for t, cols, fks in SCHEMA:
        parts = ["[%s] %s" % (c, lite_type(ty)) for c, ty in cols]
        parts += ["FOREIGN KEY ([%s]) REFERENCES [%s]([%s])" % (c, ref, PK[ref]) for c, ref in fks]
        out.append("CREATE TABLE [%s] (%s)" % (t, ", ".join(parts)))
    out.append("CREATE UNIQUE INDEX ux_return_pos ON [Возврат] ([КодПозиции])")
    return out

# ---------- ДАННЫЕ ----------
T = {t: [] for t, _, _ in SCHEMA}
def add(t, *vals):
    T[t].append(list(vals)); return len(T[t])

for r in [("ООО «Золотой стандарт»","7701234567","+7 (495) 210-45-11","г. Москва, ул. Ювелирная, д. 12"),
          ("АО «Уральские самоцветы»","6602345678","+7 (343) 355-18-70","г. Екатеринбург, пр. Ленина, д. 45"),
          ("ООО «Ювелирный дом Лазурит»","7803456789","+7 (812) 640-22-03","г. Санкт-Петербург, наб. Мойки, д. 8"),
          ("ЗАО «Костромской ювелир»","4401567890","+7 (4942) 31-77-65","г. Кострома, ул. Мира, д. 3"),
          ("ООО «Платина-Опт»","7704678901","+7 (495) 788-90-34","г. Москва, Варшавское ш., д. 71")]:
    add("Поставщик", *r)

for r in [("Иванова Мария Сергеевна","Директор","+7 (912) 100-20-01",D(2019,3,11)),
          ("Петров Дмитрий Алексеевич","Товаровед","+7 (912) 100-20-02",D(2020,6,1)),
          ("Кузнецова Елена Викторовна","Продавец-консультант","+7 (912) 100-20-03",D(2021,2,15)),
          ("Смирнов Артём Игоревич","Продавец-консультант","+7 (912) 100-20-04",D(2022,9,5)),
          ("Орлова Наталья Павловна","Продавец-консультант","+7 (912) 100-20-05",D(2023,4,17)),
          ("Волков Сергей Николаевич","Кассир","+7 (912) 100-20-06",D(2024,1,22))]:
    add("Сотрудник", *r)

for r in [("Соколова Анна Дмитриевна","+7 (903) 111-22-01","sokolova@example.ru",5),
          ("Морозов Игорь Петрович","+7 (903) 111-22-02","morozov@example.ru",3),
          ("Лебедева Ольга Андреевна","+7 (903) 111-22-03","lebedeva@example.ru",10),
          ("Новиков Павел Сергеевич","+7 (903) 111-22-04",None,3),
          ("Фёдорова Татьяна Ивановна","+7 (903) 111-22-05","fedorova@example.ru",7),
          ("Егоров Алексей Николаевич","+7 (903) 111-22-06","egorov@example.ru",5),
          ("Васильева Мария Олеговна","+7 (903) 111-22-07",None,5),
          ("Зайцев Кирилл Андреевич","+7 (903) 111-22-08","zaytsev@example.ru",10),
          ("Павлова Елизавета Романовна","+7 (903) 111-22-09","pavlova@example.ru",3),
          ("Крылов Денис Викторович","+7 (903) 111-22-10","krylov@example.ru",7)]:
    add("Клиент", *r)

for r in [("Кольца","Обручальные, помолвочные и повседневные кольца"),("Серьги","Пусеты, классические серьги, серьги-кольца"),
          ("Цепи","Цепи различных плетений"),("Браслеты","Цепочные и жёсткие браслеты"),("Подвески","Подвески, кулоны, нательные кресты")]:
    add("Категория", *r)

MAT = [("Золото","585","Красный",7000),("Золото","585","Белый",7300),("Золото","585","Жёлтый",7000),
       ("Золото","750","Жёлтый",9000),("Серебро","925","Белый",380),("Платина","950","Белый",4200)]
for m in MAT: add("Материал", *m[:3])

STONE = [("Бриллиант","Бесцветный","Драгоценный",32000),("Сапфир","Синий","Драгоценный",12000),("Рубин","Красный","Драгоценный",15000),
         ("Изумруд","Зелёный","Драгоценный",14000),("Фианит","Бесцветный","Синтетический",90),("Топаз","Голубой","Полудрагоценный",650),
         ("Жемчуг","Белый","Органический",350),("Аметист","Фиолетовый","Полудрагоценный",550)]
for s in STONE: add("Камень", *s[:3])
SB = {n: i+1 for i, (n, *_ ) in enumerate(STONE)}

# (категория, префикс, название, материал(1..6), размер, вес, [(камень, шт, карат)])
ITEMS = [
 (1,"КЛ","Обручальное кольцо «Классика»",3,"17.5",3.2,[]),
 (1,"КЛ","Кольцо с бриллиантом «Звезда»",2,"16.5",2.4,[("Бриллиант",1,0.15)]),
 (1,"КЛ","Кольцо с сапфиром «Нева»",2,"17",3.1,[("Сапфир",1,0.8),("Бриллиант",6,0.12)]),
 (1,"КЛ","Кольцо «Каскад» с фианитами",5,"16",2.8,[("Фианит",12,0.6)]),
 (1,"КЛ","Кольцо с рубином «Аврора»",1,"18",3.4,[("Рубин",1,0.6),("Бриллиант",8,0.16)]),
 (1,"КЛ","Кольцо «Вечность»",6,"17.5",4.5,[("Бриллиант",1,0.30)]),
 (1,"КЛ","Обручальное кольцо «Гладкое»",1,"19",3.8,[]),
 (1,"КЛ","Кольцо с топазом «Лагуна»",5,"17",3.0,[("Топаз",1,2.5)]),
 (1,"КЛ","Кольцо «Волна»",5,"18",2.2,[]),
 (1,"КЛ","Кольцо «Солитер» с фианитом",5,"16",1.9,[("Фианит",1,0.5)]),
 (2,"СР","Серьги-пусеты «Капля»",2,None,1.6,[("Бриллиант",2,0.10)]),
 (2,"СР","Серьги «Нежность» с жемчугом",3,None,2.9,[("Жемчуг",2,3.0)]),
 (2,"СР","Серьги «Классика» с фианитами",5,None,3.1,[("Фианит",20,1.0)]),
 (2,"СР","Серьги-кольца «Конго»",1,None,4.2,[]),
 (2,"СР","Серьги с изумрудами «Весна»",4,None,3.6,[("Изумруд",2,0.5),("Бриллиант",12,0.24)]),
 (2,"СР","Серьги с сапфирами «Ночь»",2,None,3.3,[("Сапфир",2,0.7)]),
 (2,"СР","Серьги «Листья»",5,None,2.7,[("Фианит",14,0.7)]),
 (3,"ЦП","Цепь «Бисмарк»",3,"50 см",12.5,[]),
 (3,"ЦП","Цепь «Панцирная»",5,"55 см",14.0,[]),
 (3,"ЦП","Цепь «Якорная»",1,"45 см",6.8,[]),
 (3,"ЦП","Цепь «Ромб»",2,"50 см",9.2,[]),
 (3,"ЦП","Цепь «Нонна»",4,"60 см",18.4,[]),
 (4,"БР","Браслет «Бисмарк»",3,"19 см",9.8,[]),
 (4,"БР","Браслет «Дорожка» с фианитами",5,"18 см",6.5,[("Фианит",30,1.8)]),
 (4,"БР","Браслет «Якорь»",1,"20 см",7.1,[]),
 (4,"БР","Браслет «Сияние» с бриллиантами",2,"17 см",8.4,[("Бриллиант",24,0.72)]),
 (4,"БР","Браслет «Жемчужная нить»",5,"19 см",12.0,[("Жемчуг",18,9.0)]),
 (5,"ПД","Подвеска «Сердце»",1,None,1.8,[]),
 (5,"ПД","Подвеска «Искра» с бриллиантом",2,None,1.2,[("Бриллиант",1,0.10)]),
 (5,"ПД","Нательный крест «Спаси и сохрани»",3,None,2.4,[]),
 (5,"ПД","Подвеска «Лаванда» с аметистом",5,None,3.2,[("Аметист",1,1.8)]),
 (5,"ПД","Подвеска «Капля» с сапфиром",2,None,2.0,[("Сапфир",1,0.4)]),
 (5,"ПД","Подвеска «Знак зодиака — Лев»",5,None,2.6,[]),
 (5,"ПД","Подвеска «Ангел»",1,None,1.5,[("Фианит",1,0.2)]),
 (3,"ЦП","Цепь платиновая «Классика»",6,"50 см",11.0,[]),
]
assert len(ITEMS) == 35
stone_rate = {s[0]: s[3] for s in STONE}
counter = {}
items = []
delivery_sizes = [5,4,5,4,5,4,4,4]
delivery_dates = [D(2026,8,12),D(2026,9,3),D(2026,9,24),D(2026,10,8),D(2026,10,29),D(2026,11,12),D(2026,11,26),D(2026,12,10)]
dlv_of = []
for di, n in enumerate(delivery_sizes): dlv_of += [di+1]*n
for idx, (cat, pre, name, mat, size, w, stones) in enumerate(ITEMS):
    counter[pre] = counter.get(pre, 0) + 1
    purchase = w*MAT[mat-1][3]*1.15 + sum(q*ct*0 + ct*stone_rate[s] for s, q, ct in stones)
    purchase = int(round(purchase/10.0))*10
    retail = int(round(purchase*1.4/100.0))*100 - 10
    uin = "%016d" % (4260000000000000 + rng.randrange(10**11, 10**12) * 10 + idx)
    items.append(dict(id=idx+1, cat=cat, mat=mat, dlv=dlv_of[idx], uin=uin, art="%s-%03d" % (pre, counter[pre]), name=name, size=size,
                      w=w, buy=purchase, sell=retail, stones=stones, sold=False, avail=delivery_dates[dlv_of[idx]-1]))

# поставки
sup_cycle = [1,2,3,1,4,5,2,3]
emp_cycle = [2,2,2,1,2,2,2,2]
for di in range(8):
    its = [i for i in items if i["dlv"] == di+1]
    add("Поставка", sup_cycle[di], emp_cycle[di], "ТН-%04d" % (410 + di*17), delivery_dates[di], sum(i["buy"] for i in its))
for it in items:
    add("Изделие", it["cat"], it["mat"], it["dlv"], it["uin"], it["art"], it["name"], it["size"], it["w"], it["buy"], it["sell"], "В наличии")
    for s, q, ct in it["stones"]:
        add("ВставкаИзделия", it["id"], SB[s], q, ct)

# продажи / позиции / возвраты (хронологически)
client_disc = {i+1: r[3] for i, r in enumerate(T["Клиент"])}
sale_dates = sorted(D(2026,8,20) + dt.timedelta(days=rng.randrange(0, 122)) for _ in range(15))
sellers = [3,4,5,3,4,5,6]
reasons = ["Выпал камень из вставки","Дефект замка","Брак пайки","Деформация изделия после носки","Трещина в основании вставки"]
pay = ["Банковская карта","Наличные","Банковская карта","СБП"]
last_day = D(2026,12,20)
for sd in sale_dates:
    cand = [i for i in items if not i["sold"] and i["avail"] <= sd]
    if not cand: continue
    k = min(len(cand), rng.choice([1,1,1,2,2,3]))
    chosen = rng.sample(cand, k)
    client = rng.choice([None, None, 1,2,3,4,5,6,7,8,9,10])
    disc = client_disc.get(client, 0)
    cheque = add("Продажа", client, rng.choice(sellers), sd, rng.choice(pay), 0)
    total = 0; pos_ids = []
    for it in chosen:
        price = int(round(it["sell"]*(1-disc/100.0)))
        pid = add("ПозицияПродажи", cheque, it["id"], price, disc)
        total += price; it["sold"] = True; it["pos"] = pid; it["price"] = price
        pos_ids.append(it)
    T["Продажа"][cheque-1][4] = total
    if rng.random() < 0.18:
        it = rng.choice(pos_ids)
        rd = sd + dt.timedelta(days=rng.randrange(2, 11))
        if rd <= last_day:
            add("Возврат", it["pos"], rng.choice([1,3,4,5]), rd, rng.choice(reasons), it["price"])
            it["sold"] = False; it["avail"] = rd   # изделие снова в наличии и может быть продано
# статусы
status = {}
for it in items:
    status[it["id"]] = "Продано" if it["sold"] else "В наличии"
reserve = [i for i in items if not i["sold"] and i["avail"] <= D(2026,12,1)][:2]
for it in reserve: status[it["id"]] = "Резерв"
for n, row in enumerate(T["Изделие"], 1): row[10] = status[n]

# ---------- ВЫВОД ----------
def lit(v):
    if v is None: return "NULL"
    if isinstance(v, dt.date): return "#%s#" % v.isoformat()
    if isinstance(v, str): return "'" + v.replace("'", "''") + "'"
    return repr(v) if isinstance(v, float) else str(v)

def write_access():
    with open(os.path.join(HERE, "schema_access.sql"), "w", encoding="utf-8-sig") as f:
        f.write("-- Схема БД «Ювелирный магазин» (Access SQL). Один оператор на строку.\n")
        f.write("\n".join(access_ddl()) + "\n")
    with open(os.path.join(HERE, "data_access.sql"), "w", encoding="utf-8-sig") as f:
        f.write("-- Тестовые данные. Один оператор на строку.\n")
        for t, cols, _ in SCHEMA:
            names = ", ".join("[%s]" % c for c, _t in cols)
            for n, row in enumerate(T[t], 1):
                f.write("INSERT INTO [%s] (%s) VALUES (%s)\n" % (t, names, ", ".join(lit(v) for v in [n] + row)))
    with open(os.path.join(HERE, "constraints_access.sql"), "w", encoding="utf-8-sig") as f:
        f.write("-- Связи (схема данных) и уникальный индекс для связи 1:1. Выполняется после загрузки данных.\n")
        f.write("\n".join(access_fk_ddl()) + "\n")

def write_sqlite():
    p = os.path.join(HERE, "jewelry_demo.sqlite")
    if os.path.exists(p): os.remove(p)
    c = sqlite3.connect(p)
    for s in sqlite_ddl(): c.execute(s)
    for t, cols, _ in SCHEMA:
        names = ", ".join("[%s]" % c_ for c_, _t in cols)
        for n, row in enumerate(T[t], 1):
            vals = [n] + [v.isoformat() if isinstance(v, dt.date) else v for v in row]
            c.execute("INSERT INTO [%s] (%s) VALUES (%s)" % (t, names, ",".join("?"*len(vals))), vals)
    c.commit(); c.close()

def write_csv():
    for t, cols, _ in SCHEMA:
        with open(os.path.join(HERE, "csv", t + ".csv"), "w", encoding="utf-8-sig", newline="") as f:
            w = csv.writer(f); w.writerow([c for c, _t in cols])
            for n, row in enumerate(T[t], 1):
                w.writerow([n] + ["" if v is None else (v.isoformat() if isinstance(v, dt.date) else v) for v in row])

write_access(); write_sqlite(); write_csv()
print({t: len(r) for t, r in T.items()})
