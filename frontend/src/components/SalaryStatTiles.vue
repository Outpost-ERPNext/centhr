<template>
	<div class="grid grid-cols-2 gap-2 sm:grid-cols-3 xl:grid-cols-6" role="group" aria-label="Filter employees">
		<TintedStatCard
			v-for="tile in tiles"
			:key="tile.key"
			clickable
			:active="modelValue === tile.key"
			:label="tile.label"
			:value="formatNumber(counts[tile.key] || 0)"
			:tone="tile.tone"
			:color="tile.color"
			:icon="tile.icon"
			:loading="loading"
			@click="$emit('update:modelValue', tile.key)"
		/>
	</div>
</template>

<script setup lang="ts">
import TintedStatCard from "@/components/TintedStatCard.vue"
import type { Tile } from "@/data/salaryOverview"
import { formatNumber } from "@/utils/format"

/** The summary cards of a salary overview; each one filters the table. */
defineProps<{ tiles: Tile[]; counts: Record<string, number>; modelValue: string; loading?: boolean }>()
defineEmits<{ "update:modelValue": [key: string] }>()
</script>
