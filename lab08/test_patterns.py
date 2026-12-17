import unittest
import tkinter as tk
from unittest.mock import patch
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
            root.update_idletasks()
        finally:
            root.destroy()


if __name__ == '__main__':
    unittest.main(verbosity=2)
