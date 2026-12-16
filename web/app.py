"""学生信息管理系统 Web 版（Flask）。"""

import io
import os
import secrets
import sys
from pathlib import Path

from flask import Flask, flash, redirect, render_template, request, send_file, url_for

ROOT_DIR = Path(__file__).resolve().parent.parent
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))

from student_manager import (  # noqa: E402
    CSV_FILE,
    DATA_FILE,
    MAX_AGE,
    MAX_NAME_LENGTH,
    MAX_SUBJECT_LENGTH,
    MIN_AGE,
    Manager,
    StudentNotFound,
    parse_age,
)
from student_storage import DataError


def create_app(data_file=None, secret_key=None):
    """创建并配置 Flask 应用实例。"""
    flask_app = Flask(
        __name__,
        template_folder=str(ROOT_DIR / "templates"),
        static_folder=str(ROOT_DIR / "static"),
    )
    key = secret_key or os.environ.get("SECRET_KEY")
    if not key:
        key = secrets.token_hex(32)
        flask_app.logger.warning("未设置 SECRET_KEY，使用本次进程的随机会话密钥。")
    flask_app.config["SECRET_KEY"] = key
    flask_app.config["DATA_FILE"] = data_file if data_file is not None else DATA_FILE

    def get_manager():
        return Manager(data_file=flask_app.config["DATA_FILE"])

    @flask_app.errorhandler(DataError)
    def storage_error(error):
        return render_template("student.html", storage_error=str(error)), 503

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
            max_name_length=MAX_NAME_LENGTH,
            max_subject_length=MAX_SUBJECT_LENGTH,
            invalid_count=manager.invalid_count,
            total_students=len(students),
            scored_count=len(scored),
            overall_avg=overall_avg,
        )

    @flask_app.post("/add")
    def add_student():
        name = request.form.get("name", "")
        age = parse_age(request.form.get("age", ""))
        gender = request.form.get("gender", "")
        try:
            stu = get_manager().add_student(name, age, gender)
        except ValueError as exc:
            flash(str(exc), "error")
        else:
            flash(f"添加成功：{stu.name}（学号 {stu.stu_id}）。", "success")
        return redirect(url_for("index"))

    @flask_app.post("/score")
    def add_score():
        student_id = request.form.get("student_id", "").strip()
        subject = request.form.get("subject", "").strip()
        score = request.form.get("score", "")
        try:
            stu = get_manager().record_scores(student_id, [(subject, score)])
        except ValueError as exc:
            flash(str(exc), "error")
        except StudentNotFound:
            flash(f"未找到学号 {student_id or '（空）'}。", "error")
        else:
            flash(f"已为 {stu.name}（{stu.stu_id}）录入 {subject}：{stu.scores[subject]:g} 分。", "success")
        return redirect(url_for("index"))

    @flask_app.post("/delete/<stu_id>")
    def delete_student(stu_id):
        try:
            target = get_manager().delete_student(stu_id)
        except StudentNotFound:
            flash(f"学号 {stu_id} 不存在，删除失败。", "error")
        else:
            flash(f"已删除学生：{target.name}（{target.stu_id}）。", "success")
        return redirect(url_for("index"))

    @flask_app.get("/export.csv")
    def export_csv():
        output = io.StringIO(newline="")
        get_manager().write_csv(output)
        content = io.BytesIO(output.getvalue().encode("utf-8-sig"))
        return send_file(
            content,
            as_attachment=True,
            download_name=CSV_FILE,
            mimetype="text/csv",
        )

    return flask_app


app = create_app()


if __name__ == "__main__":
    app.run(host="127.0.0.1", debug=False)
