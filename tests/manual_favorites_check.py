#!/usr/bin/env python3
# Ручная проверка избранного без Flask: sqlite во временной папке.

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
		await db.execute("INSERT INTO users (id, username, password, created) VALUES (2, 'sanya', 'x', '2026-12-28')")

	egor  = {'id': 1, 'username': 'egor', 'is_admin': True}
	sanya = {'id': 2, 'username': 'sanya', 'is_admin': False}
	kanban.ACTOR.set(egor)
	project = await kanban.project_save('Личный')
	task    = await kanban.task_create({'project_id': project['id'], 'title': 'Избранная задача'})

	assert (await kanban.favorite_toggle('task', task['id']))['favorite'] is True
	items = await kanban.favorites()
	assert [(i['kind'], i['title']) for i in items] == [('task', 'Избранная задача')], items
	print('задача в избранном:', items)

	assert (await kanban.favorite_toggle('project', project['id']))['favorite'] is True
	print('избранное:', await kanban.favorites())

	kanban.ACTOR.set(sanya)
	assert await kanban.favorites() == [], 'чужое избранное не должно быть видно'
	print('у второго пользователя пусто')

	kanban.ACTOR.set(egor)
	assert (await kanban.favorite_toggle('task', task['id']))['favorite'] is False
	assert len(await kanban.favorites()) == 1
	print('снятие звёздочки работает')

	await database.pools_close()
	print('OK')


asyncio.run(main())
