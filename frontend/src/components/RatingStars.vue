<template>
	<!-- Read only: a rating such as 3.5 fills three and a half stars -->
	<span v-if="readonly" class="inline-flex items-center gap-0.5" role="img" :aria-label="`${modelValue || 0} of ${max} stars`">
		<span v-for="star in max" :key="star" class="relative inline-block leading-none" :style="{ fontSize: `${size}px` }" aria-hidden="true">
			<span class="text-[#d1d5db] dark:text-ch-ink-4">★</span>
			<span class="absolute inset-y-0 left-0 overflow-hidden text-[#f59e0b]" :style="{ width: `${fill(star)}%` }">★</span>
		</span>
	</span>
	<span v-else class="inline-flex items-center gap-1" role="radiogroup" :aria-label="label">
		<button
			v-for="star in max"
			:key="star"
			type="button"
			role="radio"
			:aria-checked="modelValue === star"
			:aria-label="`${star} of ${max}`"
			class="leading-none transition-transform focus-visible:rounded-2 focus-visible:outline focus-visible:outline-2 focus-visible:outline-[#f59e0b]"
			:class="star <= (hovered || modelValue || 0) ? 'text-[#f59e0b]' : 'text-[#d1d5db] dark:text-ch-ink-4'"
			:style="{ fontSize: `${size}px`, transform: hovered && star <= hovered ? 'scale(1.1)' : undefined }"
			@mouseenter="hovered = star"
			@mouseleave="hovered = 0"
			@click="emit('update:modelValue', star)"
		>
			★
		</button>
	</span>
</template>

<script setup lang="ts">
import { ref } from "vue"

const props = withDefaults(defineProps<{ modelValue: number | null; max?: number; readonly?: boolean; size?: number; label?: string }>(), {
	max: 5,
	size: 28,
	label: "Rating",
})
const emit = defineEmits<{ "update:modelValue": [value: number] }>()
const hovered = ref(0)

/** How much of a star the rating fills, in percent. */
function fill(star: number) {
	return Math.max(0, Math.min(1, (props.modelValue || 0) - (star - 1))) * 100
}
</script>
