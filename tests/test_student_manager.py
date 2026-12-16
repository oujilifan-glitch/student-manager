"""基础单元测试（只用标准库 unittest，无需额外安装）。

运行：python -m unittest discover -s tests -t . -v
"""

import json
import os
import tempfile
import unittest

from student_manager import Manager, Student


class TestStudent(unittest.TestCase):
    def setUp(self):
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


class TestPersistence(unittest.TestCase):
    def setUp(self):
        Student.count = 0
        self.temp_dir = tempfile.TemporaryDirectory()
        self.data_file = os.path.join(self.temp_dir.name, "students.json")

    def tearDown(self):
        self.temp_dir.cleanup()

    def test_save_writes_json(self):
        manager = Manager(self.data_file)
        manager.stu_list.append(Student("张三", 18, "男"))
        manager.save()

        with open(self.data_file, "r", encoding="utf-8") as file:
            data = json.load(file)

        self.assertEqual(len(data), 1)
        self.assertEqual(data[0]["name"], "张三")

    def test_load_restores_students(self):
        first = Manager(self.data_file)
        stu = Student("张三", 18, "男")
        stu.add_scores("Math", 90)
        first.stu_list.append(stu)
        first.save()

        second = Manager(self.data_file)

        self.assertEqual(len(second.stu_list), 1)
        self.assertEqual(second.stu_list[0].name, "张三")
        self.assertEqual(second.stu_list[0].scores, {"Math": 90})
        self.assertEqual(second.stu_list[0].stu_id, stu.stu_id)

    def test_missing_file_loads_empty(self):
        manager = Manager(self.data_file)
        self.assertEqual(manager.stu_list, [])

    def test_corrupt_file_is_ignored(self):
        with open(self.data_file, "w", encoding="utf-8") as file:
            file.write("not json")
        manager = Manager(self.data_file)
        self.assertEqual(manager.stu_list, [])


if __name__ == "__main__":
    unittest.main()
