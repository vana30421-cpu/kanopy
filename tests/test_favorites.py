#!/usr/bin/env python3
# tests/test_favorites.py

import unittest

from tests.base import Base

from kanopy import kanban


class Favorites(Base):
	'''Личное избранное: задача и проект добавляются, видны только своему пользователю, снимаются повторным нажатием.'''

	async def test_task_favorite_round_trip(self):
		me    = await self.user('egor')
		self.act(me)
		task  = await self.task(title='Избранная задача')

		added = await kanban.favorite_toggle('task', task['id'])
		self.assertTrue(added['favorite'])

		items = await kanban.favorites()
		self.assertEqual([(i['kind'], i['id'], i['title']) for i in items], [('task', task['id'], 'Избранная задача')])

		removed = await kanban.favorite_toggle('task', task['id'])
		self.assertFalse(removed['favorite'])
		self.assertEqual(await kanban.favorites(), [])

	async def test_project_favorite(self):
		me   = await self.user('egor')
		self.act(me)
		task = await self.task(project='Личный', title='в проекте')

		await kanban.favorite_toggle('project', task['project_id'])
		items = await kanban.favorites()
		self.assertEqual(items[0]['kind'], 'project')
		self.assertEqual(items[0]['title'], 'Личный')

	async def test_favorites_are_private(self):
		first   = await self.user('egor')
		self.act(first)
		task    = await self.task(title='чужая не видна')
		await kanban.favorite_toggle('task', task['id'])

		second  = await self.user('sanya')
		self.act(second)
		self.assertEqual(await kanban.favorites(), [])

	async def test_unknown_kind_or_id_rejected(self):
		me = await self.user('egor')
		self.act(me)

		with self.assertRaises(ValueError):
			await kanban.favorite_toggle('board', 1)

		with self.assertRaises(ValueError):
			await kanban.favorite_toggle('task', 999999)


if __name__ == '__main__':
	unittest.main()
