<template>
	<!-- shrink-0: in the page's scrolling column, a panel that clips its content may otherwise be squeezed to nothing -->
	<section class="mx-5 mb-6 shrink-0 overflow-hidden rounded-[16px] border border-ch-line bg-ch-surface shadow-[0_1px_3px_rgba(16,24,40,0.05)]">
		<header class="flex flex-wrap items-center gap-3 border-b border-ch-line px-4 py-3">
			<div v-if="title" class="mr-auto">
				<h3 class="text-[15px] font-bold text-ch-ink">{{ title }}</h3>
				<p class="text-[12.5px] text-ch-ink-3">{{ total }} {{ total === 1 ? "employee" : "employees" }}</p>
			</div>
			<div class="relative w-full max-w-[280px]">
				<span class="lucide-search pointer-events-none absolute left-2.5 top-1/2 size-3.5 -translate-y-1/2 text-ch-ink-3" />
				<input
					v-model="search"
					type="search"
					:placeholder="searchPlaceholder"
					:aria-label="searchPlaceholder"
					class="h-8 w-full rounded-full border-0 bg-ch-subtle pl-8 pr-3 text-[13px] text-ch-ink placeholder:text-ch-ink-4 focus:ring-2 focus:ring-[var(--ch-line-2)]"
				/>
			</div>
		</header>
		<div class="overflow-x-auto">
			<table class="score-table">
				<thead>
					<tr><slot name="head" /></tr>
				</thead>
				<tbody>
					<tr v-if="state" class="score-table-state">
						<td :colspan="columns" :class="{ 'text-ch-red-ink': !!error }">{{ state }}</td>
					</tr>
					<slot v-else />
				</tbody>
			</table>
		</div>
		<TableFooter v-model:page="page" v-model:page-size="pageSize" :total="total" :page-count="pageCount" :pages="pages" />
		<p v-if="note" class="border-t border-ch-line px-3 py-1.5 text-[12px] text-ch-ink-3">{{ note }}</p>
	</section>
</template>

<script setup lang="ts">
import { computed } from "vue"
import TableFooter from "./TableFooter.vue"

/** The table of a PMS dashboard: a search box, sortable headings, the rows of one page and a
 * footer that turns the pages. The rows are searched, sorted and paged by the page itself. */
const props = defineProps<{
	title?: string
	searchPlaceholder: string
	note?: string
	/** Number of columns, for the one row that says the table is loading, empty or failed. */
	columns: number
	total: number
	pageCount: number
	pages: number[]
	loading?: boolean
	error?: string | null
}>()
const search = defineModel<string>("search", { required: true })
const page = defineModel<number>("page", { required: true })
const pageSize = defineModel<number>("pageSize", { required: true })

/** What the table says in place of rows. */
const state = computed(() => {
	if (props.loading) return "Loading..."
	if (props.error) return props.error
	return props.total ? "" : "No employees found."
})
</script>

<style scoped>
.score-table {
	width: 100%;
	border-collapse: collapse;
	font-size: 13px;
}
.score-table :deep(th) {
	background: var(--ch-subtle);
	color: var(--ch-ink-3);
	font-size: 11.5px;
	font-weight: 600;
	letter-spacing: 0.06em;
	text-transform: uppercase;
	text-align: left;
	padding: 9px 12px;
	border-bottom: 1px solid var(--ch-line);
	white-space: nowrap;
}
.score-table :deep(td) {
	padding: 9px 12px;
	border-bottom: 1px solid var(--ch-line);
	vertical-align: middle;
	color: var(--ch-ink);
}
.score-table :deep(tbody tr) {
	transition: background-color 120ms;
}
.score-table :deep(tbody tr:hover) {
	background: var(--ch-hover);
}
.score-table-state td {
	text-align: center;
	color: var(--ch-ink-3);
	padding: 30px 12px;
}
</style>
