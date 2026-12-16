# 学生信息管理系统（Student Manager）

[![Tests](https://github.com/oujilifan-glitch/student-manager/actions/workflows/tests.yml/badge.svg)](https://github.com/oujilifan-glitch/student-manager/actions/workflows/tests.yml)

一个用 Python 写的**学生成绩管理工具**：命令行版（添加 / 删除学生、查看全部、按学科录入成绩、导出 CSV）+ 一个 Flask 网页版界面。

是我学习 Python 面向对象（类、继承、方法重写、`super()`、魔法方法）时做的第一个完整小程序。
Web 界面曾借助 AI 生成，初版提示词记录在 [docs/web_ui_prompt.md](docs/web_ui_prompt.md)。

**当前版本 1.1.0**，见 [更新日志与旧版对比](CHANGELOG.md)。

---

## 功能

| 功能 | 说明 |
|---|---|
| 添加学生 | 输入姓名、年龄、性别，按年份分配学号（如 `2026001`），删除后保留已分配的序号 |
| 删除学生 | 按学号删除 |
| 查看全部 | 列表显示所有学生及其成绩、平均分 |
| 录入成绩 | 一次可录多科，格式 `学科-分数, 学科-分数` |
| 数据持久化 | 自动存到 `students.json`，关掉重开数据还在 |
| 输入校验 | 年龄必须是 1–120 的整数，成绩须在 0–100 之间。CLI 可原地重输，Web 显示错误后返回首页 |
| 按学号查询 | 输入学号显示单个学生的全部信息 |
| 导出 CSV | 导出带 UTF-8 BOM 的 `grades.csv`，潜在公式前缀按文本处理 |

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

下面以 2026 年录入首位学生为例：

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

Web 版需要 Python 3.9+ 和 Flask。在项目根目录运行：

```bash
python -m pip install -r requirements.txt
python web/app.py
```

启动后在浏览器访问 `http://127.0.0.1:5000`。CLI 和 Web 默认都读写项目根目录下的 `students.json`，启动时的工作目录不影响这个路径。

- `GET /`：查看全部学生、成绩和平均分
- `POST /add`：添加学生（姓名、年龄、性别）
- `POST /score`：为指定学生录入学科成绩
- `POST /delete/<id>`：删除学生
- `GET /export.csv`：下载 `grades.csv`

Web 版默认仅监听本机，关闭调试器。未设置 `SECRET_KEY` 时，会生成本次进程专用的随机会话密钥，并在终端提示。需要跨进程或跨重启保留会话时，可通过环境变量配置同一个随机密钥。当前写入接口不要求登录，运行范围是本机学习和自用。

## 数据兼容与故障处理

- 新版可直接读取旧版的 JSON 数组，首次成功修改数据时会保存为带 `version`、`students`、`last_ids` 和 `invalid_records` 的对象。历史学号保持原值，编号从文件中可见的最大号继续。升级前已经删除且原文件里没有记录的学号无法从旧格式恢复。首次运行新版前，可将从其他工作目录生成的旧文件备份后放到项目根目录。
- CLI 和 Web 在本地磁盘上通过同目录的 `students.json.lock` 协调读写。一次修改会在锁内重新读取最新数据、更新并原子替换文件。应用运行期间需保留锁文件。CLI 将 CSV 写到当前目录，Web 直接生成下载内容。
- 整份文件无法解析或版本无效时，CLI 会显示原因并退出，Web 会返回带说明的错误页。原件会保留在原路径，备份和修复后可重新读取。
- 单条记录无效时，界面会报告数量，有效学生仍可查看和修改。第一次成功保存后，无效记录的原内容会以 JSON 字符串保存在 `invalid_records` 中。可在备份副本中解码、修正这些记录后放回 `students`，同时移除对应的隔离项。手工修改前请先关闭 CLI 和 Web。

---

## 项目结构

```text
student-manager/
├── student_manager.py          # 核心模型、持久化、校验与命令行版入口
├── student_storage.py          # 文件锁、读取与原子写入
├── web/
│   └── app.py                  # Flask Web 应用（复用 student_manager.py 逻辑）
├── templates/
│   └── student.html            # Web 页面模板
├── static/
│   ├── style.css
│   └── app.js
├── .github/workflows/tests.yml  # CLI / Web 自动测试
├── docs/web_ui_prompt.md        # 初版 Web 界面提示词
├── tests/
│   ├── test_student_manager.py # 命令行核心单元测试
│   └── test_web_app.py         # Flask Web 路由单元测试
├── students.json               # 运行后自动生成（已在 .gitignore 中）
├── README.md
├── CHANGELOG.md                 # 各版本更新说明与代码差异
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
- `Manager` 负责分配学号，把各年的最后一个已分配序号同学生记录一起保存
- `__str__` 控制 `print(stu)` 的输出

---

## 测试

运行完整套件前，先安装 Web 依赖：

```bash
python -m pip install -r requirements.txt
python -m unittest discover -s tests -t . -v
```

只想运行标准库测试时：

```bash
python -m unittest tests.test_student_manager -v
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
