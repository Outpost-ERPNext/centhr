<template>
	<Dialog :open="open" bare :size="size" @update:open="(value: boolean) => !value && $emit('close')">
		<div class="flex flex-col text-[13px]">
			<header class="flex items-start gap-3 bg-ch-band px-5 py-4 text-white">
				<div class="flex min-w-0 flex-1 flex-wrap items-center gap-x-4 gap-y-3"><slot name="header" /></div>
				<button
					type="button"
					class="flex size-8 shrink-0 items-center justify-center rounded-4 bg-white/10 transition-colors hover:bg-white/20"
					aria-label="Close"
					@click="$emit('close')"
				>
					<span class="lucide-x size-4" aria-hidden="true" />
				</button>
			</header>
			<div v-if="loading" class="flex justify-center py-14"><LoadingIndicator class="size-5 text-ch-ink-3" /></div>
			<template v-else>
				<div class="flex flex-col gap-3 px-5 py-4"><slot /></div>
				<footer v-if="$slots.footer" class="flex flex-wrap items-center gap-x-3 gap-y-2 border-t border-ch-line px-5 py-3">
					<slot name="footer" />
				</footer>
			</template>
		</div>
	</Dialog>
</template>

<script setup lang="ts">
import { Dialog, LoadingIndicator } from "frappe-ui"

/** The frame of a quick view: a dark header band that says who or what it is about, the details
 * under it and the actions at the bottom. */
withDefaults(defineProps<{ open: boolean; /** The details are still on their way. */ loading?: boolean; size?: "2xl" | "3xl" | "4xl" | "5xl" }>(), {
	size: "4xl",
})
defineEmits<{ close: [] }>()
</script>
