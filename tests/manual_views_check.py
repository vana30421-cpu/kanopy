#!/usr/bin/env python3
# Ручная проверка сохранённых видов без Flask: sqlite во временной папке.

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
	kanban.ACTOR.set(egor)

	await kanban.view_save('Мои важные', '@me важно')
	assert [v['name'] for v in await kanban.views()] == ['Мои важные']
	print('вид сохранён:', await kanban.views())

	await kanban.view_save('Мои важные', '@me важно !')
	one = await kanban.views()
	assert len(one) == 1 and one[0]['query'] == '@me важно !', one
	print('повторное сохранение заменило фильтр')

	kanban.ACTOR.set({'id': 2, 'username': 'sanya', 'is_admin': False})
	assert await kanban.views() == []
	print('чужой вид не виден')

	kanban.ACTOR.set(egor)
	await kanban.view_delete(one[0]['id'])
	assert await kanban.views() == []
	print('удаление работает')

	try:
		await kanban.view_save('', 'x')
		raise AssertionError('пустое имя не должно сохраняться')
	except ValueError:
		print('пустое имя отклонено')

	await database.pools_close()
	print('OK')


asyncio.run(main())
