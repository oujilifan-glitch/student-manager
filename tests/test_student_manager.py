"""基础单元测试（只用标准库 unittest，无需额外安装）。

运行：python -m unittest discover -s tests -t . -v
"""

import csv
import json
import os
import tempfile
import unittest

from student_manager import Manager, Student, parse_age, parse_score_line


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


class TestValidation(unittest.TestCase):
    def test_age_basic(self):
        self.assertEqual(parse_age("18"), 18)
        self.assertEqual(parse_age(" 18 "), 18)

    def test_age_rejects_non_numbers(self):
        self.assertIsNone(parse_age("abc"))
        self.assertIsNone(parse_age(""))
        self.assertIsNone(parse_age("18.5"))
        self.assertIsNone(parse_age("-5"))

    def test_age_rejects_out_of_range(self):
        self.assertIsNone(parse_age("0"))
        self.assertIsNone(parse_age("121"))

    def test_score_line_ok(self):
        self.assertEqual(
            parse_score_line("Math-90,English-80"),
            [("Math", 90.0), ("English", 80.0)],
        )

    def test_score_line_accepts_chinese_comma(self):
        self.assertEqual(
            parse_score_line("Math-90，English-80"),
            [("Math", 90.0), ("English", 80.0)],
        )

    def test_score_line_rejects_bad_format(self):
        self.assertIsNone(parse_score_line("Math"))
        self.assertIsNone(parse_score_line("Math-abc"))
        self.assertIsNone(parse_score_line(""))
        self.assertIsNone(parse_score_line("Math-101"))
        self.assertIsNone(parse_score_line("Math--5"))

    def test_score_line_allows_boundaries(self):
        self.assertEqual(parse_score_line("Math-0"), [("Math", 0.0)])
        self.assertEqual(parse_score_line("Math-100"), [("Math", 100.0)])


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

    def test_ids_not_reused_after_delete(self):
        manager = Manager(self.data_file)
        first = Student("张三", 18, "男")
        second = Student("李四", 19, "女")
        manager.stu_list.extend([first, second])
        manager.save()

        manager.stu_list.remove(first)
        manager.save()

        again = Manager(self.data_file)
        third = Student("王五", 20, "男")
        again.stu_list.append(third)
        again.save()

        ids = [stu.stu_id for stu in again.stu_list]
        self.assertEqual(len(ids), len(set(ids)))
        self.assertTrue(third.stu_id.endswith("003"))

    def test_corrupt_file_is_ignored(self):
        with open(self.data_file, "w", encoding="utf-8") as file:
            file.write("not json")
        manager = Manager(self.data_file)
        self.assertEqual(manager.stu_list, [])


class TestFind(unittest.TestCase):
    def setUp(self):
        Student.count = 0
        self.temp_dir = tempfile.TemporaryDirectory()
        self.data_file = os.path.join(self.temp_dir.name, "students.json")
        self.manager = Manager(self.data_file)
        self.stu = Student("张三", 18, "男")
        self.manager.stu_list.append(self.stu)

    def tearDown(self):
        self.temp_dir.cleanup()

    def test_find_existing(self):
        self.assertIs(self.manager.find_student(self.stu.stu_id), self.stu)

    def test_find_missing_returns_none(self):
        self.assertIsNone(self.manager.find_student("9999999"))


class TestExportCsv(unittest.TestCase):
    def setUp(self):
        Student.count = 0
        self.temp_dir = tempfile.TemporaryDirectory()
        self.data_file = os.path.join(self.temp_dir.name, "students.json")
        self.csv_file = os.path.join(self.temp_dir.name, "grades.csv")
        self.manager = Manager(self.data_file)
        stu = Student("张三", 18, "男")
        stu.add_scores("Math", 90)
        self.manager.stu_list.append(stu)

    def tearDown(self):
        self.temp_dir.cleanup()

    def test_header_and_row(self):
        self.manager.export_csv(self.csv_file)

        with open(self.csv_file, encoding="utf-8-sig", newline="") as file:
            rows = list(csv.reader(file))

        self.assertEqual(rows[0][0], "学号")
        self.assertEqual(rows[1][1], "张三")
        self.assertEqual(rows[1][-1], "90.0")

    def test_empty_list_still_writes_header(self):
        manager = Manager(self.data_file)
        manager.export_csv(self.csv_file)

        with open(self.csv_file, encoding="utf-8-sig", newline="") as file:
            rows = list(csv.reader(file))

        self.assertEqual(len(rows), 1)
        self.assertEqual(rows[0][0], "学号")


if __name__ == "__main__":
    unittest.main()
