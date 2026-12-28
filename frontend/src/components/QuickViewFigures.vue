<template>
	<dl class="ml-auto flex max-w-full shrink-0 flex-wrap overflow-hidden rounded-4 bg-white/10">
		<div v-for="item in items" :key="item.label" class="px-3 py-1.5 text-right" :class="item.tone ? `bg-ch-${item.tone}-bg text-ch-${item.tone}-ink` : ''">
			<dt class="text-[10.5px] font-medium uppercase tracking-wide" :class="item.tone ? '' : 'text-white/60'">{{ item.label }}</dt>
			<dd class="whitespace-nowrap text-[14px] font-semibold tabular-nums">{{ item.value }}</dd>
		</div>
	</dl>
</template>

<script setup lang="ts">
import type { Tone } from "@/utils/status"

/** The few figures that sum up a quick view, on the right of its header band. A figure with a tone stands out. */
defineProps<{ items: { label: string; value: string; tone?: Tone }[] }>()
</script>
