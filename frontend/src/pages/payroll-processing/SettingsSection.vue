<template>
	<section class="rounded-5 border border-ch-line bg-ch-surface">
		<header class="flex flex-wrap items-center gap-2.5 px-4 pt-3">
			<span class="flex size-7 shrink-0 items-center justify-center rounded-4 bg-ch-subtle text-ch-ink-2" aria-hidden="true">
				<span class="size-4" :class="icon" />
			</span>
			<h3 class="text-[14px] font-medium text-ch-ink">{{ title }}</h3>
			<div class="ml-auto flex items-center gap-2"><slot name="aside" /></div>
		</header>
		<div class="flex flex-col gap-3 px-4 pb-4 pt-3"><slot /></div>
	</section>
</template>

<script setup lang="ts">
/** One group of settings in a settings dialog: a card with an icon, a title and, on the right, its state or a shortcut. */
defineProps<{ title: string; icon: string }>()
</script>
