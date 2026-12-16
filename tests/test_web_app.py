"""Flask Web 路由单元测试（使用 unittest + Flask test_client）。

运行：python -m unittest discover -s tests -t . -v
"""

import csv
import io
import json
import tempfile
import unittest
from pathlib import Path

from student_manager import Manager
from web.app import create_app


class TestWebApp(unittest.TestCase):
    def setUp(self):
        self.temp_dir = tempfile.TemporaryDirectory()
        self.data_file = Path(self.temp_dir.name, "students.json")
        self.app = create_app(data_file=self.data_file, secret_key="test-session-key")
        self.app.config["TESTING"] = True
        self.client = self.app.test_client()

    def tearDown(self):
        self.temp_dir.cleanup()

    def test_index_empty(self):
        resp = self.client.get("/")
        self.assertEqual(resp.status_code, 200)
        html = resp.get_data(as_text=True)
        self.assertIn("学生信息管理系统", html)
        self.assertIn("暂无学生数据", html)
        self.assertIn('id="gender-unset" name="gender" value="未填写" checked', html)
        self.assertIn('step="any"', html)

    def test_index_lists_students_from_storage(self):
        manager = Manager(self.data_file)
        stu = manager.add_student("张三", 18, "男")
        manager.record_scores(stu.stu_id, [("Math", 90)])

        resp = self.client.get("/")
        self.assertEqual(resp.status_code, 200)
        html = resp.get_data(as_text=True)
        self.assertIn(stu.stu_id, html)
        self.assertIn("张三", html)
        self.assertIn("Math: 90", html)
        self.assertIn("90.00", html)

    def test_add_student_success(self):
        resp = self.client.post(
            "/add",
            data={"name": "李四", "age": "19", "gender": "女"},
            follow_redirects=False,
        )
        self.assertEqual(resp.status_code, 302)

        manager = Manager(self.data_file)
        self.assertEqual(len(manager.stu_list), 1)
        self.assertEqual(manager.stu_list[0].name, "李四")
        self.assertEqual(manager.stu_list[0].age, 19)
        self.assertEqual(manager.stu_list[0].gender, "女")

        page = self.client.get("/").get_data(as_text=True)
        self.assertIn("李四", page)
        self.assertIn(manager.stu_list[0].stu_id, page)

    def test_add_student_defaults_empty_gender(self):
        resp = self.client.post(
            "/add",
            data={"name": "王五", "age": "20", "gender": ""},
            follow_redirects=True,
        )
        self.assertEqual(resp.status_code, 200)
        manager = Manager(self.data_file)
        self.assertEqual(len(manager.stu_list), 1)
        self.assertEqual(manager.stu_list[0].gender, "未填写")

    def test_add_student_rejects_empty_name(self):
        resp = self.client.post(
            "/add",
            data={"name": "   ", "age": "18", "gender": "男"},
            follow_redirects=True,
        )
        self.assertEqual(resp.status_code, 200)
        self.assertIn("姓名不能为空", resp.get_data(as_text=True))
        self.assertEqual(Manager(self.data_file).stu_list, [])

    def test_add_student_rejects_invalid_age(self):
        for bad_age in ("abc", "0", "121", "-5", "18.5", "", "²"):
            with self.subTest(age=bad_age):
                resp = self.client.post(
                    "/add",
                    data={"name": "赵六", "age": bad_age, "gender": "男"},
                    follow_redirects=True,
                )
                self.assertEqual(resp.status_code, 200)
                self.assertIn("年龄必须是", resp.get_data(as_text=True))
                self.assertEqual(Manager(self.data_file).stu_list, [])

    def test_add_score_success(self):
        self.client.post(
            "/add", data={"name": "张三", "age": "18", "gender": "男"})
        stu_id = Manager(self.data_file).stu_list[0].stu_id

        resp1 = self.client.post(
            "/score",
            data={"student_id": stu_id, "subject": "Math", "score": "90"},
            follow_redirects=False,
        )
        self.assertEqual(resp1.status_code, 302)

        resp2 = self.client.post(
            "/score",
            data={"student_id": stu_id, "subject": "English", "score": "80.05"},
            follow_redirects=True,
        )
        self.assertEqual(resp2.status_code, 200)

        stu = Manager(self.data_file).find_student(stu_id)
        self.assertEqual(stu.scores, {"Math": 90.0, "English": 80.05})
        self.assertAlmostEqual(stu.calcu_avg(), 85.025)

    def test_add_score_rejects_unknown_student(self):
        resp = self.client.post(
            "/score",
            data={"student_id": "9999999", "subject": "Math", "score": "90"},
            follow_redirects=True,
        )
        self.assertEqual(resp.status_code, 200)
        self.assertIn("未找到学号", resp.get_data(as_text=True))

    def test_add_score_rejects_invalid_subject_or_score(self):
        self.client.post(
            "/add", data={"name": "张三", "age": "18", "gender": "男"})
        stu_id = Manager(self.data_file).stu_list[0].stu_id

        invalid_cases = [
            ("", "90"),
            ("Math-1", "90"),
            ("Math,English", "90"),
            ("Math", "101"),
            ("Math", "-1"),
            ("Math", "abc"),
            ("Math", ""),
        ]
        for subject, score in invalid_cases:
            with self.subTest(subject=subject, score=score):
                resp = self.client.post(
                    "/score",
                    data={"student_id": stu_id, "subject": subject, "score": score},
                    follow_redirects=True,
                )
                self.assertEqual(resp.status_code, 200)
                self.assertIn("分数须为 0–100", resp.get_data(as_text=True))

        stu = Manager(self.data_file).find_student(stu_id)
        self.assertEqual(stu.scores, {})

    def test_delete_student_success(self):
        self.client.post(
            "/add", data={"name": "张三", "age": "18", "gender": "男"})
        stu_id = Manager(self.data_file).stu_list[0].stu_id

        resp = self.client.post(f"/delete/{stu_id}", follow_redirects=False)
        self.assertEqual(resp.status_code, 302)
        self.assertEqual(Manager(self.data_file).stu_list, [])

    def test_delete_missing_student(self):
        self.client.post(
            "/add", data={"name": "张三", "age": "18", "gender": "男"})

        resp = self.client.post("/delete/9999999", follow_redirects=True)
        self.assertEqual(resp.status_code, 200)
        self.assertIn("不存在", resp.get_data(as_text=True))
        self.assertEqual(len(Manager(self.data_file).stu_list), 1)

    def test_export_csv_downloads_grades(self):
        self.client.post(
            "/add", data={"name": "张三", "age": "18", "gender": "男"})
        stu_id = Manager(self.data_file).stu_list[0].stu_id
        self.client.post(
            "/score",
            data={"student_id": stu_id, "subject": "Math", "score": "95"},
        )

        with self.client.get("/export.csv") as resp:
            self.assertEqual(resp.status_code, 200)
            self.assertIn("text/csv", resp.content_type)
            self.assertIn(
                "grades.csv", resp.headers.get("Content-Disposition", ""))
            content = resp.get_data().decode("utf-8-sig")

        rows = list(csv.reader(io.StringIO(content)))
        self.assertEqual(rows[0], ["学号", "姓名", "年龄", "性别", "成绩", "平均分"])
        self.assertEqual(rows[1][0], stu_id)
        self.assertEqual(rows[1][1], "张三")
        self.assertEqual(rows[1][4], "Math:95.0")
        self.assertEqual(rows[1][5], "95.0")
        self.assertFalse(self.data_file.with_name("grades.csv").exists())

    def test_export_csv_empty_list(self):
        with self.client.get("/export.csv") as resp:
            self.assertEqual(resp.status_code, 200)
            content = resp.get_data().decode("utf-8-sig")

        rows = list(csv.reader(io.StringIO(content)))
        self.assertEqual(len(rows), 1)
        self.assertEqual(rows[0][0], "学号")

    def test_invalid_record_warns_without_hiding_valid_students(self):
        self.data_file.write_text(json.dumps([
            {"stu_id": "2026001", "name": "张三", "age": 18, "gender": "男"},
            {"stu_id": "2026002", "name": "李四", "age": 19, "gender": "女", "scores": {"Math": "90"}},
        ]), encoding="utf-8")
        response = self.client.get("/")
        self.assertEqual(response.status_code, 200)
        html = response.get_data(as_text=True)
        self.assertIn("已隔离 1 条无效记录", html)
        self.assertIn("张三", html)
        self.assertNotIn("李四", html)

    def test_unreadable_storage_stops_web_reads_and_writes(self):
        previous = b"["
        self.data_file.write_bytes(previous)
        for method, path in (("GET", "/"), ("POST", "/add"), ("GET", "/export.csv")):
            with self.subTest(method=method, path=path):
                response = self.client.open(path, method=method, data={"name": "张三", "age": "18"})
                self.assertEqual(response.status_code, 503)
                self.assertIn("数据文件无法解析", response.get_data(as_text=True))
                self.assertEqual(self.data_file.read_bytes(), previous)

    def test_app_instances_share_persisted_student_sequence(self):
        other_client = create_app(data_file=self.data_file, secret_key="test-session-key").test_client()
        self.client.post("/add", data={"name": "张三", "age": "18"})
        first = Manager(self.data_file).stu_list[0]
        other_client.post(f"/delete/{first.stu_id}")
        self.client.post("/add", data={"name": "李四", "age": "19"})
        new = Manager(self.data_file).stu_list[0]
        self.assertNotEqual(new.stu_id, first.stu_id)


if __name__ == "__main__":
    unittest.main()
