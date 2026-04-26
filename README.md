# CV Textual Viewer

基于 Python Textual 的简历展示工具，支持在线 TUI 浏览与 PDF 导出。数据与程序完全解耦，简历数据存放在 SQLite 中。

## 项目结构

```
CV/
├── cv_app/               # 主程序包
│   ├── app.py            # Textual 主应用
│   ├── database.py       # SQLite 数据访问层
│   ├── models.py         # 数据模型
│   ├── pdf_exporter.py   # PDF 导出器
│   ├── fonts/            # PDF 中文字体
│   └── widgets/          # UI 组件
├── cv_data/              # 数据库目录
├── init_db.py            # 初始化示例数据
├── main.py               # CLI 入口
└── requirements.txt
```

## 安装依赖

```bash
pip install -r requirements.txt
```

## 初始化数据

```bash
python init_db.py
```

数据库将创建在 `cv_data/resume.db`，并填充示例数据。你可以直接修改 `init_db.py` 或连接数据库编辑内容。

## 使用方式

### 在线浏览（TUI）

```bash
python main.py
```

- 界面分为三部分，占比 **1:2:1**
  - 上部：联系方式 + 基础介绍/技能介绍（左右分栏）
  - 中部：工作经历列表，点击条目查看详细 Markdown 说明，按 `← Back` 返回
  - 下部：其他信息列表，同样支持点击查看详情

### Web 在线浏览

```bash
python main.py --web
# 默认在 http://127.0.0.1:8080 启动只读浏览页面

# 指定地址和端口
python main.py --web --host 0.0.0.0 --port 9000
```

浏览器中以网页形式展示简历，布局与 TUI 一致（1:2:1），点击工作经历/其他信息条目可展开查看详细 Markdown 内容。

### Web 在线编辑

```bash
python main.py --edit
# 默认在 http://127.0.0.1:5000 启动编辑器

# 指定地址和端口
python main.py --edit --host 0.0.0.0 --port 8080
```

浏览器打开后可直接增删改查所有简历数据，修改即时保存到 SQLite。

### 导出 PDF

```bash
# 默认导出：只包含联系方式、简介、列表主题与简述
python main.py --pdf resume.pdf

# 完整导出：同时包含所有详细 Markdown 内容
python main.py --pdf resume.pdf --full-detail
```

## 数据表说明

| 表名 | 说明 |
|------|------|
| `contact` | 联系方式（邮箱、电话、GitHub 等） |
| `intro` | 简介（`basic` 基础介绍 / `skills` 技能介绍） |
| `experience` | 工作经历（时间、公司、简述、详细 Markdown） |
| `other_info` | 其他信息（标题、简述、详细 Markdown） |
