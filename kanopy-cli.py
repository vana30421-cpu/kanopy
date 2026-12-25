#!/usr/bin/env python3
"""kanopy-cli: управление kanopy из терминала. Один файл, только стандартная библиотека Python."""

import json
import re
import os
import sys
import urllib.error
import urllib.parse
import urllib.request

CONF = os.path.expanduser('~/.kanopy-cli.json')
STATUSES = {'todo': 'Сделать', 'doing': 'В работе', 'done': 'Готово'}
PRIO = ['нет', 'низкий', 'средний', 'высокий', 'срочно', 'сейчас']


def load_conf():
	return json.load(open(CONF)) if os.path.exists(CONF) else {}


def save_conf(c):
	with open(CONF, 'w') as f:
		json.dump(c, f)
	os.chmod(CONF, 0o600)


def req(method, path, body=None, conf=None):
	conf = conf or load_conf()
	url = conf['url'].rstrip('/') + path
	data = json.dumps(body).encode() if body is not None else None
	r = urllib.request.Request(url, data=data, method=method)
	r.add_header('Content-Type', 'application/json')
	r.add_header('Origin', conf['url'].rstrip('/'))
	if conf.get('cookie'):
		r.add_header('Cookie', conf['cookie'])
	try:
		with urllib.request.urlopen(r, timeout=30) as resp:
			jars = [h.split(';')[0] for h in (resp.headers.get_all('Set-Cookie') or []) if h.split(';')[0].split('=')[0] in ('kb_session', 'kb_device')]
			if jars:
				have = dict(x.split('=', 1) for x in (conf.get('cookie') or '').split('; ') if '=' in x)
				for j in jars:
					k, v = j.split('=', 1)
					have[k] = v
				conf['cookie'] = '; '.join('%s=%s' % kv for kv in have.items())
				save_conf(conf)
			raw = resp.read().decode()
			return json.loads(raw) if raw.strip() else {}
	except urllib.error.HTTPError as e:
		msg = e.read().decode()
		try:
			msg = json.loads(msg).get('error') or msg
		except Exception:
			pass
		die('Ошибка %s: %s' % (e.code, msg))


def die(msg):
	print(msg, file=sys.stderr)
	sys.exit(1)


def arg(args, name, default=None):
	if name in args:
		i = args.index(name)
		return args[i + 1] if i + 1 < len(args) else default
	return default


def has(args, name):
	return name in args


def find_project(ref):
	projects = req('GET', '/api/projects').get('projects', [])
	if not ref:
		for p in projects:
			if (p.get('title') or '').lower() == 'inbox':
				return p
		if projects:
			return projects[0]
		die('Нет ни одного проекта. Создай проект в веб-версии.')
	for p in projects:
		if str(p['id']) == str(ref) or (p.get('title') or '').lower() == ref.lower():
			return p
	die('Проект не найден: %s' % ref)


def cmd_login(args):
	if len(args) < 3:
		die('Использование: kanopy-cli login <url> <логин> <пароль>')
	conf = {'url': args[0].rstrip('/')}
	out = req('POST', '/api/login', {'username': args[1], 'password': args[2]}, conf)
	save_conf(conf)
	print('Вошли как', out.get('username') or out.get('user', {}).get('username', args[1]))


def cmd_projects(args):
	for p in req('GET', '/api/projects').get('projects', []):
		print('%3d  %s%s' % (p['id'], '  ' * (p.get('path', '').count('/')), p.get('title') or p.get('path', '')))


def cmd_list(args):
	q = {}
	if has(args, '--status'):
		q['status'] = arg(args, '--status')
	if has(args, '--sprint'):
		q['sprint'] = arg(args, '--sprint')
	if has(args, '--my-day'):
		q['my_day'] = '1'
	if has(args, '--kind'):
		q['kind'] = arg(args, '--kind')
	path = '/api/tasks' + ('?' + urllib.parse.urlencode(q) if q else '')
	tasks = req('GET', path).get('tasks', [])
	max_id = max([t['id'] for t in tasks] or [0])
	rows = []
	for t in tasks:
		rows.append(t)
	for t in sorted(rows, key=lambda x: x['id']):
		print('#%-4d %-10s %-8s %s%s' % (t['id'], STATUSES.get(t.get('status'), t.get('status', '')), PRIO[t.get('priority') or 0] if (t.get('priority') or 0) < len(PRIO) else t.get('priority'), ('%s  ' % (t.get('project') or t.get('project_id'))), t.get('title', '')))
	if not rows:
		print('Задач нет')


def cmd_add(args):
	if not args:
		die('Использование: kanopy-cli add "Название" [--project X] [--priority 2] [--due 2026-12-25T14:30] [--description "..."]')
	proj = find_project(arg(args, '--project'))
	body = {'project_id': proj['id'], 'title': args[0]}
	if has(args, '--priority'):
		p = arg(args, '--priority')
		body['priority'] = PRIO.index(p) if p in PRIO else int(p)
	for k in ('due', 'description', 'labels', 'remind_at', 'sprint', 'kind'):
		if has(args, '--' + k):
			body[k] = arg(args, '--' + k)
	if has(args, '--my-day'):
		body['my_day'] = True
	if has(args, '--assignee'):
		body['assignees'] = [arg(args, '--assignee')]
	out = req('POST', '/api/tasks', body)
	t = out.get('task') or out
	print('Создана #%s: %s' % (t.get('id'), t.get('title')))


def cmd_show(args):
	if not args:
		die('Использование: kanopy-cli show <id>')
	out = req('GET', '/api/tasks/' + args[0])
	t = out.get('task') or out
	print('#%s %s' % (t.get('id'), t.get('title')))
	print('статус:', STATUSES.get(t.get('status'), t.get('status')), '| приоритет:', PRIO[t.get('priority') or 0] if (t.get('priority') or 0) < len(PRIO) else t.get('priority'), '| срок:', t.get('due') or 'нет')
	if t.get('description'):
		print('\n' + t['description'])
	for c in out.get('comments', []) or []:
		print('\n[%s] %s' % (c.get('author'), c.get('body')))


def cmd_move(args):
	if len(args) < 2:
		die('Использование: kanopy-cli move <id> <todo|doing|done>')
	st = args[1]
	if st not in STATUSES:
		die('Статус должен быть todo, doing или done')
	req('PATCH', '/api/tasks/' + args[0], {'status': st})
	print('#%s -> %s' % (args[0], STATUSES[st]))


def cmd_rm(args):
	if not args:
		die('Использование: kanopy-cli rm <id>')
	req('DELETE', '/api/tasks/' + args[0])
	print('#%s удалена' % args[0])


def cmd_comment(args):
	if len(args) < 2:
		die('Использование: kanopy-cli comment <id> "текст"')
	req('POST', '/api/tasks/%s/comments' % args[0], {'body': ' '.join(args[1:])})
	print('Комментарий добавлен')


def cmd_steps(args):
	'''kanopy-cli steps <id> | steps <id> add "текст" | steps <id> done N | steps <id> undo N | steps <id> rm N'''
	if not args:
		die('Использование: kanopy-cli steps <id> [add "текст" | done N | undo N | rm N]')
	tid = args[0]
	if len(args) < 2:
		out = req('GET', '/api/tasks/' + tid)
		t = out.get('task') or out
		md = t.get('description') or ''
		items = re.findall(r'^\s*[-*+]\s+\[([ xX])\]\s*(.*)$', md, re.M)
		for i, (mark, text) in enumerate(items):
			print('%d. [%s] %s' % (i, 'x' if mark != ' ' else ' ', text))
		if items:
			print('Готово: %d/%d' % (sum(1 for m, _ in items if m != ' '), len(items)))
		else:
			print('Шагов нет')
		return
	act = args[1]
	if act == 'add':
		req('POST', '/api/tasks/%s/checklist' % tid, {'text': ' '.join(args[2:])})
		print('Шаг добавлен')
	elif act in ('done', 'undo'):
		req('PATCH', '/api/tasks/%s/checklist/%s' % (tid, args[2]), {'checked': act == 'done'})
		print('Шаг %s' % ('отмечен' if act == 'done' else 'снят'))
	elif act == 'rm':
		req('DELETE', '/api/tasks/%s/checklist/%s' % (tid, args[2]))
		print('Шаг удалён')
	else:
		die('Неизвестное действие: ' + act)


def cmd_myday(args):
	'''kanopy-cli myday <id> [on|off] — без флага показать, с флагом переключить «Мой день».'''
	if not args:
		die('Использование: kanopy-cli myday <id> [on|off]')
	if len(args) > 1:
		req('PATCH', '/api/tasks/' + args[0], {'my_day': args[1] not in ('off', '0', 'false')})
		print('#%s мой день: %s' % (args[0], args[1]))
		return
	out = req('GET', '/api/tasks/' + args[0])
	t = out.get('task') or out
	print('#%s мой день: %s' % (t.get('id'), 'да' if t.get('my_day') else 'нет'))


def cmd_search(args):
	if not args:
		die('Использование: kanopy-cli search "слово"')
	out = req('GET', '/api/search?q=' + urllib.parse.quote(' '.join(args)))
	for t in out.get('results', []) or []:
		print('#%-4d %s  (%s)' % (t['id'], t['title'], t.get('project', '')))


def cmd_export(args):
	out = req('GET', '/api/export')
	path = args[0] if args else 'kanopy-export.json'
	with open(path, 'w') as f:
		json.dump(out, f, ensure_ascii=False, indent=1)
	print('Сохранено в', path)


def cmd_import(args):
	die('Импорт пока только через веб-версию (Настройки -> Данные)')


CMDS = {'login': cmd_login, 'projects': cmd_projects, 'list': cmd_list, 'add': cmd_add, 'show': cmd_show, 'move': cmd_move, 'done': lambda a: cmd_move([a[0], 'done']) if a else die('kanopy-cli done <id>'), 'rm': cmd_rm, 'comment': cmd_comment, 'steps': cmd_steps, 'myday': cmd_myday, 'search': cmd_search, 'export': cmd_export, 'import': cmd_import}


def main():
	if len(sys.argv) < 2 or sys.argv[1] in ('-h', '--help', 'help'):
		print('kanopy-cli: команды\n  login <url> <логин> <пароль>\n  projects\n  list [--status todo|doing|done] [--sprint NAME] [--my-day] [--kind task|bug]\n  add "Название" [--project X] [--priority 0-5] [--due YYYY-MM-DDTHH:MM] [--description "..."] [--sprint NAME] [--my-day] [--assignee USER] [--kind task|bug]\n  show <id>\n  move <id> <todo|doing|done>\n  done <id>\n  rm <id>\n  comment <id> "текст"\n  steps <id> [add "текст" | done N | undo N | rm N]\n  myday <id> [on|off]\n  search "слово"\n  export [file.json]')
		return
	cmd = sys.argv[1]
	if cmd not in CMDS:
		die('Неизвестная команда: %s (kanopy-cli help)' % cmd)
	CMDS[cmd](sys.argv[2:])


if __name__ == '__main__':
	main()
