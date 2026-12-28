<template>
	<PageHeader :crumbs="[{ label: 'Reports', route: '/reports' }, { label: report }]">
		<template #actions>
			<Button icon-left="lucide-download" label="Export" :disabled="!result.rows.length || loading" :loading="exporting" @click="download" />
			<Button variant="solid" icon-left="lucide-play" label="Run" :disabled="!ready" :loading="loading" @click="run" />
		</template>
	</PageHeader>

	<FilterBar v-model:search="search" :total="found.length" search-placeholder="Search the rows" noun="row">
		<slot />
	</FilterBar>
	<p v-if="outdated" class="px-5 pb-2 text-[12.5px] text-ch-amber-ink" role="status">The filters have changed. Select Run to update the report.</p>

	<DataTable
		:columns="columns"
		:rows="shown"
		:loading="loading"
		:error="error"
		:sort-field="sort.field.value"
		:sort-order="sort.order.value"
		:min-width="minWidth"
		:row-class="(row) => (row === result.total ? 'font-semibold !cursor-default bg-ch-subtle' : undefined)"
		empty-icon="lucide-file-chart-column"
		:empty-message="emptyMessage"
		@sort="sort.toggle"
		@row-click="(row) => row !== result.total && $emit('open', row)"
	/>

	<Pager v-model:page="page" v-model:page-size="pageSize" :total="found.length" />
</template>

<script setup lang="ts">
import { computed, ref, shallowRef, watch } from "vue"
import { Button } from "frappe-ui"
import DataTable from "@/components/DataTable.vue"
import FilterBar from "@/components/FilterBar.vue"
import Pager from "@/components/Pager.vue"
import PageHeader from "@/components/layout/PageHeader.vue"
import { errorMessage } from "@/data/api"
import { sortRows, useSort } from "@/data/clientTable"
import { columnWidth, exportReport, runReport, tableColumns, type ReportFilters, type ReportResult, type ReportRow } from "@/data/reports"

const COLUMN_GAP = 12
const ROW_PADDING = 24
const NO_RESULT: ReportResult = { columns: [], rows: [], total: null }

/** One HRMS report: its filters in the slot, its rows in a table, and Excel export of what was run. */
const props = defineProps<{
	report: string
	filters: ReportFilters
	/** The columns of a stacked mobile row, besides the first. */
	mobileColumns: string[]
	/** Run by itself once the filters are complete; leave it out for a slow report. */
	autoRun?: boolean
}>()
defineEmits<{ open: [row: ReportRow] }>()

// Shallow, so that the total stays the same object in the table's rows
const result = shallowRef<ReportResult>(NO_RESULT)
const loading = ref(false)
const exporting = ref(false)
const error = ref<string | null>(null)
const search = ref("")
const page = ref(1)
const pageSize = ref(50)
const sort = useSort()
// The filters of the rows on screen, which the export uses too
const ranWith = ref<ReportFilters | null>(null)

const ready = computed(() => !!(props.filters.company && props.filters.from_date && props.filters.to_date))
const outdated = computed(() => !!ranWith.value && JSON.stringify(ranWith.value) !== JSON.stringify(props.filters))

let requestId = 0
async function run() {
	const id = ++requestId
	const filters = { ...props.filters }
	loading.value = true
	error.value = null
	ranWith.value = filters
	try {
		const data = await runReport(props.report, filters)
		// A slower, older request must not overwrite a newer one
		if (id !== requestId) return
		result.value = data
	} catch (e) {
		if (id !== requestId) return
		result.value = NO_RESULT
		error.value = errorMessage(e)
	} finally {
		if (id === requestId) {
			loading.value = false
			page.value = 1
		}
	}
}
watch(ready, (value) => value && props.autoRun && !ranWith.value && run(), { immediate: true })

async function download() {
	exporting.value = true
	try {
		await exportReport(props.report, ranWith.value!)
	} catch {
		// downloadFile already showed the server's message
	} finally {
		exporting.value = false
	}
}

const columns = computed(() => tableColumns(result.value.columns, result.value.rows[0]?.currency, props.mobileColumns))
const minWidth = computed(() => {
	const widths = result.value.columns.map((column) => columnWidth(column) + COLUMN_GAP)
	return `${widths.reduce((sum, width) => sum + width, ROW_PADDING)}px`
})

const found = computed(() => {
	const term = search.value.trim().toLowerCase()
	const { rows, columns } = result.value
	return term ? rows.filter((row) => columns.some((c) => String(row[c.fieldname] ?? "").toLowerCase().includes(term))) : rows
})
const sorted = computed(() => sortRows(found.value, sort.field.value, sort.order.value))
/** The total is of every row, so it shows below the last one and not while searching. */
const shown = computed(() => {
	const rows = sorted.value.slice(0, page.value * pageSize.value)
	const { total } = result.value
	return total && !search.value.trim() && rows.length === sorted.value.length ? [...rows, total] : rows
})
watch([search, pageSize], () => (page.value = 1))

const emptyMessage = computed(() => {
	if (!props.filters.company) return "Select a company to run the report"
	if (!ranWith.value) return "Select Run to see the report"
	return search.value ? "No row matches the search" : "No records for these filters"
})
</script>
