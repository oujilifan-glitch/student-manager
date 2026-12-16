"""学生信息管理系统（命令行版）。

功能：添加 / 删除学生、查看全部、录入成绩（按学科）。
数据保存在 students.json，关闭程序后再打开数据还在。
"""

import json
import os
from datetime import datetime

DATA_FILE = "students.json"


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
        if not os.path.exists(self.data_file):
            return
        try:
            with open(self.data_file, "r", encoding="utf-8") as file:
                data = json.load(file)
        except (json.JSONDecodeError, OSError):
            print("数据文件损坏，已忽略。")
            return
        self.stu_list = [Student.from_dict(item) for item in data]
        Student.count = len(self.stu_list)

    def save(self):
        """把当前所有学生写回文件。"""
        with open(self.data_file, "w", encoding="utf-8") as file:
            json.dump(
                [student.to_dict() for student in self.stu_list],
                file,
                ensure_ascii=False,
                indent=2,
            )

    # ---------- 功能 ----------

    def add_stu(self):
        name = input("请输入姓名：")
        age = input("请输入年龄：")
        gender = input("请输入性别：")
        stu = Student(name, age, gender)
        self.stu_list.append(stu)
        self.save()
        print(f"添加成功！学号是{stu.stu_id}")

    def del_student(self):
        sid = input("请输入学号：")
        target = None
        for stu in self.stu_list:
            if stu.stu_id == sid:
                target = stu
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

    def set_score(self):
        sid = input("请输入学号：")
        for stu in self.stu_list:
            if stu.stu_id == sid:
                score_str = input("请输入成绩(学科-分数, 学科-分数)")
                score_list = score_str.replace("，", ",").split(",")
                for item in score_list:
                    subject, score = item.split("-")
                    subject = subject.strip()
                    score = float(score.strip())
                    stu.add_scores(subject, score)
                self.save()
                print("添加成功！")
                return
        print("学号有误！")

    def run(self):
        while True:
            print("**********学生管理**********\n")
            print("1.添加学生")
            print("2.删除学生")
            print("3.查看所有学生")
            print("4.录入成绩")
            print("5.退出")

            choice = input("请输入操作编号：")
            if choice == "1":
                self.add_stu()
            elif choice == "2":
                self.del_student()
            elif choice == "3":
                self.show_all_stu()
            elif choice == "4":
                self.set_score()
            elif choice == "5":
                print("Good bye!")
                break
            else:
                print("输入有误，请重新输入！")


if __name__ == "__main__":
    Manager().run()
