<script lang="ts">
	import { locale, toggleLocale } from '$data/i18n/locale.svelte';
</script>

<button
	type="button"
	class="language-toggle"
	translate="no"
	title={locale.zh ? 'Switch to English' : '切换到简体中文'}
	aria-label={locale.zh ? 'Switch to English' : '切换到简体中文'}
	onclick={toggleLocale}
>
	{locale.zh ? 'EN' : '中'}
</button>

<style>
	.language-toggle {
		flex: none;
		display: inline-grid;
		place-items: center;
		width: 2rem;
		height: 2rem;
		color: inherit;
		font: 600 0.8125rem/1 var(--font-sans, system-ui);
		cursor: pointer;
		opacity: 0.8;
	}
	.language-toggle:hover,
	.language-toggle:focus-visible {
		opacity: 1;
	}
</style>
