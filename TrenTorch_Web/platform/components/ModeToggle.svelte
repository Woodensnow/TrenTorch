<script lang="ts">
	import { tr } from '$data/i18n/locale.svelte';
	import { onMount } from 'svelte';

	let dark = $state(false);
	const maskId = $props.id();
	let turn: ViewTransition | undefined;

	function stopTurn() {
		turn?.skipTransition();
		turn = undefined;
		delete document.documentElement.dataset.themeTurn;
	}

	function applyTheme(nextDark: boolean) {
		dark = nextDark;
		const root = document.documentElement;
		root.classList.toggle('dark', nextDark);
		root.dataset.theme = nextDark ? 'dark' : 'light';
		root.style.colorScheme = nextDark ? 'dark' : 'light';
	}

	function readTheme(): boolean {
		const root = document.documentElement;
		if (root.dataset.theme === 'dark' || root.classList.contains('dark')) return true;
		try {
			return localStorage.getItem('theme') === 'dark';
		} catch {
			return false;
		}
	}

	// app.html sets the theme before first paint; read it back on mount so
	// aria-pressed matches. Production keys the theme on the `dark` class and
	// localStorage `theme`; the design CSS keys on html[data-theme], so both
	// are always set together.
	onMount(() => {
		applyTheme(readTheme());
		const onStorage = (event: StorageEvent) => {
			if (event.key !== 'theme') return;
			stopTurn();
			applyTheme(event.newValue === 'dark');
		};
		window.addEventListener('storage', onStorage);
		return () => {
			window.removeEventListener('storage', onStorage);
			if (turn) {
				stopTurn();
				applyTheme(dark);
			}
		};
	});

	function toggle() {
		const nextDark = !dark;
		stopTurn();
		if (!document.startViewTransition || window.matchMedia('(prefers-reduced-motion: reduce)').matches) {
			applyTheme(nextDark);
		} else {
			dark = nextDark;
			document.documentElement.dataset.themeTurn = nextDark ? 'dark' : 'light';
			const current = document.startViewTransition(() => {
				// A second click may have superseded this snapshot.
				if (turn === current) applyTheme(nextDark);
			});
			turn = current;
			void current.finished.then(() => {
				if (turn === current) stopTurn();
			});
		}
		try {
			localStorage.setItem('theme', nextDark ? 'dark' : 'light');
		} catch {
			// localStorage unavailable: theme just won't persist across visits.
		}
	}
</script>

<button
	type="button"
	class="theme-t"
	aria-pressed={dark}
	aria-label={dark ? tr('Switch to light mode') : tr('Switch to dark mode')}
	title={dark ? tr('Light mode') : tr('Dark mode')}
	onclick={toggle}
>
	<svg viewBox="0 0 24 24" aria-hidden="true" fill="currentColor">
		<defs>
			<mask id={maskId} maskUnits="userSpaceOnUse" x="0" y="0" width="24" height="24">
				<rect width="24" height="24" fill="white" />
				<circle class="shadow-disc" cx="12" cy="12" r="8.5" fill="black" />
			</mask>
		</defs>
		<path
			class="rays"
			d="M12 1.5V4m0 16v2.5M1.5 12H4m16 0h2.5M4.6 4.6l1.8 1.8m11.2 11.2 1.8 1.8m-14.8 0 1.8-1.8M17.6 6.4l1.8-1.8"
			stroke="currentColor"
			stroke-width="2"
			stroke-linecap="round"
		/>
		<g class="celestial-disc">
			<circle cx="12" cy="12" r="8.5" mask={'url(#' + maskId + ')'} />
			<g class="corona" fill="none" stroke="currentColor">
				<circle cx="12" cy="12" r="8.5" stroke-width="1.8" />
				<circle cx="12" cy="12" r="9.2" stroke-width="4" opacity=".22" />
			</g>
		</g>
		<path
			class="stars"
			d="M16.5 2.5l1 3.2 3.2 1-3.2 1-1 3.2-1-3.2-3.2-1 3.2-1zM20 10l.6 1.9 1.9.6-1.9.6L20 15l-.6-1.9-1.9-.6 1.9-.6z"
		/>
	</svg>
</button>
<span class="theme-fold" aria-hidden="true"></span>
