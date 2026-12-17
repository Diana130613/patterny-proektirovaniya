import unittest
import tkinter as tk
from unittest.mock import patch
from matrix import Matrix
from facade import CalculatorFacade
from validation import CalculationRequest, validation_chain



class ChainTests(unittest.TestCase):
    def test_all_operations(self):
        facade = CalculatorFacade()
        expected = {'A + B': [[6,8],[10,12]], 'A - B': [[-4,-4],[-4,-4]],
                    'A × B': [[19,22],[43,50]], 'A × число': [[2,4],[6,8]],
                    '(A + B) × A': [[30,44],[46,68]]}
        for operation, data in expected.items():
            with self.subTest(operation=operation):
                self.assertEqual(facade.calculate('1 2\n3 4', '5 6\n7 8', operation, '2').data, data)

    def test_stops_at_first_error(self):
        request = CalculationRequest('x', '', 'A + B')
        with self.assertRaises(ValueError):
            validation_chain().handle(request)
        self.assertEqual(request.checks, ['OperationHandler'])

    def test_scalar_ignores_unused_b(self):
        self.assertEqual(CalculatorFacade().calculate('1,5', 'x', 'A × число', '2').data, [[3]])

    def test_invalid_inputs(self):
        cases = [('', '1', 'A + B', ''), ('1 2\n3', '1', 'A + B', ''),
                 ('nan', '1', 'A + B', ''), ('1', '1', 'A × число', 'inf'),
                 ('1 2', '1', 'A + B', ''), ('1 2', '1 2', 'A × B', ''),
                 ('1', '1', '?', ''), ('1 2', '1 2', '(A + B) × A', '')]
        for args in cases:
            with self.subTest(args=args), self.assertRaises(ValueError):
                CalculatorFacade().calculate(*args)

    def test_chain_passes_to_extension(self):
        from validation import Handler
        class Audit(Handler):
            def check(self, request):
                request.scalar_text = 'checked'
        chain = validation_chain()
        tail = chain
        while tail.next:
            tail = tail.next
        tail.set_next(Audit())
        request = chain.handle(CalculationRequest('1', '2', 'A + B'))
        self.assertEqual(request.scalar_text, 'checked')
        self.assertEqual(request.checks[-1], 'Audit')


class SnapshotTests(unittest.TestCase):
    def test_isolation_and_restore(self):
        from memento import CalculatorSession, SnapshotHistory
        session = CalculatorSession()
        session.result = Matrix([[6,8],[10,12]])
        history = SnapshotHistory(session)
        history.save()
        session.result.data[0][0] = 99
        session.a_text = '99'
        history.restore()
        self.assertEqual(session.a_text, '1 2\n3 4')
        self.assertEqual(session.result.data[0][0], 6)
        session.result.data[0][0] = 88
        history.restore()
        self.assertEqual(session.result.data[0][0], 6)

    def test_missing_and_empty_snapshot(self):
        from memento import CalculatorSession, SnapshotHistory
        session = CalculatorSession()
        history = SnapshotHistory(session)
        with self.assertRaises(ValueError):
            history.restore()
        history.save()
        session.result = Matrix([[1]])
        history.restore()
        self.assertIsNone(session.result)


class EventTests(unittest.TestCase):
    def test_notifications_and_recovery(self):
        from events import CalculationContext
        context = CalculationContext()
        received, second = [], []
        context.subscribe(received.append)
        context.subscribe(second.append)
        context.calculate(lambda: Matrix([[6]]))
        def fail():
            raise ValueError('bad input')
        with self.assertRaises(ValueError):
            context.calculate(fail)
        self.assertEqual(context.result.data, [[6]])
        context.calculate(lambda: Matrix([[8]]))
        self.assertEqual([e.state for e in received],
            ['Вычисление', 'Готов', 'Вычисление', 'Ошибка', 'Вычисление', 'Готов'])
        self.assertEqual(len(second), 6)
        context.unsubscribe(second.append)
        context.calculate(lambda: Matrix([[1]]))
        self.assertEqual(len(second), 6)

    def test_busy_rejects_nested_request(self):
        from events import CalculationContext
        context = CalculationContext()
        def action():
            with self.assertRaisesRegex(ValueError, 'уже выполняется'):
                context.calculate(lambda: Matrix([[9]]))
            return Matrix([[1]])
        self.assertEqual(context.calculate(action).data, [[1]])


class GuiTests(unittest.TestCase):
    def test_workflow(self):
        root = tk.Tk()
        root.withdraw()
        try:
            from app import MatrixCalculatorApp
            app = MatrixCalculatorApp(root)
            app.operation.set('A + B')
            app.calculate()
            self.assertEqual(app.result.data, [[6,8],[10,12]])
            app.operation.set('A - B')
            app.calculate()
            app.undo()
            self.assertEqual(app.result.data, [[6,8],[10,12]])
            app.a_text.delete('1.0', 'end')
            app.a_text.insert('1.0', 'x')
            with patch('base_app.messagebox.showerror') as error:
                app.calculate()
                self.assertEqual(error.call_count, 1)
            self.assertEqual(app.result.data, [[6,8],[10,12]])
            app.a_text.delete('1.0', 'end')
            app.a_text.insert('1.0', '1 2\n3 4')
            app.session_action('save_session')
            app.a_text.delete('1.0', 'end')
            app.a_text.insert('1.0', '99')
            app.session_action('restore_session')
            self.assertEqual(app.a_text.get('1.0', 'end-1c'), '1 2\n3 4')
            self.assertEqual(app.result.data, [[6,8],[10,12]])
            app.operation.set('A × число')
            app.mediator.notify('operation_changed')
            self.assertEqual(str(app.scalar.cget('state')), 'normal')
            root.update_idletasks()
        finally:
            root.destroy()


if __name__ == '__main__':
    unittest.main(verbosity=2)
