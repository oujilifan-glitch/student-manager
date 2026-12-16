"""学生信息管理系统的核心逻辑与命令行入口。"""

import csv
import json
import re
import sys
from contextlib import contextmanager
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path

from student_storage import DataError, atomic_text_file, data_lock, read_document

DATA_FILE = Path(__file__).with_name("students.json")
CSV_FILE = "grades.csv"
MIN_AGE = 1
MAX_AGE = 120
MAX_NAME_LENGTH = 50
MAX_SUBJECT_LENGTH = 40
DATA_VERSION = 1


# ---------- 输入校验（纯函数，方便测试） ----------

def parse_age(text):
    """把输入转成年龄，非法返回 None。"""
    text = text.strip()
    if not text.isdecimal():
        return None
    try:
        value = int(text)
    except ValueError:
        return None
    if not MIN_AGE <= value <= MAX_AGE:
        return None
    return value


def parse_score(subject, score_text):
    """校验一科成绩，合法时返回 (学科, 分数)。"""
    subject = subject.strip()
    if not 1 <= len(subject) <= MAX_SUBJECT_LENGTH or re.search(r"[,，-]", subject):
        return None
    try:
        score = float(score_text)
    except ValueError:
        return None
    if not 0 <= score <= 100:
        return None
    return subject, score


def parse_score_line(text):
    """解析 '学科-分数, 学科-分数'，返回 [(学科, 分数)] 或 None。"""
    pairs = []
    for item in text.replace("，", ",").split(","):
        subject, separator, score_text = item.partition("-")
        parsed = parse_score(subject, score_text) if separator else None
        if parsed is None:
            return None
        pairs.append(parsed)
    return pairs


class Person:
    """基类：保存姓名、年龄、性别。"""

    def __init__(self, name, age, gender):
        self.name = name
        self.age = age
        self.gender = gender


class Student(Person):
    """学生：在 Person 基础上加学号和成绩。"""

    def __init__(self, name, age, gender, stu_id):
        super().__init__(name, age, gender)
        self.stu_id = stu_id
        self.scores = {}

    def add_scores(self, subject, score):
        self.scores[subject] = score

    def calcu_avg(self):
        if self.scores:
            return sum(self.scores.values()) / len(self.scores)
        return 0

    def to_dict(self):
        """转成可写入 JSON 的字典。"""
        return {
            "stu_id": self.stu_id,
            "name": self.name,
            "age": self.age,
            "gender": self.gender,
            "scores": self.scores,
        }

    @classmethod
    def from_dict(cls, data):
        """校验并还原一条记录，保留原有学号和历史字段值。"""
        if not isinstance(data, dict):
            raise ValueError("学生记录必须是对象。")
        stu_id, name, gender = (data[key] for key in ("stu_id", "name", "gender"))
        for text in (stu_id, name, gender):
            if not isinstance(text, str) or not text.strip():
                raise ValueError("学号、姓名和性别必须是非空文本。")
            text.encode("utf-8")
        age = data["age"]
        if type(age) is not int or not MIN_AGE <= age <= MAX_AGE:
            raise ValueError("年龄无效。")
        scores = data.get("scores", {})
        if not isinstance(scores, dict):
            raise ValueError("成绩必须是对象。")
        for subject, score in scores.items():
            if not subject.strip() or type(score) not in (int, float) or not 0 <= score <= 100:
                raise ValueError("学科或成绩无效。")
            subject.encode("utf-8")
        student = cls(name, age, gender, stu_id)
        student.scores = scores.copy()
        return student

    def __str__(self):
        return (f"{self.name}--{self.age}--{self.gender}, "
                f"成绩{self.scores}, 平均分{self.calcu_avg()}")


@dataclass
class StudentData:
    students: list
    last_ids: dict
    invalid_records: list

    def find(self, stu_id):
        return next((student for student in self.students if student.stu_id == stu_id), None)


class StudentNotFound(LookupError):
    """本次操作指定的学号不存在。"""


def csv_text(value):
    """给电子表格可能当作公式的文本加上文本前缀。"""
    text = value.lstrip()
    whitespace = value[:len(value) - len(text)]
    if any(char in whitespace for char in "\t\r\n") or text.startswith(
        ("=", "+", "-", "@", "＝", "＋", "－", "＠")
    ):
        return "'" + value
    return value


class Manager:
    """CLI 和 Web 共用的学生查询、校验与事务写入。"""

    def __init__(self, data_file=DATA_FILE):
        self.data_file = Path(data_file).resolve()
        self.load()

    @property
    def stu_list(self):
        return self._data.students

    @property
    def invalid_count(self):
        return len(self._data.invalid_records)

    def load(self):
        with data_lock(self.data_file):
            self._data = self._read()

    def _read(self):
        document = read_document(self.data_file)
        if isinstance(document, list):
            records, last_ids, invalid_records = document, {}, []
        else:
            records, last_ids, invalid_records = self._read_versioned(document)
        students = []
        seen = set()
        for record in records:
            try:
                # 坏记录中的学号也已分配，须计入历史最大号。
                stu_id = record.get("stu_id") if isinstance(record, dict) else None
                if isinstance(stu_id, str) and re.fullmatch(r"[0-9]{7,}", stu_id):
                    year, suffix = stu_id[:4], stu_id[4:]
                    last_ids[year] = max(last_ids.get(year, 0), int(suffix))
                student = Student.from_dict(record)
                if student.stu_id in seen:
                    raise ValueError("学号重复。")
            except (KeyError, ValueError):
                # 保存原始记录的 JSON 文本，允许保留旧文件中的 NaN 等异常值。
                invalid_records.append(json.dumps(record, ensure_ascii=True))
            else:
                students.append(student)
                seen.add(student.stu_id)
        return StudentData(students, last_ids, invalid_records)

    def _read_versioned(self, document):
        if (
            isinstance(document, dict)
            and type(document.get("version")) is int
            and document["version"] == DATA_VERSION
        ):
            records = document.get("students")
            last_ids = document.get("last_ids")
            invalid_records = document.get("invalid_records")
            if (
                isinstance(records, list)
                and isinstance(last_ids, dict)
                and isinstance(invalid_records, list)
                and all(isinstance(record, str) for record in invalid_records)
                and all(
                    re.fullmatch(r"[0-9]{4}", year) and type(number) is int and number >= 0
                    for year, number in last_ids.items()
                )
            ):
                return records, last_ids, invalid_records
        raise DataError(f"数据文件结构或版本无效：{self.data_file}。请备份并修复后重试。")

    @contextmanager
    def _edit(self):
        with data_lock(self.data_file):
            data = self._read()
            yield data
            document = {
                "version": DATA_VERSION,
                "students": [student.to_dict() for student in data.students],
                "last_ids": data.last_ids,
                "invalid_records": data.invalid_records,
            }
            try:
                with atomic_text_file(self.data_file, "utf-8") as output:
                    json.dump(document, output, ensure_ascii=False, allow_nan=False, indent=2)
            except (OSError, ValueError) as exc:
                raise DataError(f"无法保存数据文件：{self.data_file}") from exc
            self._data = data

    def add_student(self, name, age, gender=""):
        name = name.strip()
        if not name:
            raise ValueError("姓名不能为空。")
        if len(name) > MAX_NAME_LENGTH:
            raise ValueError(f"姓名不能超过 {MAX_NAME_LENGTH} 个字符。")
        if type(age) is not int or not MIN_AGE <= age <= MAX_AGE:
            raise ValueError(f"年龄必须是 {MIN_AGE}–{MAX_AGE} 的整数。")
        with self._edit() as data:
            year = str(datetime.now().year)
            sequence = data.last_ids.get(year, 0) + 1
            student = Student(name, age, gender.strip() or "未填写", f"{year}{sequence:03d}")
            data.students.append(student)
            data.last_ids[year] = sequence
        return student

    def record_scores(self, stu_id, pairs):
        updates = [parse_score(subject, str(score)) for subject, score in pairs]
        if not updates or any(pair is None for pair in updates):
            raise ValueError(
                f"学科须为 1–{MAX_SUBJECT_LENGTH} 个字符，不能含逗号或短横线，分数须为 0–100 的数字。"
            )
        with self._edit() as data:
            student = data.find(stu_id)
            if student is None:
                raise StudentNotFound(stu_id)
            for subject, score in updates:
                student.add_scores(subject, score)
        return student

    def delete_student(self, stu_id):
        with self._edit() as data:
            student = data.find(stu_id)
            if student is None:
                raise StudentNotFound(stu_id)
            data.students.remove(student)
        return student

    def write_csv(self, output):
        writer = csv.writer(output)
        writer.writerow(["学号", "姓名", "年龄", "性别", "成绩", "平均分"])
        for stu in self.stu_list:
            detail = "; ".join(f"{subject}:{score}" for subject, score in stu.scores.items())
            writer.writerow([
                csv_text(stu.stu_id), csv_text(stu.name), stu.age,
                csv_text(stu.gender), csv_text(detail), stu.calcu_avg(),
            ])

    def export_csv(self, path=CSV_FILE):
        """原子写入带 UTF-8 BOM 的 CSV。"""
        destination = Path(path).resolve()
        if destination in (self.data_file, self.data_file.with_name(self.data_file.name + ".lock")):
            raise DataError("导出路径不能与数据文件或锁文件相同。")
        with atomic_text_file(destination, "utf-8-sig") as output:
            self.write_csv(output)
        return path

    # ---------- 查询 ----------

    def find_student(self, stu_id):
        """按学号查找，找不到返回 None。"""
        return self._data.find(stu_id)

    # ---------- 交互输入 ----------

    @staticmethod
    def ask_age():
        """反复询问直到得到合法年龄。"""
        while True:
            value = parse_age(input("请输入年龄："))
            if value is not None:
                return value
            print(f"年龄必须是 {MIN_AGE}-{MAX_AGE} 的整数，请重新输入。")

    @staticmethod
    def ask_scores():
        """反复询问直到成绩格式合法。"""
        while True:
            text = input("请输入成绩(学科-分数, 学科-分数)")
            result = parse_score_line(text)
            if result is not None:
                return result
            print("格式不对，示例：Math-90,English-80（分数 0-100）")

    # ---------- 功能 ----------

    def add_stu(self):
        name = input("请输入姓名：").strip()
        while not 1 <= len(name) <= MAX_NAME_LENGTH:
            name = input(f"姓名须为 1–{MAX_NAME_LENGTH} 个字符，请重新输入：").strip()
        age = self.ask_age()
        gender = input("请输入性别：")
        stu = self.add_student(name, age, gender)
        print(f"添加成功！学号是{stu.stu_id}")

    def del_student(self):
        sid = input("请输入学号：").strip()
        try:
            self.delete_student(sid)
        except StudentNotFound:
            print("学号有误！删除失败")
        else:
            print("删除成功！")

    def show_all_stu(self):
        if self.stu_list:
            for stu in self.stu_list:
                print(stu)
        else:
            print("暂无学生！")

    def query_student(self):
        sid = input("请输入学号：").strip()
        stu = self.find_student(sid)
        if stu:
            print(stu)
        else:
            print("未找到该学号！")

    def set_score(self):
        sid = input("请输入学号：").strip()
        if self.find_student(sid) is None:
            print("学号有误！")
            return
        pairs = self.ask_scores()
        try:
            self.record_scores(sid, pairs)
        except StudentNotFound:
            print("学号有误！")
        else:
            print("添加成功！")

    def run(self):
        last_reported = 0
        while True:
            self.load()
            if self.invalid_count and self.invalid_count != last_reported:
                print(f"已隔离 {self.invalid_count} 条无效记录，请检查数据文件。", file=sys.stderr)
            last_reported = self.invalid_count
            print("**********学生管理**********\n")
            print("1.添加学生")
            print("2.删除学生")
            print("3.查看所有学生")
            print("4.录入成绩")
            print("5.按学号查询")
            print("6.导出CSV")
            print("7.退出")

            choice = input("请输入操作编号：").strip()
            if choice == "1":
                self.add_stu()
            elif choice == "2":
                self.del_student()
            elif choice == "3":
                self.show_all_stu()
            elif choice == "4":
                self.set_score()
            elif choice == "5":
                self.query_student()
            elif choice == "6":
                path = self.export_csv()
                print(f"已导出到 {path}")
            elif choice == "7":
                print("Good bye!")
                break
            else:
                print("输入有误，请重新输入！")


if __name__ == "__main__":
    try:
        Manager().run()
    except (EOFError, KeyboardInterrupt):
        print("\nGood bye!")
    except (DataError, OSError) as exc:
        print(exc, file=sys.stderr)
        sys.exit(1)
