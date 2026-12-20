import titles from './question-titles.zh-CN.json';
import dictionary from './zh-CN.json';

const preference = 'trentorch.locale';
const messages: Readonly<Record<string, string>> = dictionary;

// SSR and the initial hydration render agree. Only mounted clients change locale.
export const locale = $state({ zh: false });

function apply(zh: boolean) {
	locale.zh = zh;
	document.documentElement.lang = zh ? 'zh-CN' : 'en';
}

export function initLocale() {
	function sync() {
		let saved: string | null = null;
		try {
			saved = localStorage.getItem(preference);
		} catch {
			// Browser storage is optional.
		}
		apply(saved === 'zh-CN' || (saved !== 'en' && /^zh(?:-|$)/i.test(navigator.language)));
	}
	function onStorage(event: StorageEvent) {
		if (event.key === preference || event.key === null) sync();
	}
	sync();
	window.addEventListener('storage', onStorage);
	return () => window.removeEventListener('storage', onStorage);
}

export function toggleLocale() {
	apply(!locale.zh);
	try {
		localStorage.setItem(preference, document.documentElement.lang);
	} catch {
		// The preference still applies for this tab.
	}
}

export function tr(english: string): string {
	return locale.zh && Object.hasOwn(messages, english) ? messages[english] : english;
}

// Different courses can reuse the same English title for different questions.
export function questionTitle(id: string, english: string): string {
	return locale.zh && Object.hasOwn(titles, id) ? titles[id as keyof typeof titles] : tr(english);
}
