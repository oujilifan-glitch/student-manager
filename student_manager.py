"""学生信息管理系统（命令行版）。

功能：添加 / 删除学生、查看全部、按学号查询、录入成绩（按学科）、导出 CSV。
数据保存在 students.json，关闭程序后再打开数据还在。
带输入校验：年龄、成绩格式错误会提示重新输入。
"""

import csv
import json
import os
from datetime import datetime

DATA_FILE = "students.json"
CSV_FILE = "grades.csv"
MIN_AGE = 1
MAX_AGE = 120


# ---------- 输入校验（纯函数，方便测试） ----------

def parse_age(text):
    """把输入转成年龄，非法返回 None。"""
    text = text.strip()
    if not text.isdigit():
        return None
    value = int(text)
    if not MIN_AGE <= value <= MAX_AGE:
        return None
    return value


def parse_score_line(text):
    """解析 '学科-分数, 学科-分数'，返回 [(学科, 分数)] 或 None。"""
    result = []
    parts = text.replace("，", ",").split(",")
    for item in parts:
        if "-" not in item:
            return None
        subject, score_text = item.split("-", 1)
        subject = subject.strip()
        try:
            score = float(score_text.strip())
        except ValueError:
            return None
        if not subject or not 0 <= score <= 100:
            return None
        result.append((subject, score))
    return result or None


class Person:
    """基类：保存姓名、年龄、性别。"""

    def __init__(self, name, age, gender):
        self.name = name
        self.age = age
        self.gender = gender


class Student(Person):
    """学生：在 Person 基础上加学号和成绩。"""

    count = 0

    def __init__(self, name, age, gender, stu_id=None):
        super().__init__(name, age, gender)
        if stu_id is None:
            Student.count += 1
            self.stu_id = f"{datetime.now().year}{Student.count:03d}"
        else:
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
        """从 JSON 字典还原学生对象（保留原学号）。"""
        student = cls(
            data["name"],
            data["age"],
            data["gender"],
            stu_id=data["stu_id"],
        )
        student.scores = dict(data.get("scores", {}))
        return student

    def __str__(self):
        return (f"{self.name}--{self.age}--{self.gender}, "
                f"成绩{self.scores}, 平均分{self.calcu_avg()}")


class Manager:
    """管理所有学生，并提供命令行菜单。"""

    def __init__(self, data_file=DATA_FILE):
        self.data_file = data_file
        self.stu_list = []
        self.load()

    # ---------- 持久化 ----------

    def load(self):
        """如果数据文件存在就读取它。"""
        Student.count = 0
        if not os.path.exists(self.data_file):
            return
        try:
            with open(self.data_file, "r", encoding="utf-8") as file:
                data = json.load(file)
        except (json.JSONDecodeError, OSError):
            print("数据文件损坏，已忽略。")
            return
        self.stu_list = [Student.from_dict(item) for item in data]
        numbers = [int(s.stu_id[-3:]) for s in self.stu_list
                   if s.stu_id[-3:].isdigit()]
        Student.count = max(numbers, default=0)

    def save(self):
        """把当前所有学生写回文件。"""
        with open(self.data_file, "w", encoding="utf-8") as file:
            json.dump(
                [student.to_dict() for student in self.stu_list],
                file,
                ensure_ascii=False,
                indent=2,
            )

    def export_csv(self, path=CSV_FILE):
        """导出全部学生到 CSV，Excel 可直接打开。"""
        with open(path, "w", newline="", encoding="utf-8-sig") as file:
            writer = csv.writer(file)
            writer.writerow(["学号", "姓名", "年龄", "性别", "成绩", "平均分"])
            for stu in self.stu_list:
                pairs = stu.scores.items()
                detail = "; ".join(f"{k}:{v}" for k, v in pairs)
                writer.writerow([stu.stu_id, stu.name, stu.age,
                                 stu.gender, detail, stu.calcu_avg()])
        return path

    # ---------- 查询 ----------

    def find_student(self, stu_id):
        """按学号查找，找不到返回 None。"""
        for stu in self.stu_list:
            if stu.stu_id == stu_id:
                return stu
        return None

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
        while not name:
            name = input("姓名不能为空，请重新输入：").strip()
        age = self.ask_age()
        gender = input("请输入性别：").strip() or "未填写"
        stu = Student(name, age, gender)
        self.stu_list.append(stu)
        self.save()
        print(f"添加成功！学号是{stu.stu_id}")

    def del_student(self):
        sid = input("请输入学号：").strip()
        target = self.find_student(sid)
        if target:
            self.stu_list.remove(target)
            self.save()
            print("删除成功！")
        else:
            print("学号有误！删除失败")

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
        stu = self.find_student(sid)
        if stu:
            pairs = self.ask_scores()
            for subject, score in pairs:
                stu.add_scores(subject, score)
            self.save()
            print("添加成功！")
        else:
            print("学号有误！")

    def run(self):
        while True:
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
    Manager().run()
