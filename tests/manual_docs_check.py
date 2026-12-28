#!/usr/bin/env python3
# Ручная проверка документов без Flask: sqlite во временной папке.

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

	doc = await kanban.doc_save(None, 'Правила заработка', 'Текст правил', project['id'])
	assert doc['title'] == 'Правила заработка' and doc['owner'] == 'egor', doc
	print('документ создан:', doc['id'], doc['title'])

	await kanban.doc_save(None, 'Заметка без проекта', 'просто текст', None)
	items = await kanban.docs(project['id'])
	assert len(items) == 1 and items[0]['preview'].startswith('Текст'), items
	print('фильтр по проекту работает, в списке:', len(items))

	assert len(await kanban.docs(None, 'Заметка')) == 1
	print('поиск по тексту работает')

	await kanban.doc_save(doc['id'], 'Правила заработка v2', 'Новый текст', project['id'])
	one = await kanban.doc_get(doc['id'])
	assert one['title'].endswith('v2') and one['body'] == 'Новый текст', one
	print('правка сохраняется')

	await kanban.doc_delete(doc['id'])
	assert await kanban.docs(project['id']) == []
	print('удаление работает')

	try:
		await kanban.doc_save(None, '', 'x')
		raise AssertionError('пустой заголовок не должен сохраняться')
	except ValueError:
		print('пустой заголовок отклонён')

	await database.pools_close()
	print('OK')


asyncio.run(main())
