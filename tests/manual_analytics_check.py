#!/usr/bin/env python3
# Ручная проверка аналитики без Flask: sqlite во временной папке.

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

	await kanban.task_create({'project_id': project['id'], 'title': 'в очереди', 'status': 'todo'})
	await kanban.task_create({'project_id': project['id'], 'title': 'в работе', 'status': 'doing'})
	old = await kanban.task_create({'project_id': project['id'], 'title': 'просрочена', 'status': 'todo', 'due': '2026-01-01T10:00'})
	await kanban.task_create({'project_id': project['id'], 'title': 'готова', 'status': 'done'})

	out = await kanban.analytics()
	row = out['projects'][0]
	assert row['tasks'] == 4 and row['todo'] == 2 and row['doing'] == 1 and row['done'] == 1, row
	assert row['overdue'] == 1, row
	assert out['total']['tasks'] == 4 and out['total']['overdue'] == 1, out['total']
	print('аналитика:', {k: row[k] for k in ('tasks', 'todo', 'doing', 'done', 'overdue', 'done7')})

	await database.pools_close()
	print('OK')


asyncio.run(main())
