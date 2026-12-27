<template>
	<div class="relative inline-flex shrink-0 items-center justify-center" :style="{ width: `${size}px`, height: `${size}px` }">
		<svg :width="size" :height="size" :viewBox="`0 0 ${size} ${size}`" aria-hidden="true">
			<defs>
				<linearGradient :id="gradientId" x1="0" y1="0" x2="1" y2="1">
					<stop v-for="(color, index) in colors" :key="index" :offset="`${(index / Math.max(1, colors.length - 1)) * 100}%`" :style="{ stopColor: color }" />
				</linearGradient>
			</defs>
			<circle :cx="center" :cy="center" :r="radius" fill="none" :style="{ stroke: track }" :stroke-width="thickness" />
			<circle
				v-if="value !== null && value !== undefined"
				:cx="center"
				:cy="center"
				:r="radius"
				fill="none"
				:stroke="`url(#${gradientId})`"
				:stroke-width="thickness"
				stroke-linecap="round"
				:stroke-dasharray="`${filled} ${circumference}`"
				:transform="`rotate(-90 ${center} ${center})`"
				class="transition-[stroke-dasharray] duration-700 ease-out"
			/>
		</svg>
		<div class="absolute inset-0 flex flex-col items-center justify-center text-center"><slot /></div>
	</div>
</template>

<script lang="ts">
// Counts across instances, so each gets a gradient id of its own
let count = 0
</script>

<script setup lang="ts">
import { computed } from "vue"


/** A score of 0 to 100 as a ring in one colour or a gradient, with whatever the slot puts in its middle. */
const props = withDefaults(defineProps<{ value: number | null | undefined; size?: number; thickness?: number; colors?: string[]; track?: string }>(), {
	size: 40,
	thickness: 4,
	colors: () => ["var(--dash-accent)"],
	track: "rgba(148, 163, 184, 0.22)",
})

// Each ring needs its own gradient id, or the rings of a page share the first one's colours
const gradientId = `score-ring-${++count}`
const center = computed(() => props.size / 2)
const radius = computed(() => (props.size - props.thickness) / 2)
const circumference = computed(() => 2 * Math.PI * radius.value)
const filled = computed(() => (Math.min(100, Math.max(0, props.value || 0)) / 100) * circumference.value)
</script>
