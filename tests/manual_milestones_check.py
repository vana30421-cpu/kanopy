#!/usr/bin/env python3
# Ручная проверка вех без Flask: sqlite во временной папке.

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

	m = await kanban.milestone_save(project['id'], 'Запуск казино #28', '2026-12-30')
	assert m['name'] == 'Запуск казино #28' and m['done'] == 0, m
	print('веха создана:', m['name'], m['due'])

	items = await kanban.milestones(project['id'])
	assert len(items) == 1, items
	print('список вех проекта:', len(items))

	toggled = await kanban.milestone_toggle(m['id'])
	assert toggled['done'] == 1, toggled
	back = await kanban.milestone_toggle(m['id'])
	assert back['done'] == 0, back
	print('отметка и снятие отметки работают')

	again = await kanban.milestone_save(project['id'], 'Запуск казино #28', '2026-12-31')
	assert len(await kanban.milestones(project['id'])) == 1 and again['due'] == '2026-12-31', again
	print('повторное сохранение не плодит дубли')

	await kanban.milestone_delete(m['id'])
	assert await kanban.milestones(project['id']) == []
	print('удаление работает')

	await database.pools_close()
	print('OK')


asyncio.run(main())
