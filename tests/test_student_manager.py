"""基础单元测试（只用标准库 unittest，无需额外安装）。

运行：python -m unittest discover -s tests -t . -v
"""

import csv
import json
import os
import tempfile
import unittest
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime
from pathlib import Path
from threading import Barrier
from unittest.mock import patch

from student_manager import Manager, Student, parse_age, parse_score_line
from student_storage import DataError


class TestStudent(unittest.TestCase):
    def test_add_scores_and_average(self):
        stu = Student("李四", 19, "女", "2026001")
        stu.add_scores("Math", 90)
        stu.add_scores("English", 80)
        self.assertEqual(stu.calcu_avg(), 85.0)

    def test_average_of_empty_is_zero(self):
        stu = Student("王五", 20, "男", "2026001")
        self.assertEqual(stu.calcu_avg(), 0)

    def test_str_shows_student_details_and_average(self):
        stu = Student("赵六", 18, "男", "2026001")
        stu.add_scores("Math", 90)
        self.assertEqual(str(stu), "赵六--18--男, 成绩{'Math': 90}, 平均分90.0")


class TestValidation(unittest.TestCase):
    def test_age_basic(self):
        self.assertEqual(parse_age("18"), 18)
        self.assertEqual(parse_age(" 18 "), 18)

    def test_age_rejects_non_numbers(self):
        self.assertIsNone(parse_age("abc"))
        self.assertIsNone(parse_age(""))
        self.assertIsNone(parse_age("18.5"))
        self.assertIsNone(parse_age("-5"))
        self.assertIsNone(parse_age("²"))
        self.assertIsNone(parse_age("9" * 5000))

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
        self.assertIsNone(parse_score_line("Math-NaN"))
        self.assertIsNone(parse_score_line("Math-Infinity"))

    def test_score_line_allows_boundaries(self):
        self.assertEqual(parse_score_line("Math-0"), [("Math", 0.0)])
        self.assertEqual(parse_score_line("Math-100"), [("Math", 100.0)])


class TestPersistence(unittest.TestCase):
    def setUp(self):
        self.temp_dir = tempfile.TemporaryDirectory()
        self.data_file = Path(self.temp_dir.name, "students.json")

    def tearDown(self):
        self.temp_dir.cleanup()

    def test_save_writes_json(self):
        manager = Manager(self.data_file)
        student = manager.add_student("张三", 18, "男")

        with open(self.data_file, "r", encoding="utf-8") as file:
            data = json.load(file)

        year = str(datetime.now().year)
        self.assertEqual(student.stu_id, f"{year}001")
        self.assertEqual(data["students"], [student.to_dict()])
        self.assertEqual(data["last_ids"], {year: 1})

    def test_load_restores_students(self):
        first = Manager(self.data_file)
        stu = first.add_student("张三", 18, "男")
        first.record_scores(stu.stu_id, [("Math", 90)])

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
        first = manager.add_student("张三", 18, "男")
        second = manager.add_student("李四", 19, "女")

        manager.delete_student(second.stu_id)

        again = Manager(self.data_file)
        third = again.add_student("王五", 20, "男")

        self.assertEqual([stu.stu_id for stu in again.stu_list], [first.stu_id, third.stu_id])
        self.assertNotEqual(third.stu_id, second.stu_id)
        self.assertTrue(third.stu_id.endswith("003"))

    def test_deleted_only_student_still_reserves_id(self):
        manager = Manager(self.data_file)
        first = manager.add_student("张三", 18, "男")
        manager.delete_student(first.stu_id)
        self.assertTrue(Manager(self.data_file).add_student("李四", 19).stu_id.endswith("002"))

    def test_corrupt_files_are_preserved_on_read_and_stale_write(self):
        manager = Manager(self.data_file)
        for content in (b"not json", b"\xff", b"{}", b'{"version": 2}', b"null"):
            with self.subTest(content=content):
                self.data_file.write_bytes(content)
                with self.assertRaises(DataError):
                    Manager(self.data_file)
                with self.assertRaises(DataError):
                    manager.add_student("张三", 18)
                self.assertEqual(self.data_file.read_bytes(), content)

    def test_legacy_data_keeps_large_ids_and_isolates_invalid_records(self):
        year = str(datetime.now().year)
        first = Student("张三", 18, "男", f"{year}1000").to_dict()
        malformed = Student("李四", 19, "女", f"{year}1001").to_dict()
        malformed["scores"] = {"Math": "90"}
        duplicate = dict(first, name="重复记录")
        legacy = [first, malformed, duplicate, {"name": "缺少字段"}]
        self.data_file.write_text(json.dumps(legacy), encoding="utf-8")

        manager = Manager(self.data_file)
        self.assertEqual(manager.invalid_count, 3)
        self.assertEqual([student.to_dict() for student in manager.stu_list], [first])
        manager.delete_student(first["stu_id"])
        new = Manager(self.data_file).add_student("王五", 20)
        self.assertEqual(new.stu_id, f"{year}1002")
        state = json.loads(self.data_file.read_text(encoding="utf-8"))
        self.assertEqual([json.loads(row) for row in state["invalid_records"]], legacy[1:])
        self.assertEqual([student.stu_id for student in Manager(self.data_file).stu_list], [new.stu_id])

    def test_failed_replace_preserves_file_and_allows_retry(self):
        manager = Manager(self.data_file)
        first = manager.add_student("张三", 18)
        previous = self.data_file.read_bytes()
        with patch("student_storage.os.replace", side_effect=OSError("写入失败")):
            with self.assertRaisesRegex(DataError, "无法保存"):
                manager.add_student("李四", 19)
        self.assertEqual(self.data_file.read_bytes(), previous)
        self.assertEqual([student.stu_id for student in manager.stu_list], [first.stu_id])
        self.assertEqual(list(self.data_file.parent.glob("*.tmp")), [])
        self.assertTrue(manager.add_student("李四", 19).stu_id.endswith("002"))

    def test_concurrent_writers_merge_additions_and_scores(self):
        base = Manager(self.data_file).add_student("张三", 18)
        ready = Barrier(8, timeout=15)

        def writer(index):
            manager = Manager(self.data_file)
            ready.wait()
            manager.record_scores(base.stu_id, [(f"科目{index}", index)])
            return manager.add_student(f"学生{index}", 18).stu_id

        with ThreadPoolExecutor(max_workers=8) as pool:
            ids = set(pool.map(writer, range(8)))
        self.assertEqual(len(ids), 8)
        saved = Manager(self.data_file)
        self.assertEqual({student.stu_id for student in saved.stu_list}, ids | {base.stu_id})
        self.assertEqual(saved.find_student(base.stu_id).scores, {f"科目{i}": i for i in range(8)})


class TestFind(unittest.TestCase):
    def setUp(self):
        self.temp_dir = tempfile.TemporaryDirectory()
        self.data_file = os.path.join(self.temp_dir.name, "students.json")
        self.manager = Manager(self.data_file)
        self.stu = self.manager.add_student("张三", 18, "男")

    def tearDown(self):
        self.temp_dir.cleanup()

    def test_find_existing(self):
        self.assertIs(self.manager.find_student(self.stu.stu_id), self.stu)

    def test_find_missing_returns_none(self):
        self.assertIsNone(self.manager.find_student("9999999"))


class TestExportCsv(unittest.TestCase):
    def setUp(self):
        self.temp_dir = tempfile.TemporaryDirectory()
        self.data_file = os.path.join(self.temp_dir.name, "students.json")
        self.csv_file = os.path.join(self.temp_dir.name, "grades.csv")
        self.manager = Manager(self.data_file)

    def tearDown(self):
        self.temp_dir.cleanup()

    def test_header_and_row(self):
        stu = self.manager.add_student("张三", 18, "男")
        self.manager.record_scores(stu.stu_id, [("Math", 90)])
        self.manager.export_csv(self.csv_file)

        with open(self.csv_file, encoding="utf-8-sig", newline="") as file:
            rows = list(csv.reader(file))

        self.assertEqual(rows[0][0], "学号")
        self.assertEqual(rows[1][1], "张三")
        self.assertEqual(rows[1][-1], "90.0")

    def test_export_uses_text_prefix_on_formula_markers(self):
        stu = self.manager.add_student("=姓名", 18, "@性别")
        self.manager.record_scores(stu.stu_id, [("+科目", 90)])
        self.manager.export_csv(self.csv_file)

        with open(self.csv_file, encoding="utf-8-sig", newline="") as file:
            _, row = list(csv.reader(file))
        self.assertEqual(row, [stu.stu_id, "'=姓名", "18", "'@性别", "'+科目:90.0", "90.0"])

    def test_empty_list_still_writes_header(self):
        manager = Manager(self.data_file)
        manager.export_csv(self.csv_file)

        with open(self.csv_file, encoding="utf-8-sig", newline="") as file:
            rows = list(csv.reader(file))

        self.assertEqual(len(rows), 1)
        self.assertEqual(rows[0][0], "学号")


if __name__ == "__main__":
    unittest.main()
