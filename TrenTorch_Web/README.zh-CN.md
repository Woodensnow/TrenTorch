# TrenTorch 网页原生双语版

此分支以 TrenTorch-Web-Dev 为基础。网页直接加载简体中文词典，不依赖扩展、在线翻译服务或浏览器翻译。首次打开时跟随浏览器首选语言，点击导航栏主题按钮旁的「中」或「EN」即可切换。窄屏请打开导航菜单，手机做题时使用编辑器的更多菜单。选择保存在当前站点的浏览器本地存储中。

## 本地预览

在 TrenTorch_Web 目录使用符合 package-lock.json 依赖要求的 Node.js（本次验证用 26.15.0）和 Git Bash。若之前运行过旧版，请先停止它。不要覆盖已有的本地配置。

```bash
[ -f .env ] || cp .env.example .env
npm ci
PUBLIC_SUPABASE_URL=http://127.0.0.1:54321 PUBLIC_SUPABASE_ANON_KEY=local-preview npm run dev
```

命令中的占位值只适用于预览。使用真实登录、同步和提交功能时，请根据上游说明配置自己的 Supabase 等服务，移除占位环境变量并运行 npm run dev。不要提交 .env。若曾安装仓库根目录下的独立扩展，请在本地预览时停用，避免二次翻译。

## 翻译范围

界面词典在 data/i18n/zh-CN.json。首页轮播先翻译完整词组，再使用原站的逐字动画。课程目录、题库、账户、每日一题、论文和编辑器接入了常用界面文案。未覆盖的内容仍显示英文。

网页已完整内置全站全部 **2,040 道题**（涵盖 01–12 全部 12 卷核心课程共 976 题、综合题库 Problemset 250 题、论文复现 360 题及 DSA 算法表 454 题）与全部分类章节标题的简体中文译文。中文模式下可以在课程目录搜索中文或英文题名。进入题目后可阅读导读、题面、提示、原理和解题思路。题解和提示沿用原有的解锁和显示条件。代码、判题用例和题目 ID 保持原样。

题名保存在 `data/i18n/question-titles.zh-CN.json`，正文保存在 `data/i18n/questions.zh-CN.json`，均以题目 ID 为键。构建时每个题目页面只取自己的译文。译文经过模型翻译和部分校订，如有疑问可随时切回英文核对。

## 验证

```bash
npm run test:unit -- --run processes/ide-content/questions.zh-CN.spec.ts platform/routes/page.svelte.spec.ts platform/components/Navbar.svelte.spec.ts platform/routes/problemset/page.svelte.spec.ts platform/components/ide/CodeEditor.svelte.spec.ts platform/components/ide/GuidePane.zh.svelte.spec.ts
npm run build
```
