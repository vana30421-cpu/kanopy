#!/usr/bin/env python3
# Ручная проверка циклов без Flask: sqlite во временной папке.

import asyncio
import tempfile
from pathlib import Path

from kanopy import kanban, database


async def main():
	d = tempfile.mkdtemp()
	kanban.DB       = Path(d) / 'kan.db'
	kanban.DATABASE = str(kanban.DB)
	kanban.BACKUPS  = Path(d) / 'backups'
	await kanban.init()

	async with kanban.connect() as db:
		await db.execute("INSERT INTO users (id, username, password, created) VALUES (1, 'egor', 'x', '2026-12-28')")

	kanban.ACTOR.set({'id': 1, 'username': 'egor', 'is_admin': True})
	project = await kanban.project_save('BotFACTORY Creator')

	cycle = await kanban.cycle_save(project['id'], 'Неделя 1', '2026-12-28', '2027-01-03')
	assert cycle['name'] == 'Неделя 1' and cycle['ends'] == '2027-01-03', cycle
	print('цикл создан:', cycle)

	done = await kanban.task_create({'project_id': project['id'], 'title': 'сделано', 'status': 'done'})
	open_task = await kanban.task_create({'project_id': project['id'], 'title': 'в работе'})
	await kanban.task_update(open_task['id'], {'sprint': 'Неделя 1'})
	await kanban.task_update(done['id'], {'sprint': 'Неделя 1'})

	items = await kanban.cycles(project['id'])
	assert items[0]['total'] == 2 and items[0]['done'] == 1, items
	print('прогресс цикла:', items[0]['total'], 'задач, выполнено', items[0]['done'])

	await kanban.cycle_save(project['id'], 'Неделя 1', '2026-12-29', '2027-01-04')
	assert (await kanban.cycles(project['id']))[0]['starts'] == '2026-12-29'
	print('даты цикла обновлены без дубля')

	await kanban.cycle_delete(items[0]['id'])
	assert await kanban.cycles(project['id']) == []
	t = await kanban.task_get(open_task['id']) if hasattr(kanban, 'task_get') else None
	print('цикл удалён, задачи остались:', t['title'] if t else '(проверка через доску)')

	await database.pools_close()
	print('OK')


asyncio.run(main())
