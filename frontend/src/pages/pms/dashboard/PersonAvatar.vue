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

// The tints of the dashboards' palette, each with the ink that reads on it
const COLOURS = [
	{ tint: "var(--band-good-tint)", accent: "var(--band-good-ink)" },
	{ tint: "var(--band-excellent-tint)", accent: "var(--band-excellent-ink)" },
	{ tint: "var(--band-average-tint)", accent: "var(--band-average-ink)" },
	{ tint: "var(--band-poor-tint)", accent: "var(--band-poor-ink)" },
	{ tint: "var(--dash-tint)", accent: "var(--dash-ink)" },
]

/** An employee's initials on a tint picked by their name, so a person keeps their colour. */
const props = withDefaults(defineProps<{ name: string; size?: number }>(), { size: 32 })

const colour = computed(() => {
	const hash = [...(props.name || "")].reduce((sum, char) => (sum * 31 + char.charCodeAt(0)) >>> 0, 7)
	return COLOURS[hash % COLOURS.length]
})
</script>
