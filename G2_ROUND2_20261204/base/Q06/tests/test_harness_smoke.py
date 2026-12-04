import unittest


class HarnessSmoke(unittest.TestCase):
    def test_python_and_unittest_are_runnable(self):
        self.assertEqual(1 + 1, 2)


if __name__ == "__main__":
    unittest.main()
