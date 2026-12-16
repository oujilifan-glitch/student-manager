"""基础单元测试（只用标准库 unittest，无需额外安装）。

运行：python -m unittest discover tests
"""

import unittest

from student_manager import Manager, Person, Student


class TestStudent(unittest.TestCase):
    def setUp(self):
        # 每个测试前重置计数器，保证学号可预测
        Student.count = 0

    def test_id_format(self):
        stu = Student("张三", 18, "男")
        self.assertEqual(len(stu.stu_id), 7)
        self.assertTrue(stu.stu_id.endswith("001"))

    def test_add_scores_and_average(self):
        stu = Student("李四", 19, "女")
        stu.add_scores("Math", 90)
        stu.add_scores("English", 80)
        self.assertEqual(stu.calcu_avg(), 85.0)

    def test_average_of_empty_is_zero(self):
        stu = Student("王五", 20, "男")
        self.assertEqual(stu.calcu_avg(), 0)

    def test_str_contains_name(self):
        stu = Student("赵六", 18, "男")
        self.assertIn("赵六", str(stu))

    def test_manager_delete(self):
        manager = Manager()
        stu = Student("钱七", 18, "男")
        manager.stu_list.append(stu)
        manager.stu_list.remove(stu)
        self.assertEqual(len(manager.stu_list), 0)


if __name__ == "__main__":
    unittest.main()
