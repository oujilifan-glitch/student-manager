# 学生信息管理系统（Student Manager）

[![Tests](https://github.com/oujilifan-glitch/student-manager/actions/workflows/tests.yml/badge.svg)](https://github.com/oujilifan-glitch/student-manager/actions/workflows/tests.yml)

一个用 Python 写的**学生成绩管理工具**：命令行版（添加 / 删除学生、查看全部、按学科录入成绩、导出 CSV）+ 一个 Flask 网页版界面。

是我学习 Python 面向对象（类、继承、方法重写、`super()`、魔法方法）时做的第一个完整小程序。

---

## 功能

| 功能 | 说明 |
|---|---|
| 添加学生 | 输入姓名、年龄、性别，自动生成学号（如 `2026001`） |
| 删除学生 | 按学号删除 |
| 查看全部 | 列表显示所有学生及其成绩、平均分 |
| 录入成绩 | 一次可录多科，格式 `学科-分数, 学科-分数` |
| 数据持久化 | 自动存到 `students.json`，关掉重开数据还在 |
| 输入校验 | 年龄必须是 1–120 的整数，成绩 0–100；输错会提示重输 |
| 按学号查询 | 输入学号显示单个学生的全部信息 |
| 导出 CSV | 生成 `grades.csv`，Excel 可直接打开 |

---

## 运行

环境：Python 3.8+（**无需第三方库**）

```bash
python student_manager.py
```

运行后进入菜单：

```text
**********学生管理**********

1.添加学生
2.删除学生
3.查看所有学生
4.录入成绩
5.按学号查询
6.导出CSV
7.退出
请输入操作编号：
```

示例流程：

```text
请输入操作编号：1
请输入姓名：张三
请输入年龄：18
请输入性别：男
添加成功！学号是2026001

请输入操作编号：4
请输入学号：2026001
请输入成绩(学科-分数, 学科-分数)：Math-90,English-80
添加成功！

请输入操作编号：3
张三--18--男, 成绩{'Math': 90.0, 'English': 80.0}, 平均分85.0
```

---

## Web 版运行

命令行版无需任何第三方依赖；如果要启动 Web 界面，先安装 Flask：

```bash
pip install -r requirements.txt
python web/app.py
```

启动后在浏览器访问 `http://127.0.0.1:5000` 即可使用（与命令行版共用同一份 `students.json` 数据文件与校验逻辑）：

![Web 界面预览](docs/web_preview.png)

- `GET /`：查看全部学生、成绩和平均分
- `POST /add`：添加学生（姓名、年龄、性别）
- `POST /score`：为指定学生录入学科成绩
- `POST /delete/<id>`：删除学生
- `GET /export.csv`：下载 `grades.csv`

---

## 项目结构

```text
student-manager/
├── student_manager.py          # 核心模型、持久化、校验与命令行版入口
├── web/
│   ├── __init__.py
│   └── app.py                  # Flask Web 应用（复用 student_manager.py 逻辑）
├── templates/
│   └── student.html            # Web 页面模板（纯 HTML/CSS/少量 JS）
├── tests/
│   ├── __init__.py
│   ├── test_student_manager.py # 命令行核心单元测试
│   └── test_web_app.py         # Flask Web 路由单元测试
├── students.json               # 运行后自动生成（已在 .gitignore 中）
├── README.md
├── LICENSE
├── .gitignore
└── requirements.txt
```

---

## 类设计

```text
Person            ← 基类：name / age / gender
  └── Student     ← 子类：加 stu_id / scores，重写 __str__
Manager           ← 管理 student 列表 + 命令行菜单
```

- `Student.__init__` 用 `super().__init__(...)` 复用父类初始化
- `Student` 用类属性 `count` 给学号编号
- `__str__` 控制 `print(stu)` 的输出

---

## 测试

```bash
python -m unittest discover -s tests -t . -v
```

预期输出：

```text
Ran 33 tests in 0.24s

OK
```

---

## 后续可做

- [x] 成绩持久化（保存到 students.json）
- [x] 输入校验（年龄必须是数字、成绩 0–100）
- [x] 按学号查询单个学生
- [x] 导出成绩到 CSV
- [ ] 用 `argparse` 改成子命令模式

---

## License

MIT
