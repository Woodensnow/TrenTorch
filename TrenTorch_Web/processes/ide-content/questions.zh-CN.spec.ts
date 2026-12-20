import { describe, expect, it } from 'vitest';
import { Marked } from 'marked';
import { markdownMath } from '../markdown/markdown-math';
import { loadIdeContent } from './load-ide-content';
import titles from '$data/i18n/question-titles.zh-CN.json';
import translations from '$data/i18n/questions.zh-CN.json';
import { translatedLesson } from '$data/i18n/lessons.server';
import { questionsById } from './curriculum-index';

const tokens = (s: string) =>
	(s.match(/\x60[^\x60\n]+\x60|\$\$[\s\S]*?\$\$|\$(?!\d{1,3},\d{3})[^$\n]+\$/g) ?? []).sort();
const widgets = (s: string) => s.match(/data-widget="[^"]+"/g) ?? [];

describe('TrenTorch full 2040-question Simplified Chinese localization', () => {
	const md = new Marked(markdownMath({ throwOnError: true }));

	it('covers every question in the curriculum catalogue', () => {
		const ids = [...questionsById.values()].map((q) => q.id).sort();
		expect(ids).toHaveLength(2040);
		expect(Object.keys(titles).sort()).toEqual(ids);
		expect(Object.keys(translations).sort()).toEqual(ids);
		expect(translatedLesson('unknown')).toBeNull();
	});

	it.each(Object.keys(titles))('preserves code, math, hints and widgets for %s', async (id) => {
		const zh = translatedLesson(id);
		if (!zh) throw new Error(id);
		const english = await loadIdeContent(id);
		expect(english, id).toBeTruthy();
		if (!english) throw new Error(id);
		expect(titles[id as keyof typeof titles]).toMatch(/[\u4e00-\u9fff]/);
		expect(zh.goal).toMatch(/[\u4e00-\u9fff]/);
		expect(
			Object.keys(zh)
				.filter((key) => key !== 'hints')
				.sort()
		).toEqual(['descriptionMarkdown', 'explanationMarkdown', 'goal', 'theoryMarkdown']);
		for (const part of ['descriptionMarkdown', 'theoryMarkdown', 'explanationMarkdown'] as const) {
			if (!english[part]) {
				expect(zh[part], id).toBe('');
				continue;
			}
			expect(zh[part], id).toMatch(/[\u4e00-\u9fff]/);
			expect(tokens(zh[part]), id).toEqual(tokens(english[part] ?? ''));
			const html = md.parse(zh[part], { async: false });
			expect(html).not.toContain('katex-error');
			expect(widgets(html)).toEqual(widgets(english[part] ?? ''));
			expect(html.match(/<details>/g) ?? []).toEqual(english[part]?.match(/<details>/g) ?? []);
		}
	});
});
