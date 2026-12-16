"""学生信息管理系统 Web 版（Flask）。

复用 student_manager.py 中的 Student、Manager 以及输入校验逻辑，
不重复实现存储和校验。
"""

import os
import sys
from pathlib import Path

from flask import (Flask, current_app, flash, redirect, render_template,
                   request, send_file, url_for)

ROOT_DIR = Path(__file__).resolve().parent.parent
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))

from student_manager import (  # noqa: E402
    CSV_FILE,
    DATA_FILE,
    MAX_AGE,
    MIN_AGE,
    Manager,
    Student,
    parse_age,
    parse_score_line,
)


def create_app(data_file=None, csv_file=None):
    """创建并配置 Flask 应用实例。"""
    flask_app = Flask(
        __name__,
        template_folder=str(ROOT_DIR / "templates"),
    )
    flask_app.config["SECRET_KEY"] = os.environ.get(
        "SECRET_KEY", "dev-student-manager-secret"
    )
    flask_app.config["DATA_FILE"] = os.path.abspath(
        data_file if data_file is not None else str(ROOT_DIR / DATA_FILE)
    )
    flask_app.config["CSV_FILE"] = os.path.abspath(
        csv_file if csv_file is not None else str(ROOT_DIR / CSV_FILE)
    )

    def get_manager():
        return Manager(data_file=current_app.config["DATA_FILE"])

    @flask_app.get("/")
    def index():
        manager = get_manager()
        students = manager.stu_list
        scored = [stu for stu in students if stu.scores]
        overall_avg = (
            round(sum(stu.calcu_avg() for stu in scored) / len(scored), 2)
            if scored
            else 0
        )
        return render_template(
            "student.html",
            students=students,
            min_age=MIN_AGE,
            max_age=MAX_AGE,
            total_students=len(students),
            scored_count=len(scored),
            overall_avg=overall_avg,
        )

    @flask_app.post("/add")
    def add_student():
        name = request.form.get("name", "").strip()
        age_text = request.form.get("age", "")
        gender = request.form.get("gender", "").strip() or "未填写"

        if not name:
            flash("姓名不能为空。", "error")
            return redirect(url_for("index"))

        age = parse_age(age_text)
        if age is None:
            flash(f"年龄必须是 {MIN_AGE}–{MAX_AGE} 的整数。", "error")
            return redirect(url_for("index"))

        manager = get_manager()
        stu = Student(name, age, gender)
        manager.stu_list.append(stu)
        manager.save()
        flash(f"添加成功：{stu.name}（学号 {stu.stu_id}）。", "success")
        return redirect(url_for("index"))

    @flask_app.post("/score")
    def add_score():
        student_id = request.form.get("student_id", "").strip()
        subject = request.form.get("subject", "").strip()
        score_text = request.form.get("score", "").strip()

        manager = get_manager()
        stu = manager.find_student(student_id)
        if stu is None:
            flash(f"未找到学号 {student_id or '（空）'}。", "error")
            return redirect(url_for("index"))

        if not subject or any(ch in subject for ch in (",", "，", "-")):
            parsed = None
        else:
            parsed = parse_score_line(f"{subject}-{score_text}")

        if not parsed:
            flash("科目不能为空（不能含逗号或短横线），分数须为 0–100 的数字。", "error")
            return redirect(url_for("index"))

        for subj, val in parsed:
            stu.add_scores(subj, val)
        manager.save()
        flash(
            f"已为 {stu.name}（{stu.stu_id}）录入 {subject}：{parsed[0][1]:g} 分。",
            "success",
        )
        return redirect(url_for("index"))

    @flask_app.post("/delete/<stu_id>")
    def delete_student(stu_id):
        manager = get_manager()
        target = manager.find_student(stu_id)
        if target is None:
            flash(f"学号 {stu_id} 不存在，删除失败。", "error")
            return redirect(url_for("index"))

        manager.stu_list.remove(target)
        manager.save()
        flash(f"已删除学生：{target.name}（{target.stu_id}）。", "success")
        return redirect(url_for("index"))

    @flask_app.get("/export.csv")
    def export_csv():
        manager = get_manager()
        csv_path = manager.export_csv(current_app.config["CSV_FILE"])
        return send_file(
            csv_path,
            as_attachment=True,
            download_name=CSV_FILE,
            mimetype="text/csv; charset=utf-8",
        )

    return flask_app


app = create_app()


if __name__ == "__main__":
    app.run(debug=True)
