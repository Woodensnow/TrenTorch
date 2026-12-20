import lessons from './questions.zh-CN.json';

export interface TranslatedLesson {
	goal: string;
	descriptionMarkdown: string;
	theoryMarkdown: string;
	explanationMarkdown: string;
	hints?: string[];
}

// Keep the complete translation catalogue out of the browser bundle.
export function translatedLesson(id: string): TranslatedLesson | null {
	return Object.hasOwn(lessons, id) ? lessons[id as keyof typeof lessons] : null;
}
