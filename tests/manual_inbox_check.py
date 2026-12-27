#!/usr/bin/env python3
# Ручная проверка Inbox без Flask: sqlite во временной папке.

import asyncio
import tempfile
from pathlib import Path

from kanopy import accounts, kanban, database


async def main():
	d = tempfile.mkdtemp()
	kanban.DB       = Path(d) / 'kan.db'
	kanban.DATABASE = str(kanban.DB)
	kanban.BACKUPS  = Path(d) / 'backups'
	await kanban.init()

	async with kanban.connect() as db:
		await db.execute("INSERT INTO users (id, username, password, created) VALUES (1, 'egor', 'x', '2026-12-28')")
		await db.execute("INSERT INTO notifications (id, user_id, kind, actor, text, created, read) VALUES (1, 1, 'mention', 'egor', 'тест', '2026-12-28T00:00:00', 0)")

	user = {'id': 1, 'username': 'egor', 'is_admin': True}
	kanban.ACTOR.set(user)

	data = await accounts.notifications(user)
	assert data['unread'] == 1 and data['notifications'][0]['id'] == 1, data
	print('непрочитанное на месте:', data['unread'])

	await accounts.notifications_snooze(user, [1], '2099-01-01T00:00:00.000Z')
	data = await accounts.notifications(user)
	assert data['notifications'][0]['snooze_until'] == '2099-01-01T00:00:00.000Z', data
	print('отложено до:', data['notifications'][0]['snooze_until'])

	await accounts.notifications_snooze(user, [1], '')
	data = await accounts.notifications(user)
	assert not data['notifications'][0]['snooze_until']
	print('отложенность снята')

	await accounts.notifications_read(user, [1])
	assert (await accounts.notifications(user))['unread'] == 0
	await accounts.notifications_unread(user, [1])
	assert (await accounts.notifications(user))['unread'] == 1
	print('прочитано и обратно непрочитано')

	await database.pools_close()
	print('OK')


asyncio.run(main())
