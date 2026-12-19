import { cleanup, fireEvent, render, screen } from '@testing-library/svelte';
import { afterEach, describe, expect, it, vi } from 'vitest';
import { locale } from '$data/i18n/locale.svelte';
import lessons from '$data/i18n/questions.zh-CN.json';
import GuidePane from './GuidePane.svelte';
import LanguageToggle from '../LanguageToggle.svelte';

vi.mock('$processes/auth/session.svelte', () => ({ session: { isLoading: false, user: null } }));
vi.mock('$app/state', () => ({ page: { url: new URL('http://localhost/ide/demo') } }));
vi.mock('$app/paths', () => ({ resolve: (path: string) => path }));

describe('Translated guide', () => {
	afterEach(() => {
		cleanup();
		locale.zh = false;
		localStorage.removeItem('trentorch.locale');
		document.documentElement.lang = 'en';
	});
	it('switches the data science title and guide without revealing the solution', async () => {
		const id = 'math-summarizing-distribution';
		const translation = lessons[id];
		const content = {
			id,
			metadata: {
				name: id,
				title: 'Summarizing Distributions',
				tags: [],
				difficulty: 'Beginner' as const
			},
			descriptionMarkdown: 'English statement',
			theoryMarkdown: 'English theory',
			starterCode: 'pass',
			solutionCode: 'answer()',
			testHarnessCode: '',
			explanationMarkdown: 'Explanation'
		};
		const { container } = render(GuidePane, { content, translation });
		render(LanguageToggle);
		expect(container.textContent).toContain(content.descriptionMarkdown);
		await fireEvent.click(screen.getByRole('button', { name: '切换到简体中文' }));
		expect(container.querySelector('h1')?.textContent).toContain('用统计量描述分布');
		expect(container.textContent).toContain(translation.goal);
		expect(container.textContent).not.toContain('answer()');
		expect(container.querySelectorAll('details')).toHaveLength(2);
		expect(container.querySelector('details[open]')).toBeNull();
		await fireEvent.click(screen.getByRole('button', { name: 'Switch to English' }));
		expect(container.textContent).toContain(content.descriptionMarkdown);
		expect(container.textContent).not.toContain(translation.goal);
	});

	for (const id of ['math-vectors-matrices-tensors', 'math-dot-product-norms'] as const) {
		const translation = lessons[id];
		it(id + ' keeps the selected tab and reveals hints only on request', async () => {
			locale.zh = true;
			const content = {
				id,
				metadata: {
					name: id,
					title: 'Example',
					tags: [],
					difficulty: 'Beginner' as const,
					hints: ['First hint', 'Second hint']
				},
				descriptionMarkdown: 'English statement',
				theoryMarkdown: 'English theory',
				starterCode: 'pass',
				solutionCode: 'answer()',
				testHarnessCode: '',
				explanationMarkdown: 'Explanation'
			};
			const { container } = render(GuidePane, { content, translation });
			render(LanguageToggle);
			expect(container.textContent).toContain(
				translation.descriptionMarkdown.split('\n')[0].replace('### ', '')
			);
			expect(container.textContent).not.toContain('answer()');
			await fireEvent.click(screen.getByRole('tab', { name: '提示' }));
			expect(container.querySelector('.question-prose')).toBeNull();
			await fireEvent.click(screen.getByRole('button', { name: /查看提示/ }));
			expect(container.querySelector('.question-prose')?.textContent).toContain(
				translation.hints[0].replaceAll('`', '').slice(0, 6)
			);
			await fireEvent.click(screen.getByRole('button', { name: 'Switch to English' }));
			expect(container.textContent).toContain('First hint');
			expect(container.textContent).not.toContain('Second hint');
			expect(content.starterCode).toBe('pass');
		});
	}
});
