# TrenTorch 简体中文

独立的 Chromium 浏览器扩展。无需替换或构建 TrenTorch 前端。此目录之外的代码沿用 TrenTorch-Web-Dev 的 eabe5755ca2a1bbd681ccf54b19ee7fbecbd72a1。

## 安装

1. 在 Chrome 打开 chrome://extensions，或在 Edge 打开 edge://extensions。
2. 开启开发者模式，点击「加载已解压的扩展程序」，选择包含 manifest.json 的 zh-CN 目录。
3. 刷新 https://trentorch.com/ 。默认显示简体中文。点击浏览器工具栏中的 TrenTorch 中文图标可切回英文，再点一次恢复中文。未固定时从扩展程序菜单打开。
4. 更新目录后，在扩展程序管理页面点击重新加载，再刷新网页。

## 范围

- 覆盖首页主要文案、导航、课程目录、题库筛选、论文列表、登录和编辑器的常用文字。词典未收录的内容保留原文。没有完整翻译所有题目、论文、提示或课程。
- 支持 trentorch.com、www.trentorch.com 以及 localhost 和 127.0.0.1 的 HTTP 5173 与 4173 端口。预览本地站点时需要使用官网对应的版本。安装扩展不会把旧版的居中首页改成新版双栏首页。
- 仅在浏览器显示时匹配文本和部分无障碍标签。不会写入答案，不修改原站文件、样式表、路由和测试。中文字符的宽度不同，换行可能不同。
- 只保存语言偏好，不请求外部翻译服务。要补充词条，请编辑 zh-CN.js；首页逐字轮播和含数字的文字单独在 translate.js 中处理。
