import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch
import tkinter as tk
from journal_model import EventCalculatorModel
from event_store import EventStore
from matrix import Matrix

REQUEST=('1 2\n3 4','5 6\n7 8','A + B','2')


class JournalTests(unittest.TestCase):
    def test_replay_and_undo_survive_restart(self):
        with TemporaryDirectory() as directory:
            path=Path(directory)/'events.jsonl'
            model=EventCalculatorModel(path)
            model.calculate(REQUEST)
            model.calculate((*REQUEST[:2],'A - B','2'))
            restored=EventCalculatorModel(path)
            self.assertEqual(restored.store.result.data,[[-4,-4],[-4,-4]])
            self.assertTrue(restored.history.undo())
            self.assertEqual(restored.store.result.data,[[6,8],[10,12]])
            again=EventCalculatorModel(path)
            self.assertEqual(again.store.result.data,[[6,8],[10,12]])
            self.assertTrue(again.history.undo())
            self.assertIsNone(again.store.result)
            self.assertFalse(again.history.undo())
            self.assertEqual(len(EventStore(path).read_all()),4)

    def test_invalid_calculation_and_write_failure(self):
        with TemporaryDirectory() as directory:
            model=EventCalculatorModel(Path(directory)/'events.jsonl')
            model.calculate(REQUEST)
            with self.assertRaises(ValueError):
                model.calculate(('x',*REQUEST[1:]))
            self.assertEqual(model.projection.count,1)
            self.assertEqual(model.context.state.name,'Ошибка')
            with patch.object(model.events,'append',side_effect=OSError('read only')):
                with self.assertRaises(OSError):
                    model.calculate((*REQUEST[:2],'A - B','2'))
            self.assertEqual(model.store.result.data,[[6,8],[10,12]])
            self.assertEqual(model.projection.count,1)

    def test_session_restore_is_an_event(self):
        with TemporaryDirectory() as directory:
            path=Path(directory)/'events.jsonl'
            model=EventCalculatorModel(path)
            model.calculate(REQUEST)
            model.save_session(REQUEST)
            model.calculate((*REQUEST[:2],'A × B','2'))
            model.restore_session()
            again=EventCalculatorModel(path)
            self.assertEqual(again.projection.request,REQUEST)
            self.assertEqual(again.store.result.data,[[6,8],[10,12]])
            self.assertFalse(again.history.undo())

    def test_corrupt_log_is_reported(self):
        with TemporaryDirectory() as directory:
            path=Path(directory)/'events.jsonl'
            path.write_text('{unfinished',encoding='utf-8')
            with self.assertRaisesRegex(ValueError,'строке 1'):
                EventCalculatorModel(path)


class GuiTests(unittest.TestCase):
    def test_actions_and_replay(self):
        from app import create_app
        with TemporaryDirectory() as directory:
            root=tk.Tk();root.withdraw()
            app=create_app(root,directory)
            presenter=app.presenter
            try:
                presenter.calculate()
                self.assertEqual(presenter.model.store.result.data,[[6,8],[10,12]])
                presenter.undo()
                self.assertIsNone(presenter.model.store.result)
                presenter.replay()
                self.assertIsNone(presenter.model.store.result)
            finally:
                root.destroy()


if __name__=='__main__':unittest.main(verbosity=2)
