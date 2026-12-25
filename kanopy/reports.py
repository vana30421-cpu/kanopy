#!/usr/bin/env python3
# kanopy - Developed by acidvegas in Python (https://github.com/acidvegas)
# kanopy/reports.py
#
# Daily report of the board: what was done today, what is in progress, what is overdue, what is due today and this week, what was created today, and the day's activity.

import re
from datetime import date, datetime, timedelta, timezone
from zoneinfo import ZoneInfo

from . import kanban


PRIO_NAMES = ('нет', 'низкий', 'средний', 'высокий', 'срочно', 'сейчас')
FIELD_NAMES = {'status': 'статус', 'priority': 'приоритет', 'due': 'срок', 'title': 'название', 'created': 'создана', 'comment': 'комментарий', 'restored': 'восстановлена'}
STATUS_NAMES = {'todo': 'сделать', 'doing': 'в работе', 'done': 'готово'}


def _local(stamp, zone):
    '''Parse a UTC ISO stamp and return it in the board's timezone, or None.'''

    if not stamp:
        return None

    try:
        dt = datetime.fromisoformat(str(stamp).replace('Z', '+00:00'))
    except ValueError:
        return None

    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=timezone.utc)

    return dt.astimezone(zone)


def _prio(value):
    value = int(value or 0)
    return PRIO_NAMES[value] if 0 <= value < len(PRIO_NAMES) else str(value)


def _due_key(task):
    return (task.get('due') or '').replace(' ', 'T')[:16]


def _overdue(task, day, now_key):
    '''True when an open task's due date is already in the past. A date without a time is due by the end of that day.'''

    key = _due_key(task)
    if not key:
        return False
    if len(key) == 10:
        return key < day
    return key < now_key


def _md_line(task):
    '''One line for a task in a list.'''

    bits = [f"#{task['id']} **{task['title']}**", task['project']]
    if task['priority']:
        bits.append('приоритет: ' + _prio(task['priority']))
    if task.get('due'):
        bits.append('срок: ' + task['due'].replace('T', ' '))
    if task.get('done_at'):
        bits.append('закрыта: ' + task['done_at'])
    return '- ' + ' · '.join(b for b in bits if b)


def build_markdown(rep):
    '''Return the whole report as Markdown text.'''

    lines = []
    add = lines.append
    c = rep['counts']
    add(f"# Отчёт за день · {rep['day_ru']}")
    add('')
    add(f"Обновлено: {rep['generated']} ({rep['tz']}). Отчёт обновляется сам каждые {rep['refresh_min']} минут, без перезагрузки страницы.")
    add('')
    add('## Сводка')
    add('')
    add(f"- Всего задач на доске: {c['total']}")
    add(f"- Сделать: {c['todo']} · В работе: {c['doing']} · Готово: {c['done']}")
    add(f"- Сделано сегодня: {c['done_today']} · Создано сегодня: {c['created_today']}")
    add(f"- Просрочено: {c['overdue']} · На сегодня: {c['due_today']} · На ближайшую неделю: {c['week']}")
    add('')
    add('## По проектам')
    add('')
    if rep['projects']:
        add('| Проект | Сделано сегодня | В работе | Сделать | Просрочено |')
        add('| --- | ---: | ---: | ---: | ---: |')
        for p in rep['projects']:
            add(f"| {p['path']} | {p['done_today']} | {p['doing']} | {p['todo']} | {p['overdue']} |")
    else:
        add('- задач нет')
    add('')

    add(f"## Доходы и балансы за день")
    add('')
    if rep.get('finance'):
        add(rep['finance'].strip())
        add('')
        if rep.get('finance_updated'):
            add(f"_Обновлено: {rep['finance_updated']}_")
        add('')
    else:
        add('- пока нет данных: балансы и заработок ещё не внесены')
        add('')

    return '\n'.join(lines)


async def daily_report(day: str = None) -> dict:
    '''
    Build the daily report of the board for one day (the board's timezone, default today).

    :param day: YYYY-MM-DD or None for today
    '''

    conf = await kanban.setting_values()
    zone = ZoneInfo(conf.get('timezone') or 'UTC')
    now = datetime.now(zone)

    if day:
        try:
            date.fromisoformat(day)
        except ValueError:
            raise ValueError('day must look like YYYY-MM-DD')
    else:
        day = now.strftime('%Y-%m-%d')

    day_start = day
    week_end = (date.fromisoformat(day) + timedelta(days=7)).isoformat()
    now_key = now.strftime('%Y-%m-%dT%H:%M')

    async with kanban.connect() as db:
        names = await kanban.paths(db)
        rows = [dict(r) for r in await db.execute('SELECT id, project_id, title, status, priority, due, done_at, created, updated, sprint, kind FROM tasks WHERE archived = 0')]
        events = [dict(r) for r in await db.execute('SELECT e.at, e.actor, e.agent, e.field, e.old, e.new, t.id AS task_id, t.title FROM task_events e JOIN tasks t ON t.id = e.task_id ORDER BY e.id DESC LIMIT 5000')]
        comments = [dict(r) for r in await db.execute('SELECT c.created, c.author, c.body, t.id AS task_id, t.title FROM comments c JOIN tasks t ON t.id = c.task_id ORDER BY c.id DESC LIMIT 2000')]

    def item(t):
        return {'id': t['id'], 'title': t['title'], 'project': names.get(t['project_id'], ''), 'project_id': t['project_id'], 'status': t['status'], 'priority': t['priority'] or 0, 'due': t['due'], 'done_at': None, 'created_at': None, 'sprint': t.get('sprint') or '', 'kind': t.get('kind') or 'task', 'assignees': []}

    rows.sort(key=lambda t: (t.get('due') or '9999', t.get('priority') if t.get('priority') is not None else 0))
    open_rows = [t for t in rows if t['status'] != 'done']
    doing = [item(t) for t in open_rows if t['status'] == 'doing']
    todo = [item(t) for t in open_rows if t['status'] == 'todo']
    overdue = [item(t) for t in open_rows if _overdue(t, day, now_key)]
    overdue.sort(key=lambda t: _due_key(t))
    due_today = [item(t) for t in open_rows if (t.get('due') or '')[:10] == day]
    week = [item(t) for t in open_rows if day < (t.get('due') or '')[:10] <= week_end]

    done_today = []
    for t in rows:
        if t['status'] == 'done':
            loc = _local(t.get('done_at') or t.get('updated'), zone)
            if loc and loc.strftime('%Y-%m-%d') == day:
                d = item(t)
                d['done_at'] = loc.strftime('%H:%M')
                done_today.append((loc, d))
    done_today.sort(key=lambda pair: pair[0], reverse=True)
    done_today = [d for _, d in done_today]

    created_today = []
    for t in rows:
        loc = _local(t.get('created'), zone)
        if loc and loc.strftime('%Y-%m-%d') == day:
            d = item(t)
            d['created_at'] = loc.strftime('%H:%M')
            created_today.append((loc, d))
    created_today.sort(key=lambda pair: pair[0], reverse=True)
    created_today = [d for _, d in created_today]

    activity = []
    for e in events:
        loc = _local(e['at'], zone)
        if not loc or loc.strftime('%Y-%m-%d') != day:
            continue
        if e['field'] == 'status':
            text = f"{STATUS_NAMES.get(e['old'] or '', e['old'] or '')} → {STATUS_NAMES.get(e['new'] or '', e['new'] or '')}"
        elif e['field'] == 'priority':
            text = f"{_prio(e['old'])} → {_prio(e['new'])}"
        elif e['field'] == 'comment':
            text = 'комментарий'
        elif e['field'] == 'created':
            text = 'задача создана'
        elif e['field'] == 'due':
            text = f"срок {e['old'] or 'нет'} → {e['new'] or 'нет'}"
        elif e['field'] == 'title':
            text = 'название изменено'
        elif e['field'] in FIELD_NAMES:
            text = FIELD_NAMES[e['field']]
        else:
            continue
        activity.append({'at': loc.strftime('%H:%M'), 'actor': e['actor'] or 'system', 'task_id': e['task_id'], 'title': e['title'], 'field': e['field'], 'text': text})

    comments_today = []
    for c in comments:
        loc = _local(c['created'], zone)
        if loc and loc.strftime('%Y-%m-%d') == day:
            body = ' '.join((c['body'] or '').split())
            comments_today.append({'at': loc.strftime('%H:%M'), 'author': c['author'], 'task_id': c['task_id'], 'title': c['title'], 'body': body[:300]})

    by_project = {}
    for t in rows:
        path = names.get(t['project_id'], '—')
        p = by_project.setdefault(path, {'path': path, 'done_today': 0, 'doing': 0, 'todo': 0, 'overdue': 0, 'open': 0})
        if t['status'] == 'done':
            loc = _local(t.get('done_at') or t.get('updated'), zone)
            if loc and loc.strftime('%Y-%m-%d') == day:
                p['done_today'] += 1
        else:
            p['open'] += 1
            p[t['status']] += 1
            if _overdue(t, day, now_key):
                p['overdue'] += 1

    projects = sorted(by_project.values(), key=lambda p: (-p['open'] - p['done_today'], p['path']))

    # ---- yesterday: what was closed and what income was booked ----
    prev_day = (date.fromisoformat(day) - timedelta(days=1)).isoformat()
    done_yesterday = []
    for t in rows:
        if t['status'] == 'done':
            loc = _local(t.get('done_at') or t.get('updated'), zone)
            if loc and loc.strftime('%Y-%m-%d') == prev_day:
                d = item(t)
                d['done_at'] = loc.strftime('%H:%M')
                done_yesterday.append((loc, d))
    done_yesterday.sort(key=lambda pair: pair[0], reverse=True)
    done_yesterday = [d for _, d in done_yesterday]

    sprints = {}
    for t in rows:
        name = t.get('sprint') or 'Без спринта'
        s = sprints.setdefault(name, {'name': name, 'total': 0, 'done': 0, 'doing': 0, 'todo': 0})
        s['total'] += 1
        s[t['status']] = s.get(t['status'], 0) + 1
    sprint_list = sorted(sprints.values(), key=lambda s: (s['name'] == 'Без спринта', s['name']))

    # assignees for every task the panel shows
    shown = {d['id'] for d in [*done_today, *done_yesterday, *doing, *todo, *overdue, *due_today, *week]}
    if shown:
        async with kanban.connect() as db:
            marks = ','.join('?' * len(shown))
            for r in await db.execute(f'SELECT a.task_id, u.username FROM task_assignees a JOIN users u ON u.id = a.user_id WHERE a.task_id IN ({marks}) ORDER BY u.username', tuple(shown)):
                for pool in (done_today, done_yesterday, doing, todo, overdue, due_today, week):
                    for d in pool:
                        if d['id'] == r['task_id'] and r['username'] not in d['assignees']:
                            d['assignees'].append(r['username'])

    rep = {
        'day': day,
        'prev_day': prev_day,
        'prev_day_ru': datetime.strptime(prev_day, '%Y-%m-%d').strftime('%d.%m.%Y'),
        'done_yesterday': done_yesterday,
        'sprints': sprint_list,
        'day_ru': datetime.strptime(day, '%Y-%m-%d').strftime('%d.%m.%Y'),
        'generated': now.strftime('%d.%m.%Y %H:%M:%S'),
        'tz': str(zone),
        'refresh_min': 15,
        'counts': {
            'total': len(rows),
            'todo': len(todo),
            'doing': len(doing),
            'done': len([t for t in rows if t['status'] == 'done']),
            'done_today': len(done_today),
            'created_today': len(created_today),
            'overdue': len(overdue),
            'due_today': len(due_today),
            'week': len(week),
        },
        'projects': projects,
        'done_today': done_today,
        'doing': doing,
        'overdue': overdue,
        'due_today': due_today,
        'week': week,
        'created_today': created_today,
        'activity': activity,
        'comments': comments_today,
    }
    rep['finance'] = ''
    rep['finance_updated'] = ''
    rep['income_yesterday'] = None # None = no record for yesterday, show 0 with "нет данных"
    rep['income_yesterday_note'] = ''
    try:
        async with kanban.connect() as db:
            row = (await db.execute('SELECT body, updated FROM daily_finance WHERE day = ?', (day,))).fetchone()
            if row:
                rep['finance'] = row['body'] or ''
                rep['finance_updated'] = row['updated'] or ''
            prev = (await db.execute('SELECT body, updated FROM daily_finance WHERE day = ?', (prev_day,))).fetchone()
            if prev:
                body = prev['body'] or ''
                numbers = [float(x.replace(',', '.')) for x in re.findall(r'-?\d[\d\s]*(?:[.,]\d+)?', body)]
                rep['income_yesterday'] = round(sum(numbers), 2) if numbers else 0.0
                rep['income_yesterday_note'] = body.strip()[:300]
    except Exception:
        pass
    rep['markdown'] = build_markdown(rep)
    return rep


async def finance_save(day: str, body: str) -> dict:
    '''Save the income and balances block (Markdown) for one day.'''

    if day:
        try:
            date.fromisoformat(day)
        except ValueError:
            raise ValueError('day must look like YYYY-MM-DD')
    else:
        conf = await kanban.setting_values()
        day = datetime.now(ZoneInfo(conf.get('timezone') or 'UTC')).strftime('%Y-%m-%d')
    stamp = datetime.now(ZoneInfo((await kanban.setting_values()).get('timezone') or 'UTC')).strftime('%d.%m.%Y %H:%M:%S')
    async with kanban.connect() as db:
        await db.execute('INSERT INTO daily_finance (day, body, updated) VALUES (?, ?, ?) ON CONFLICT (day) DO UPDATE SET body = excluded.body, updated = excluded.updated', (day, body or '', stamp))
    return {'ok': True, 'day': day, 'updated': stamp}
