# 用 Antigravity 做 Web 前端 —— 提示词

> 分支：`web-frontend`
> 用 Antigravity 打开 `E:\student-manager`，把下面 **「给 Antigravity 的提示词」** 整段粘进去。

## 给 Antigravity 的提示词

```text
Read README.md first. This is a command-line student grade manager
(student_manager.py, Python 3.12, standard library only).

I want a simple web UI for it. Please:

1. Keep the existing CLI working as-is.
2. Add a Flask web app in web/app.py that imports Manager and Student
   from student_manager.py and reuses its logic. Do not rewrite the
   storage or validation logic.
3. Pages/endpoints:
   - GET  /            list all students in a table
   - POST /add         add a student (name, age, gender)
   - POST /score       add a score (student_id, subject, score)
   - POST /delete/<id> delete a student
   - GET  /export.csv  download grades.csv
4. Use templates/student.html with plain HTML + a little JS. No build
   tools, no npm. Tailwind or Bootstrap via CDN is fine.
5. Add flask to requirements.txt and a short section in README.md
   about how to run the web version.
6. Add tests for the new routes in tests/ using Flask unittest.
7. After the changes, run `python -m unittest discover -s tests -t . -v`
   and show me the result.
```

## 另一种更简单的选择（Streamlit）

如果不想学 HTML/JS，把提示词换成：

```text
Add a Streamlit web UI for this student manager.

- New file web/app.py, importing Manager and Student from student_manager.py.
- Show all students in a table, a form to add a student, a form to add
  scores, and a button to export grades.csv.
- Reuse the existing validation functions (parse_age, parse_score_line).
- Add "streamlit" to requirements.txt and a "Web version" section to
  README.md explaining: streamlit run web/app.py
```

## 改完之后怎么检查

```bash
# 1. 现有测试还过不过
python -m unittest discover -s tests -t . -v

# 2. 看改了什么
git status
git diff

# 3. 满意就提交
git add .
git commit -m "Add web frontend"
git push -u origin web-frontend

# 4. 暂存未提交的改动，之后可以用 git stash pop 恢复
git stash push -u -m "Web frontend draft"
```

## 接受这次改动

```bash
git checkout main
git merge web-frontend
git push
```
