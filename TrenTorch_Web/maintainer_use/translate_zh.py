#!/usr/bin/env python3
"""
用本地大模型把 TrenTorch 翻译成简体中文（一个脚本，三个子命令）。

  readmes    题面：TrenTorch_Web/data/app_data/**/README.md
  questions  题目列表：TrenTorch_Web/data/questions.ts（大类、章节、题目标题、话题）
  md         普通 Markdown 文档（默认：根目录 README.md、TrenTorch_CLI/docs/*.md）
  all        依次执行以上三项

只依赖 Python 标准库，调用任何 OpenAI 兼容接口：
  Ollama     http://localhost:11434/v1
  LM Studio  http://localhost:1234/v1
  llama.cpp  http://localhost:8080/v1
  vLLM       http://localhost:8000/v1

做了什么保护：
  * 代码块、行内代码、$$公式$$、$公式$、HTML 标签和注释、链接地址
    先替换成 ⟦0⟧ ⟦1⟧ … 占位符，翻译完再换回来。
  * 每块译文都会校验（占位符、标题数量、长度比例、是否含中文），
    不通过就重试；多次失败则该块保留英文，并写入失败日志。
  * 每块结果按原文哈希缓存到 JSON，中断后重跑会自动跳过已翻译部分。
  * readmes：frontmatter 只翻译 title（name 是题目 ID，会被别的题的 tests.py
    引用）；`## Statement / Theory / Explanation` 原样保留，并用与
    processes/curriculum-build/parse-readme.mjs 相同的正则校验，不通过不写文件。
  * questions：很多题目的 slug（网址和做题记录的 key）是从英文标题自动生成的，
    脚本会先把每道题当前的 slug 固定写进代码，再翻译标题，slug 一个都不会变。
    id、难度（Easy/Medium/Hard）不翻译。
  * md：根目录 README 里 CI 用的 <!-- question-count --> 等注释标记原样保留。

用法（在 TrenTorch_Web 目录下执行）：
  # 先试 3 篇题面，只打印不写盘：
  python maintainer_use/translate_zh.py readmes --model qwen3:8b --limit 3 --dry-run
  # 全部翻译：
  python maintainer_use/translate_zh.py all --model qwen3:8b
  # 单独翻某部分：
  python maintainer_use/translate_zh.py readmes   --model qwen3:8b --only data/app_data/07-vision
  python maintainer_use/translate_zh.py questions --model qwen3:8b
  python maintainer_use/translate_zh.py md        --model qwen3:8b ../README.md

翻完后检查：
  npm run curriculum:build   # 题面能否全部构建
  npm run check              # questions.ts 类型检查
  npm run format             # questions.ts 行长变化后重新排版
想撤销：git checkout -- .  （在仓库根目录）

不包含：网页界面（.svelte）里的文字、.py 文件里的注释和报错信息。
界面文字散落在模板和脚本里，需要先抽取成消息文件再翻译，不适合让模型直接改代码。
"""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import re
import sys
import time
import urllib.error
import urllib.request
from pathlib import Path

PROMPT_VERSION = "1"

WEB_ROOT = Path(__file__).resolve().parent.parent
REPO_ROOT = WEB_ROOT.parent
DEFAULT_DATA_DIR = WEB_ROOT / "data" / "app_data"
QUESTIONS_TS = WEB_ROOT / "data" / "questions.ts"
DEFAULT_MD_FILES = [REPO_ROOT / "README.md", *sorted((REPO_ROOT / "TrenTorch_CLI" / "docs").glob("*.md"))]
DEFAULT_CACHE = WEB_ROOT / "maintainer_use" / ".translate_cache.json"
DEFAULT_FAIL_LOG = WEB_ROOT / "maintainer_use" / "translate_failures.log"

GLOSSARY = {
    "tensor": "张量",
    "gradient": "梯度",
    "backpropagation": "反向传播",
    "backward pass": "反向传播",
    "forward pass": "前向传播",
    "loss": "损失",
    "loss function": "损失函数",
    "weight": "权重",
    "bias": "偏置",
    "kernel": "卷积核",
    "convolution": "卷积",
    "pooling": "池化",
    "stride": "步长",
    "padding": "填充",
    "broadcasting": "广播",
    "batch": "批次",
    "mini-batch": "小批量",
    "epoch": "轮次",
    "learning rate": "学习率",
    "optimizer": "优化器",
    "activation function": "激活函数",
    "embedding": "嵌入",
    "attention": "注意力",
    "layer": "层",
    "feature": "特征",
    "label": "标签",
    "overfitting": "过拟合",
    "regularization": "正则化",
    "dropout": "Dropout",
    "normalization": "归一化",
    "hint": "提示",
    "constraints": "约束",
    "statement": "题目描述",
    "theory": "原理",
    "explanation": "讲解",
    "oracle solution": "参考解答",
    "starter code": "初始代码",
}

SYSTEM_PROMPT = """You are a professional technical translator. Translate the user's Markdown text from English into Simplified Chinese. The text is part of a machine-learning course where students implement a deep-learning framework in NumPy.

Rules:
1. Output ONLY the translated text. No explanations, no preface such as "Here is the translation", no notes.
2. Tokens like ⟦0⟧, ⟦1⟧, ⟦12⟧ stand for code, math or HTML. Copy every one exactly as written, exactly once, in a sensible position. Never translate, change, remove, or add them.
3. Keep the Markdown structure exactly: headings (#), list markers, bold/italic markers, tables, line breaks and blank lines.
4. Keep library, function and model names in English (NumPy, PyTorch, ReLU, Adam, softmax, etc.).
5. Use natural, fluent Chinese suitable for a textbook. Use Chinese punctuation in Chinese sentences.
6. Use these translations consistently:
{glossary}"""

# ---------------------------------------------------------------------------
# 占位符保护
# ---------------------------------------------------------------------------

# 顺序很重要：先长后短，先块级后行内。
PROTECT_PATTERNS = [
    re.compile(r"```[\s\S]*?```"),                     # 代码块
    re.compile(r"<!--[\s\S]*?-->"),                    # HTML 注释（CI 标记等）
    re.compile(r"\$\$[\s\S]*?\$\$"),                   # 块级公式
    re.compile(r"\\\[[\s\S]*?\\\]"),                   # \[ ... \]
    re.compile(r"`[^`\n]+`"),                          # 行内代码
    re.compile(r"(?<![\\$A-Za-z0-9_])\$(?!\s)[^$\n]+?(?<!\s)\$(?![A-Za-z0-9_$])"),  # 行内公式
    re.compile(r"\\\(.+?\\\)"),                        # \( ... \)
    re.compile(r"</?[A-Za-z][^<>\n]*>"),               # HTML 标签
    re.compile(r"\]\([^)\s]+\)"),                      # 链接地址 ](url)
    re.compile(r"https?://\S+"),                       # 裸链接
]

PH_RE = re.compile(r"⟦\s*(\d+)\s*⟧")


def protect(text: str) -> tuple[str, list[str]]:
    store: list[str] = []

    def repl(m: re.Match) -> str:
        store.append(m.group(0))
        return f"⟦{len(store) - 1}⟧"

    for pat in PROTECT_PATTERNS:
        # 已经替换成占位符的部分不会再被匹配（⟦ ⟧ 不在任何模式里）
        text = pat.sub(repl, text)
    return text, store


def restore(text: str, store: list[str]) -> str:
    # 占位符可能嵌套（例如链接文字里有行内代码），循环还原直到没有占位符
    for _ in range(5):
        new = PH_RE.sub(lambda m: store[int(m.group(1))], text)
        if new == text:
            break
        text = new
    return text


# ---------------------------------------------------------------------------
# 分块
# ---------------------------------------------------------------------------


def split_chunks(section: str, max_chars: int) -> list[str]:
    """按标题（#、##、### …）切块；单个小节太长再按空行（段落）切。

    返回的块用 "\n\n" 拼回即可还原（小节之间本来就是空行分隔）。
    """
    parts = re.split(r"\n\s*\n", section.strip("\n"))
    chunks: list[str] = []
    cur: list[str] = []
    cur_len = 0
    for p in parts:
        starts_heading = re.match(r"#{1,6} ", p.lstrip()) is not None
        if cur and (starts_heading or cur_len + len(p) > max_chars):
            chunks.append("\n\n".join(cur))
            cur, cur_len = [], 0
        cur.append(p)
        cur_len += len(p) + 2
    if cur:
        chunks.append("\n\n".join(cur))
    return chunks


def needs_translation(chunk: str) -> bool:
    bare = PH_RE.sub("", chunk)
    return len(re.findall(r"[A-Za-z]", bare)) >= 3


# ---------------------------------------------------------------------------
# 模型调用
# ---------------------------------------------------------------------------


class LLM:
    def __init__(self, args: argparse.Namespace):
        self.url = args.base_url.rstrip("/") + "/chat/completions"
        self.model = args.model
        self.temperature = args.temperature
        self.timeout = args.timeout
        self.api_key = args.api_key or os.environ.get("OPENAI_API_KEY", "local")
        self.no_think = not args.allow_think
        self.template_kwargs = not args.no_template_kwargs
        glossary = "\n".join(f"   - {en} → {zh}" for en, zh in GLOSSARY.items())
        self.system = SYSTEM_PROMPT.format(glossary=glossary)

    def chat(self, user: str, max_tokens: int, system: str | None = None) -> str:
        if self.no_think:
            user = user + "\n\n/no_think"
        body: dict = {
            "model": self.model,
            "messages": [
                {"role": "system", "content": system or self.system},
                {"role": "user", "content": user},
            ],
            "temperature": self.temperature,
            "max_tokens": max_tokens,
            "stream": False,
        }
        if self.no_think and self.template_kwargs:
            body["chat_template_kwargs"] = {"enable_thinking": False}  # vLLM / llama.cpp
            body["think"] = False  # Ollama
        req = urllib.request.Request(
            self.url,
            data=json.dumps(body).encode("utf-8"),
            headers={
                "Content-Type": "application/json",
                "Authorization": f"Bearer {self.api_key}",
            },
        )
        with urllib.request.urlopen(req, timeout=self.timeout) as resp:
            data = json.loads(resp.read().decode("utf-8"))
        return clean_output(data["choices"][0]["message"]["content"] or "")


def clean_output(text: str) -> str:
    text = re.sub(r"<think>[\s\S]*?</think>", "", text)
    text = re.sub(r"^[\s\S]*?</think>", "", text)  # 只有结束标签的情况
    text = text.strip()
    # 去掉整体包裹的 ``` 代码围栏（输入里代码块已被占位符替换，不会误伤）
    m = re.fullmatch(r"```[\w-]*\n([\s\S]*?)\n```", text)
    if m:
        text = m.group(1).strip()
    text = re.sub(r"^(译文|翻译|标题|中文标题|以下是(翻译|译文)[^\n]*?)[:：]\s*\n?", "", text)
    # 统一被模型改写过的占位符，例如 【3】、[[3]]、⟦ 3 ⟧
    text = re.sub(r"[【\[]{1,2}\s*(\d+)\s*[】\]]{1,2}", lambda m: f"⟦{m.group(1)}⟧", text)
    text = PH_RE.sub(lambda m: f"⟦{m.group(1)}⟧", text)
    return text


# ---------------------------------------------------------------------------
# 校验
# ---------------------------------------------------------------------------


def validate_chunk(src: str, out: str) -> str | None:
    """返回 None 表示通过，否则返回失败原因。"""
    if not out:
        return "空输出"
    src_ph = sorted(PH_RE.findall(src), key=int)
    out_ph = sorted(PH_RE.findall(out), key=int)
    if src_ph != out_ph:
        return f"占位符不一致: 原文 {src_ph} 译文 {out_ph}"
    heading = re.compile(r"^#{1,6} ", re.M)
    if len(heading.findall(src)) != len(heading.findall(out)):
        return "标题数量不一致"
    if re.search(r"^## (Statement|Theory|Explanation)\b", out, re.M) and not re.search(
        r"^## ", src, re.M
    ):
        return "多出了二级标题"
    bare_src = PH_RE.sub("", src)
    bare_out = PH_RE.sub("", out)
    if len(re.findall(r"[A-Za-z]", bare_src)) >= 20 and not re.search(r"[\u4e00-\u9fff]", bare_out):
        return "译文里没有中文"
    ratio = len(bare_out) / max(1, len(bare_src))
    if len(bare_src) > 80 and not (0.15 <= ratio <= 1.6):
        return f"长度比例异常 {ratio:.2f}"
    return None


SECTION_RE = re.compile(
    r"^\s*## Statement\n([\s\S]*?)\n## Theory\n([\s\S]*?)\n## Explanation\n([\s\S]*)$"
)
FRONT_RE = re.compile(r"^---\n([\s\S]*?)\n---\n([\s\S]*)$")


def validate_readme(text: str) -> str | None:
    m = FRONT_RE.match(text)
    if not m:
        return "frontmatter 损坏"
    keys = {line.split(":", 1)[0].strip() for line in m.group(1).split("\n") if ":" in line}
    for k in ("name", "title", "tags", "difficulty"):
        if k not in keys:
            return f"frontmatter 缺少 {k}"
    if not SECTION_RE.match(m.group(2)):
        return "## Statement / Theory / Explanation 结构损坏"
    return None


# ---------------------------------------------------------------------------
# 缓存
# ---------------------------------------------------------------------------


class Cache:
    def __init__(self, path: Path, model: str):
        self.path = path
        self.model = model
        self.data: dict[str, str] = {}
        if path.exists():
            self.data = json.loads(path.read_text("utf-8"))
        self.dirty = 0

    def key(self, kind: str, text: str) -> str:
        h = hashlib.sha256(f"{PROMPT_VERSION}\0{self.model}\0{kind}\0{text}".encode()).hexdigest()
        return h[:32]

    def get(self, kind: str, text: str) -> str | None:
        return self.data.get(self.key(kind, text))

    def put(self, kind: str, text: str, value: str) -> None:
        self.data[self.key(kind, text)] = value
        self.dirty += 1
        if self.dirty >= 5:
            self.flush()

    def flush(self) -> None:
        if not self.dirty:
            return
        tmp = self.path.with_suffix(".tmp")
        tmp.write_text(json.dumps(self.data, ensure_ascii=False, indent=0), "utf-8")
        tmp.replace(self.path)
        self.dirty = 0


# ---------------------------------------------------------------------------
# 翻译流程
# ---------------------------------------------------------------------------


class Translator:
    def __init__(self, args: argparse.Namespace):
        self.args = args
        self.llm = LLM(args)
        self.cache = Cache(Path(args.cache), args.model)
        self.failures: list[str] = []
        self.calls = 0

    def _call_with_retry(self, prompt: str, src: str, max_tokens: int, label: str) -> str | None:
        last_err = ""
        for attempt in range(1, self.args.retries + 2):
            try:
                self.calls += 1
                out = self.llm.chat(prompt, max_tokens)
            except (urllib.error.URLError, TimeoutError, KeyError, json.JSONDecodeError) as e:
                last_err = f"请求失败: {e}"
                time.sleep(min(30, 2 ** attempt))
                continue
            err = validate_chunk(src, out)
            if err is None:
                return out
            last_err = err
            if self.args.verbose:
                print(f"    重试 {attempt}: {err}", file=sys.stderr)
        self.failures.append(f"{label}: {last_err}")
        return None

    def translate_chunk(self, chunk: str, label: str) -> str:
        if not needs_translation(chunk):
            return chunk
        cached = self.cache.get("chunk", chunk)
        if cached is not None:
            return cached
        max_tokens = max(512, int(len(chunk) * 1.2))
        out = self._call_with_retry(chunk, chunk, max_tokens, label)
        if out is None:
            return chunk  # 保留英文
        self.cache.put("chunk", chunk, out)
        return out

    def translate_section(self, section: str, label: str) -> str:
        protected, store = protect(section)
        chunks = split_chunks(protected, self.args.max_chars)
        out = [self.translate_chunk(c, f"{label} 第{i + 1}块") for i, c in enumerate(chunks)]
        return restore("\n\n".join(out), store)

    def translate_short(self, text: str, what: str, label: str) -> str:
        """翻译一行短文本（标题、章节名、话题），失败时返回原文。"""
        cached = self.cache.get("short:" + what, text)
        if cached is not None:
            return cached
        protected, store = protect(text)
        if not needs_translation(protected):
            return text
        prompt = (
            f"Translate this {what} into concise Simplified Chinese. "
            "Output only the translation on one line.\n\n" + protected
        )
        out = self._call_with_retry(prompt, protected, 128, f"{label} {text!r}")
        if out is None:
            return text
        out = restore(out.splitlines()[0].strip().strip("\"'「」《》“”"), store)
        if not out or out.startswith("[") or "\n" in out:
            return text
        self.cache.put("short:" + what, text, out)
        return out

    def translate_title(self, title: str, label: str) -> str:
        quoted = len(title) >= 2 and title[0] == title[-1] and title[0] in "\"'"
        bare = title[1:-1] if quoted else title
        out = self.translate_short(bare, "lesson title", label)
        return f'"{out}"' if quoted else out

    def translate_file(self, path: Path) -> str | None:
        raw = path.read_text("utf-8")
        if validate_readme(raw) is not None:
            return None  # 不是题面（例如作者指南），跳过
        label = display(path)
        front, body = FRONT_RE.match(raw).groups()

        front_lines = []
        for line in front.split("\n"):
            key, sep, value = line.partition(":")
            if sep and key.strip() == "title" and not self.args.keep_titles:
                value = " " + self.translate_title(value.strip(), label)
            front_lines.append(key + sep + value)

        statement, theory, explanation = SECTION_RE.match(body).groups()
        new_body = (
            "## Statement\n\n"
            + self.translate_section(statement, f"{label} Statement")
            + "\n\n## Theory\n\n"
            + self.translate_section(theory, f"{label} Theory")
            + "\n\n## Explanation\n\n"
            + self.translate_section(explanation, f"{label} Explanation")
            + "\n"
        )
        result = "---\n" + "\n".join(front_lines) + "\n---\n\n" + new_body
        err = validate_readme(result)
        if err:
            self.failures.append(f"{label}: 整篇校验失败（未写入）: {err}")
            return None
        return result


    # ---- md ---------------------------------------------------------------

    def translate_markdown(self, path: Path) -> str | None:
        raw = path.read_text("utf-8")
        label = display(path)
        out = self.translate_section(raw, label)
        if "⟦" in out and "⟦" not in raw:
            self.failures.append(f"{label}: 占位符未完全还原（未写入）")
            return None
        heading = re.compile(r"^#{1,6} ", re.M)
        if len(heading.findall(protect(raw)[0])) != len(heading.findall(protect(out)[0])):
            self.failures.append(f"{label}: 标题数量变化（未写入）")
            return None
        return out + ("\n" if raw.endswith("\n") else "")

    # ---- questions.ts -------------------------------------------------------

    def translate_questions_ts(self, path: Path) -> str | None:
        src = pin_slugs(path.read_text("utf-8"))
        label = display(path)
        targets: list[tuple[int, int, str, str]] = []  # (start, end, 原文, 类型)

        for m in re.finditer(r"^\s*title:\s*(" + TS_STR + r")", src, re.M):
            targets.append((m.start(1), m.end(1), ts_unquote(m.group(1)), "curriculum part title"))
        for start, end in mktrack_spans(src):
            span = src[start:end]
            head = re.match(r"mkTrack\(\s*(" + TS_STR + r")\s*,\s*\[([^\]]*)\]", span)
            if head:
                targets.append((start + head.start(1), start + head.end(1), ts_unquote(head.group(1)), "course topic name"))
                for t in re.finditer(TS_STR, head.group(2)):
                    off = start + head.start(2) + t.start()
                    targets.append((off, off + len(t.group(0)), ts_unquote(t.group(0)), "course topic name"))
            for it in ITEM_RE.finditer(span):
                targets.append((start + it.start(1), start + it.end(1), ts_unquote(it.group(1)), "exercise title"))

        targets.sort()
        uniq = {(text, what) for _, _, text, what in targets}
        print(f"  questions.ts：{len(targets)} 处文字，去重后 {len(uniq)} 条", flush=True)
        done: dict[tuple[str, str], str] = {}
        for i, (text, what) in enumerate(sorted(uniq), 1):
            done[(text, what)] = self.translate_short(text, what, label)
            if self.args.verbose or i % 25 == 0:
                print(f"    {i}/{len(uniq)}", flush=True)

        out = src
        for start, end, text, what in reversed(targets):
            out = out[:start] + ts_quote(done[(text, what)]) + out[end:]
        return out


TS_STR = r"""'(?:[^'\\\n]|\\.)*'|"(?:[^"\\\n]|\\.)*\""""
ITEM_RE = re.compile(
    r"\[\s*(" + TS_STR + r")\s*,\s*'(Easy|Medium|Hard)'\s*(?:,\s*(" + TS_STR + r")\s*)?,?\s*\]"
)


def ts_unquote(lit: str) -> str:
    return re.sub(r"\\(.)", r"\1", lit[1:-1])


def ts_quote(text: str) -> str:
    return "'" + text.replace("\\", "\\\\").replace("'", "\\'") + "'"


def slugify(title: str) -> str:
    """与 data/questions.ts 里的 slugify 完全一致。"""
    s = re.sub(r"[()/]", "", title.lower())
    s = re.sub(r"[^a-z0-9]+", "-", s)
    return re.sub(r"(^-|-$)", "", s)


def mktrack_spans(src: str) -> list[tuple[int, int]]:
    starts = [m.start() for m in re.finditer(r"mkTrack\(", src)]
    # 跳过函数定义本身（function mkTrack(）
    starts = [p for p in starts if not src[max(0, p - 9):p].endswith("function ")]
    return [(p, starts[i + 1] if i + 1 < len(starts) else len(src)) for i, p in enumerate(starts)]


def pin_slugs(src: str) -> str:
    """把没有显式 slug 的题目补上当前自动生成的 slug，翻译标题后 slug 不变。"""
    edits: list[tuple[int, str]] = []
    for start, end in mktrack_spans(src):
        span = src[start:end]
        head = re.match(r"mkTrack\(\s*(" + TS_STR + r")", span)
        if not head:
            continue
        name = ts_unquote(head.group(1))
        for it in ITEM_RE.finditer(span):
            if it.group(3) is None:
                slug = slugify(f"{name} {ts_unquote(it.group(1))}")
                edits.append((start + it.end(2) + 1, ", " + ts_quote(slug)))
    for pos, text in reversed(edits):
        src = src[:pos] + text + src[pos:]
    return src


def display(path: Path) -> str:
    try:
        return str(path.resolve().relative_to(REPO_ROOT))
    except ValueError:
        return str(path)


def main() -> int:
    common = argparse.ArgumentParser(add_help=False)
    common.add_argument("--base-url", default="http://localhost:11434/v1", help="OpenAI 兼容接口地址")
    common.add_argument("--model", required=True, help="模型名，例如 qwen3:8b")
    common.add_argument("--api-key", default=None)
    common.add_argument("--dry-run", action="store_true", help="只打印结果，不写文件")
    common.add_argument("--max-chars", type=int, default=2500, help="每块最大字符数（小模型建议 1500~3000）")
    common.add_argument("--temperature", type=float, default=0.2)
    common.add_argument("--retries", type=int, default=2)
    common.add_argument("--timeout", type=int, default=600, help="单次请求超时秒数")
    common.add_argument("--allow-think", action="store_true", help="不关闭 Qwen3 思考模式")
    common.add_argument(
        "--no-template-kwargs",
        action="store_true",
        help="不发送 chat_template_kwargs/think 字段（接口报 400 时使用）",
    )
    common.add_argument("--cache", default=str(DEFAULT_CACHE))
    common.add_argument("--fail-log", default=str(DEFAULT_FAIL_LOG))
    common.add_argument("-v", "--verbose", action="store_true")

    readme_opts = argparse.ArgumentParser(add_help=False)
    readme_opts.add_argument("--data-dir", default=str(DEFAULT_DATA_DIR))
    readme_opts.add_argument("--only", default=None, help="只翻译该路径（目录或文件）下的题目")
    readme_opts.add_argument("--limit", type=int, default=0, help="最多处理几篇（0 = 不限）")
    readme_opts.add_argument("--keep-titles", action="store_true", help="不翻译 frontmatter 的 title")

    ap = argparse.ArgumentParser(description="用本地模型把 TrenTorch 翻译成简体中文")
    sub = ap.add_subparsers(dest="cmd", required=True)
    sub.add_parser("readmes", parents=[common, readme_opts], help="翻译题面 README")
    q = sub.add_parser("questions", parents=[common], help="翻译 data/questions.ts")
    q.add_argument("--file", default=str(QUESTIONS_TS))
    md = sub.add_parser("md", parents=[common], help="翻译 Markdown 文档")
    md.add_argument("files", nargs="*", help="要翻译的 .md 文件（默认：根目录 README 和 CLI 文档）")
    md.add_argument("--suffix", default="", help="另存为新文件，例如 .zh-CN 会生成 README.zh-CN.md")
    sub.add_parser("all", parents=[common, readme_opts], help="依次翻译题面、题目列表、文档")
    args = ap.parse_args()

    tr = Translator(args)
    started = time.time()
    try:
        if args.cmd in ("readmes", "all"):
            run_readmes(tr, args, started)
        if args.cmd in ("questions", "all"):
            path = Path(getattr(args, "file", QUESTIONS_TS))
            print(f"== 题目列表 {display(path)}", flush=True)
            write_result(path, tr.translate_questions_ts(path), args)
        if args.cmd in ("md", "all"):
            files = [Path(f) for f in getattr(args, "files", [])] or DEFAULT_MD_FILES
            suffix = getattr(args, "suffix", "")
            for path in files:
                print(f"== 文档 {display(path)}", flush=True)
                target = path.with_name(path.stem + suffix + path.suffix) if suffix else path
                write_result(target, tr.translate_markdown(path), args)
    except KeyboardInterrupt:
        print("\n已中断，缓存已保存，重新运行会从断点继续。", file=sys.stderr)
    finally:
        tr.cache.flush()

    if tr.failures:
        Path(args.fail_log).write_text("\n".join(tr.failures) + "\n", "utf-8")
        print(f"\n有 {len(tr.failures)} 处失败（已保留英文或未写入），详见 {args.fail_log}", file=sys.stderr)
    print(f"全部完成，用时 {time.time() - started:.0f}s，共请求模型 {tr.calls} 次。")
    return 0


def write_result(path: Path, result: str | None, args: argparse.Namespace) -> None:
    if result is None:
        print(f"[失败] {display(path)}", flush=True)
        return
    if args.dry_run:
        print("-" * 60 + "\n" + result + "\n" + "-" * 60)
    else:
        path.write_text(result, "utf-8")
        print(f"[已写入] {display(path)}", flush=True)


def run_readmes(tr: "Translator", args: argparse.Namespace, started: float) -> None:
    root = Path(args.only).resolve() if args.only else Path(args.data_dir)
    files = [root] if root.is_file() else sorted(root.rglob("README.md"))
    print(f"== 题面 {display(root)}", flush=True)
    done = skipped = 0
    for path in files:
        if args.limit and done >= args.limit:
            break
        rel = display(path)
        calls_before, fails_before = tr.calls, len(tr.failures)
        result = tr.translate_file(path)
        if result is None:
            if len(tr.failures) == fails_before:
                skipped += 1
                continue
            print(f"[失败] {rel}", flush=True)
            continue
        done += 1
        n_fail = len(tr.failures) - fails_before
        note = f"，{n_fail} 块保留英文" if n_fail else ""
        print(
            f"[{done}] {rel}（请求 {tr.calls - calls_before} 次{note}，累计 {time.time() - started:.0f}s）",
            flush=True,
        )
        if args.dry_run:
            print("-" * 60 + "\n" + result + "\n" + "-" * 60)
        else:
            path.write_text(result, "utf-8")
    print(f"题面完成：翻译 {done} 篇，跳过 {skipped} 个非题面 README。", flush=True)


if __name__ == "__main__":
    sys.exit(main())
