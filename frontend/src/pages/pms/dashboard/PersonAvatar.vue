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

// The shades of the dashboards' palette, each with a text colour that reads on it
const COLOURS = [
	{ tint: "var(--pms-wash)", accent: "var(--pms-slate)" },
	{ tint: "var(--pms-mist)", accent: "var(--pms-ink)" },
	{ tint: "var(--pms-steel)", accent: "#ffffff" },
	{ tint: "var(--pms-slate)", accent: "var(--pms-paper)" },
]

/** An employee's initials on a tint picked by their name, so a person keeps their colour. */
const props = withDefaults(defineProps<{ name: string; size?: number }>(), { size: 32 })

const colour = computed(() => {
	const hash = [...(props.name || "")].reduce((sum, char) => (sum * 31 + char.charCodeAt(0)) >>> 0, 7)
	return COLOURS[hash % COLOURS.length]
})
</script>
