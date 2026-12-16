"""
Все представления (контроллеры) приложения.
Защита от SQL-инъекций: пользовательский ввод никогда не склеивается
со строкой запроса — только параметризованные запросы (%s).
"""
from django.contrib.auth import authenticate, login, logout
from django.contrib.auth.decorators import login_required
from django.contrib import messages
from django.db import connection
from django.db.models import Q
from django.shortcuts import render, redirect
from decimal import Decimal, InvalidOperation
from datetime import date, datetime
from functools import reduce
import operator


from .models import Hotel, RoomCategory, Service, Client, Room, StaysManage


# Вход и выход
def login_view(request):
    if request.method == 'POST':
        user = authenticate(request,
                            username=request.POST.get('логин', ''),
                            password=request.POST.get('пароль', ''))
        if user is not None:
            login(request, user)
            return redirect('home')
        messages.error(request, 'Неверный логин или пароль')
    return render(request, 'ui/login.html')


def logout_view(request):
    logout(request)
    return redirect('login')


def admin_required(view):
    """Декоратор: страница доступна только администратору."""
    def wrapper(request, *args, **kwargs):
        if not request.user.is_staff:
            messages.error(request, 'Доступно только администратору')
            return redirect('home')
        return view(request, *args, **kwargs)
    return wrapper


@login_required
def home(request):
    return render(request, 'ui/home.html')


# Справочники (создание, просмотр, изменение, удаление)
DICTS = {
    'hotels': {
        'title': 'Гостиницы',
        'table': 'hotels',
        'fields': [('name', 'Название', 'text'), ('address', 'Адрес', 'text'),
                   ('phone', 'Телефон', 'text'), ('stars', 'Звёзды', 'int'),
                   ('floors', 'Этажей', 'int')],
        'user_fields': ['name', 'stars'],          # что видит обычный пользователь
        'search_fields': ['name'],
    },
    'categories': {
        'title': 'Категории номеров',
        'table': 'room_categories',
        'fields': [('name', 'Название', 'text'), ('description', 'Описание', 'text'),
                   ('price', 'Цена за ночь', 'decimal')],
        'user_fields': ['name', 'price'],
        'search_fields': ['name'],
    },
    'services': {
        'title': 'Услуги',
        'table': 'services',
        'fields': [('name', 'Название', 'text'), ('price', 'Цена', 'decimal')],
        'user_fields': ['name', 'price'],
        'search_fields': ['name'],
    },
    'clients': {
        'title': 'Клиенты',
        'table': 'clients',
        'fields': [('last_name', 'Фамилия', 'text'), ('first_name', 'Имя', 'text'),
                   ('middle_name', 'Отчество', 'text'), ('birth_date', 'Дата рождения', 'date'),
                   ('phone', 'Телефон', 'text'), ('email', 'Почта', 'text')],
        'user_fields': ['last_name', 'first_name', 'phone'],
        'search_fields': ['last_name', 'first_name', 'phone', 'email'],
    },
}



def _dict_cols(cfg, is_admin):
    """Видимые столбцы: администратору — все, пользователю — разрешённые."""
    names = [f[0] for f in cfg['fields']] if is_admin else cfg['user_fields']
    return [f for f in cfg['fields'] if f[0] in names]


@login_required
def dict_list(request, dict_name):
    cfg = DICTS[dict_name]
    cols = _dict_cols(cfg, request.user.is_staff)
    rows = []
    q = request.GET.get('q', '').strip()
    with connection.cursor() as cur:
        if q:
            like = '%' + q + '%'
            conds = ' OR '.join(f"{col}::text ILIKE %s" for col in cfg['search_fields'])
            cur.execute(f"SELECT id, {cfg['search_fields'][0]} FROM {cfg['table']} "
                        f"WHERE {conds} ORDER BY id LIMIT 200",
                        [like] * len(cfg['search_fields']))
        else:
            cur.execute(f"SELECT id, {cfg['search_fields'][0]} FROM {cfg['table']} ORDER BY id LIMIT 200")
        ids = [(r[0], r[1]) for r in cur.fetchall()]
    # строки готовим к выводу: заранее собираем видимые ячейки
    model = {'hotels': Hotel, 'categories': RoomCategory,
             'services': Service, 'clients': Client}[dict_name]
    found = {o.id: o for o in model.objects.filter(id__in=[i for i, _ in ids])}
    rows = []
    for i, _ in ids:
        o = found.get(i)
        if o:
            rows.append({'id': o.id,
                         'cells': [getattr(o, c[0]) for c in cols]})
    return render(request, 'ui/dict_list.html', {
        'cfg': cfg, 'cols': cols, 'rows': rows, 'dict_name': dict_name,
        'q': q, 'can_edit': request.user.is_staff,
    })



def _convert(kind, value, label, errors):
    """Преобразование значения формы по типу поля (защита от неверных данных)."""
    value = (value or '').strip()
    if not value:
        errors.append(f'Поле «{label}» не заполнено')
        return None
    try:
        if kind == 'int':
            return int(value)
        if kind == 'decimal':
            return str(Decimal(value.replace(',', '.')))
        if kind == 'date':
            return str(datetime.strptime(value, '%Y-%m-%d').date())
        return value
    except (ValueError, InvalidOperation):
        errors.append(f'Поле «{label}» заполнено неверно (нужен тип: '
                      f'{"целое число" if kind == "int" else "число" if kind == "decimal" else "дата в формате ГГГГ-ММ-ДД"})')
        return None


@admin_required
def dict_form(request, dict_name, pk=None):
    cfg = DICTS[dict_name]
    values = {n: '' for n, _, _ in cfg['fields']}
    if pk:  # изменение: читаем текущие значения
        with connection.cursor() as cur:
            cur.execute(f'SELECT * FROM {cfg["table"]} WHERE id = %s', [pk])
            row = cur.fetchone()
        if not row:
            messages.error(request, 'Запись не найдена')
            return redirect(dict_name)
        cols = [d[0] for d in cur.description]
        cur_values = dict(zip(cols, row))
        values = {n: ('' if cur_values[n] is None else str(cur_values[n]))
                  for n, _, _ in cfg['fields']}

    if request.method == 'POST':
        errors = []
        for name, label, kind in cfg['fields']:
            values[name] = _convert(kind, request.POST.get(name, ''), label, errors)
        if not errors:
            if pk:  # изменение
                sets = ', '.join(f'{n} = %s' for n, _, _ in cfg['fields'])
                with connection.cursor() as cur:
                    cur.execute(f'UPDATE {cfg["table"]} SET {sets} WHERE id = %s',
                                [values[n] for n, _, _ in cfg['fields']] + [pk])
                messages.success(request, 'Запись изменена')
            else:  # добавление
                cols_sql = ', '.join(n for n, _, _ in cfg['fields'])
                marks = ', '.join('%s' for _ in cfg['fields'])
                with connection.cursor() as cur:
                    cur.execute(f'INSERT INTO {cfg["table"]} ({cols_sql}) VALUES ({marks}) RETURNING id',
                                [values[n] for n, _, _ in cfg['fields']])
                    cur.fetchone()
                messages.success(request, 'Запись добавлена')
            return redirect(dict_name)
        for e in errors:
            messages.error(request, e)

    # подготовленные поля для шаблона: (имя, подпись, тип, текущее значение)
    fitems = [(n, l, k, values.get(n, '')) for n, l, k in cfg['fields']]
    return render(request, 'ui/dict_form.html', {
        'cfg': cfg, 'fitems': fitems, 'dict_name': dict_name, 'pk': pk,
    })


@admin_required
def dict_delete(request, dict_name, pk):
    cfg = DICTS[dict_name]
    if request.method == 'POST':
        try:
            with connection.cursor() as cur:
                cur.execute(f'DELETE FROM {cfg["table"]} WHERE id = %s', [pk])
            messages.success(request, 'Запись удалена')
        except Exception as e:
            messages.error(request, 'Удалить не удалось: ' + str(e).split('\n')[0])
        return redirect(dict_name)
    # подтверждение
    with connection.cursor() as cur:
        cur.execute(f'SELECT {cfg["search_fields"][0]} FROM {cfg["table"]} WHERE id = %s', [pk])
        row = cur.fetchone()
    if not row:
        return redirect(dict_name)
    return render(request, 'ui/dict_delete.html',
                  {'cfg': cfg, 'pk': pk, 'name': row[0], 'dict_name': dict_name})


# Сложная форма один ко многим: гостиница -> её номера
@login_required
def rooms(request):
    hotels = Hotel.objects.order_by('id')
    hotel_id = request.GET.get('отель') or (hotels[0].id if hotels else None)
    rows = []
    if hotel_id:
        with connection.cursor() as cur:
            cur.execute("""
                SELECT r.room_number, r.floor, r.beds, rc.name, rc.price,
                       (SELECT count(*) FROM stays s WHERE s.room_id = r.id)
                FROM rooms r
                JOIN room_categories rc ON rc.id = r.category_id
                WHERE r.hotel_id = %s
                ORDER BY r.floor, r.room_number
            """, [hotel_id])
            rows = cur.fetchall()
    return render(request, 'ui/rooms.html', {
        'hotels': hotels, 'hotel_id': int(hotel_id) if hotel_id else None, 'rows': rows,
    })


# Отчёты — вызовы хранимых функций из темы 7
def _hotels_choices():
    return Hotel.objects.order_by('name')


def _clients_choices(q=''):
    """Клиенты для выпадающих списков; q — слова: ФИО и/или фрагмент телефона."""
    qs = Client.objects.order_by('last_name', 'first_name', 'id')
    words = q.split()                       # 'Смирнов 192' -> ['Смирнов', '192']
    if words:
        # каждое слово должно найтись хотя бы в одном из полей (И по словам, ИЛИ по полям)
        from functools import reduce
        import operator
        conditions = []
        for w in words:
            conditions.append(Q(last_name__icontains=w) | Q(first_name__icontains=w)
                              | Q(phone__icontains=w) | Q(email__icontains=w))
        qs = qs.filter(reduce(operator.and_, conditions))
    return qs[:500]


def _categories_choices():
    return RoomCategory.objects.order_by('id')


def _table(headers, rows):
    return {'headers': headers, 'rows': rows}


@login_required
def reports(request):
    """Пять отчётов = пять хранимых функций. Выбор отчёта — кнопкой."""
    num = request.GET.get('отчёт') or request.POST.get('отчёт') or ''
    result, error = None, None
    try:
        if num == '1':  # fn_stay_total
            sid = int(request.POST.get('проживание', '0') or 0)
            with connection.cursor() as cur:
                cur.execute('SELECT * FROM fn_stay_total(%s)', [sid])
                row = cur.fetchone()
            if row:
                result = _table(['Стоимость проживания', 'Стоимость услуг', 'Итого'], [row])
            else:
                error = 'Проживание с таким номером не найдено'
        elif num == '2':  # fn_hotel_revenue
            hid = int(request.POST.get('отель', '0') or 0)
            d1, d2 = request.POST.get('с', ''), request.POST.get('по', '')
            with connection.cursor() as cur:
                cur.execute('SELECT fn_hotel_revenue(%s, %s, %s)', [hid, d1, d2])
                result = _table(['Выручка за период'], [cur.fetchone()])
        elif num == '3':  # fn_client_bookings
            cid = int(request.POST.get('клиент', '0') or 0)
            with connection.cursor() as cur:
                cur.execute('SELECT * FROM fn_client_bookings(%s)', [cid])
                result = _table(['Номер брони', 'Заезд', 'Выезд', 'Статус', 'Предоплата'],
                                cur.fetchall())
        elif num == '4':  # fn_expensive_stays
            s = request.POST.get('сумма', '0')
            d1, d2 = request.POST.get('с', ''), request.POST.get('по', '')
            with connection.cursor() as cur:
                cur.execute('SELECT * FROM fn_expensive_stays(%s, %s, %s)', [s, d1, d2])
                result = _table(['Номер', 'Клиент', 'Гостиница', 'Заезд', 'Ночей', 'Стоимость'],
                                cur.fetchall())
        elif num == '5':  # fn_first_free_room
            cat = int(request.POST.get('категория', '0') or 0)
            d1, d2 = request.POST.get('с', ''), request.POST.get('по', '')
            with connection.cursor() as cur:
                cur.execute('SELECT fn_first_free_room(%s, %s, %s)', [cat, d1, d2])
                row = cur.fetchone()
            result = _table(['Номер свободного номера'], [row])
    except Exception as e:
        error = str(e).split('\n')[0]

    client_q = request.GET.get('клиент_поиск', '').strip()
    return render(request, 'ui/reports.html', {
        'num': num, 'result': result, 'error': error, 'client_q': client_q,
        'hotels': _hotels_choices(), 'clients': _clients_choices(client_q),
        'categories': _categories_choices(),
        'today': date.today().isoformat(),
    })


# Ввод данных через представление v_stays_manage
@login_required
def stays(request):
    q = request.GET.get('q', '').strip()
    rows = StaysManage.objects.order_by('-stay_id')
    if q:
        # поиск по словам: каждое слово должно найтись в ФИО клиента или номере комнаты
        # (срез [:50] делается ПОСЛЕ фильтров — Django запрещает фильтровать срез)
        for w in q.split():
            rows = rows.filter(Q(client_name__icontains=w)
                             | Q(room_number__icontains=w))
    rows = rows[:50]

    # каскад: гостиница + категория -> список показывает только подходящие номера
    hotel_id = request.GET.get('отель') or ''
    cat_filter = request.GET.get('категория') or ''
    rooms = Room.objects.order_by('id')
    if hotel_id:
        rooms = rooms.filter(hotel_id=int(hotel_id))
    if cat_filter:
        rooms = rooms.filter(category_id=int(cat_filter))
    hotels = Hotel.objects.order_by('name')

    # фильтр списка клиентов — свой параметр, независим от таблицы снизу
    client_q = request.GET.get('клиент_поиск', '').strip()
    # выбранный клиент: сохраняется при перезагрузке страницы фильтрами
    selected_client = request.GET.get('клиент', '').strip()
    # если выбранного клиента нет в отфильтрованном списке — добавляем его первым,
    # чтобы выбор никогда не «терялся» при перезагрузке страницы
    clients = list(_clients_choices(client_q))
    if selected_client and not any(str(c.id) == selected_client for c in clients):
        chosen = Client.objects.get(id=int(selected_client))
        clients = [chosen] + clients

    if request.method == 'POST':
        try:
            check_in = request.POST.get('заезд', '')
            check_out = request.POST.get('выезд', '')
            client_id = int(request.POST.get('клиент', '0'))
            category_id = int(request.POST.get('категория', '0'))
            room_id = int(request.POST.get('номер', '0'))
            guests = int(request.POST.get('гостей', '1'))
            status = request.POST.get('оплата', 'Не оплачено')
            # цену категории берём из таблицы — в форме её вводить не нужно
            price = RoomCategory.objects.get(id=category_id).price
            # проверка соответствия: номер должен относиться к выбранной категории
            room = Room.objects.get(id=room_id)
            if str(room.category_id) != str(category_id):
                raise ValueError('Выбранный номер не относится к выбранной категории')
            with connection.cursor() as cur:
                cur.execute("""
                    INSERT INTO v_stays_manage
                        (check_in, check_out, payment_status, client_id,
                         category_id, guests, room_id, category_price)
                    VALUES (%s, %s, %s, %s, %s, %s, %s, %s)
                """, [check_in, check_out, status, client_id, category_id, guests, room_id, price])
            messages.success(request, 'Заселение выполнено: созданы бронь и проживание')
        except Exception as e:
            messages.error(request, str(e).split('\n')[0])
        return redirect('stays')

    return render(request, 'ui/stays.html', {
        'rows': rows, 'q': q, 'clients': clients,
        'client_q': client_q, 'selected_client': selected_client,
        'categories': _categories_choices(), 'rooms': rooms,
        'hotels': hotels, 'hotel_id': int(hotel_id) if hotel_id else None,
        'cat_filter': int(cat_filter) if cat_filter else None,
        'today': date.today().isoformat(),
    })



@login_required
def stay_edit(request, booking_id):
    obj = StaysManage.objects.filter(booking_id=booking_id).first()
    if not obj:
        messages.error(request, 'Проживание не найдено')
        return redirect('stays')
    if request.method == 'POST':
        try:
            with connection.cursor() as cur:
                cur.execute("""
                    UPDATE v_stays_manage
                    SET check_in = %s, check_out = %s, payment_status = %s
                    WHERE booking_id = %s
                """, [request.POST.get('заезд'), request.POST.get('выезд'),
                      request.POST.get('оплата'), booking_id])
            messages.success(request, 'Изменения сохранены (в обеих таблицах)')
        except Exception as e:
            messages.error(request, str(e).split('\n')[0])
        return redirect('stays')
    return render(request, 'ui/stay_edit.html', {'obj': obj})


@login_required
def stay_delete(request, booking_id):
    if request.method == 'POST':
        try:
            with connection.cursor() as cur:
                cur.execute('DELETE FROM v_stays_manage WHERE booking_id = %s', [booking_id])
            messages.success(request, 'Проживание и бронь удалены')
        except Exception as e:
            messages.error(request, str(e).split('\n')[0])
        return redirect('stays')
    return redirect('stays')


# Поиск по соединению таблиц (защищён от SQL-инъекций)
@login_required
def search(request):
    q = request.GET.get('q', '').strip()
    rows = []
    if q:
        # поиск по словам: 'Смирнов 817' -> ['Смирнов', '817'];
        # каждое слово должно найтись хотя бы в одном из полей клиента
        conditions, params = [], []
        for w in q.split():
            w_like = '%' + w + '%'
            conditions.append("(c.last_name ILIKE %s OR c.first_name ILIKE %s "
                              "OR c.phone ILIKE %s OR c.email ILIKE %s)")
            params += [w_like, w_like, w_like, w_like]
        where = ' AND '.join(conditions)   # только заполнители %s, ввод — параметрами
        with connection.cursor() as cur:
            cur.execute(f"""
                SELECT c.last_name || ' ' || c.first_name, b.id, b.status, b.check_in,
                       b.check_out, r.room_number, h.name, s.total_cost
                FROM clients c
                JOIN bookings b ON b.client_id = c.id
                LEFT JOIN stays s ON s.booking_id = b.id
                LEFT JOIN rooms r ON r.id = s.room_id
                LEFT JOIN hotels h ON h.id = r.hotel_id
                WHERE {where}
                ORDER BY b.check_in DESC
                LIMIT 100
            """, params)
            rows = cur.fetchall()
    return render(request, 'ui/search.html', {'q': q, 'rows': rows})

# Код для демонстрации инъекции
'''@login_required
def search(request):
    q = request.GET.get('q', '').strip()
    rows = []
    if q:
        like = '%' + q + '%'
        with connection.cursor() as cur:
            # УЯЗВИМОСТЬ: склейка без параметров  стековые запросы ---
            cur.execute("SELECT c.last_name || ' ' || c.first_name, b.id, b.status, b.check_in, "
                        "b.check_out, r.room_number, h.name, s.total_cost "
                        "FROM clients c "
                        "JOIN bookings b ON b.client_id = c.id "
                        "LEFT JOIN stays s ON s.booking_id = b.id "
                        "LEFT JOIN rooms r ON r.id = s.room_id "
                        "LEFT JOIN hotels h ON h.id = r.hotel_id "
                        "WHERE c.last_name ILIKE '" + like + "' "
                        "ORDER BY b.check_in DESC LIMIT 100")
            try:
                rows = cur.fetchall()
            except Exception:
                rows = []     # последний оператор не вернул строк — страница «нормальная»
    return render(request, 'ui/search.html', {'q': q, 'rows': rows})'''

# через админа создаём нового клиента, через портье меняем его данные, инъекция в том, что у портье не должно быть доступа к клиентам и тем более правки их
''' '; UPDATE clients SET email='взломано@зло.ру', phone='666-000-00-01' WHERE last_name='Секретный'; -- '''

# через портье получаем информацию о клентах, которая скрыта от него
'''' ' AND 1=2 UNION SELECT c.last_name || ' ' || c.first_name || ' | тел: ' || c.phone || ' | почта: ' || COALESCE(c.email,'—') || ' | род.: ' || COALESCE(c.birth_date::text,'—'), NULL, NULL, NULL, NULL, NULL, NULL, NULL FROM clients c LIMIT 30 --'''