<template>
	<span
		class="flex shrink-0 items-center justify-center rounded-full font-bold"
		:style="{ width: `${size}px`, height: `${size}px`, fontSize: `${Math.round(size * 0.36)}px`, background: colour.tint, color: colour.accent }"
		aria-hidden="true"
	>
		{{ initials(name) }}
	</span>
</template>

<script setup lang="ts">
import { computed } from "vue"
import { initials } from "@/utils/format"

// The tints of the dashboard cards; the initials take the card's accent
const COLOURS = [
	{ tint: "#eaf2ff", accent: "#1d4ed8" },
	{ tint: "#eafaf0", accent: "#15803d" },
	{ tint: "#fff6e5", accent: "#b45309" },
	{ tint: "#f3efff", accent: "#6d28d9" },
	{ tint: "#e8f7f6", accent: "#0f766e" },
	{ tint: "#fdeeee", accent: "#b91c1c" },
]

/** An employee's initials on a tint picked by their name, so a person keeps their colour. */
const props = withDefaults(defineProps<{ name: string; size?: number }>(), { size: 32 })

const colour = computed(() => {
	const hash = [...(props.name || "")].reduce((sum, char) => (sum * 31 + char.charCodeAt(0)) >>> 0, 7)
	return COLOURS[hash % COLOURS.length]
})
</script>
