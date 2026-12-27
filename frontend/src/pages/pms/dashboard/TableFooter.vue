<template>
	<div class="flex flex-wrap items-center justify-between gap-2.5 border-t border-ch-line px-3.5 py-3 text-[13px] text-ch-ink-2">
		<span>{{ total ? `Showing ${first} to ${last} of ${total} entries` : "No entries" }}</span>
		<div class="flex items-center gap-1">
			<button type="button" class="dash-page" :disabled="page <= 1" aria-label="Previous page" @click="page--">‹</button>
			<button
				v-for="number in pages"
				:key="number"
				type="button"
				class="dash-page"
				:class="{ 'dash-page-active': number === page }"
				:aria-current="number === page ? 'page' : undefined"
				@click="page = number"
			>
				{{ number }}
			</button>
			<button type="button" class="dash-page" :disabled="page >= pageCount" aria-label="Next page" @click="page++">›</button>
		</div>
		<label class="flex items-center gap-1.5">
			Rows per page
			<select v-model.number="pageSize" class="rounded-[6px] border border-ch-line bg-ch-surface px-1.5 py-[3px] text-[12.5px] text-ch-ink">
				<option v-for="size in SIZES" :key="size" :value="size">{{ size }}</option>
			</select>
		</label>
	</div>
</template>

<script setup lang="ts">
import { computed } from "vue"

const SIZES = [10, 25, 50, 100]

/** Which rows a table shows, its page buttons and how many rows a page has. */
const props = defineProps<{ total: number; pageCount: number; pages: number[] }>()
const page = defineModel<number>("page", { required: true })
const pageSize = defineModel<number>("pageSize", { required: true })

const first = computed(() => (page.value - 1) * pageSize.value + 1)
const last = computed(() => Math.min(props.total, page.value * pageSize.value))
</script>

<style scoped>
.dash-page {
	min-width: 30px;
	height: 30px;
	padding: 0 8px;
	border-radius: 999px;
	border: 1px solid transparent;
	background: var(--ch-surface);
	color: var(--ch-ink-2);
	font-size: 12.5px;
}
.dash-page:disabled {
	opacity: 0.45;
	cursor: not-allowed;
}
.dash-page:not(:disabled):not(.dash-page-active):hover {
	background: var(--ch-subtle);
}
.dash-page-active {
	background: var(--dash-accent);
	color: #fff;
	font-weight: 600;
}
</style>
