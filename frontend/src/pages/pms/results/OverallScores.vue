<template>
	<PageHeader :crumbs="[{ label: 'Overall Score Dashboard' }]">
		<template #actions>
			<Button icon-left="lucide-filter" label="Filters" :aria-pressed="filtersShown" @click="filtersShown = !filtersShown" />
			<Button variant="solid" icon-left="lucide-download" label="Export" :disabled="!rows.length" @click="exportOpen = true" />
		</template>
	</PageHeader>

	<div class="flex min-h-0 flex-1 flex-col overflow-y-auto">
		<DashboardFilters v-if="filters && filtersShown" v-model="filters" with-view />
		<p class="px-5 pb-2.5 text-[12.5px] text-ch-ink-3" :class="{ 'pt-2.5': !filtersShown }">
			Monitor employee performance across KPIs with overall scoring. {{ periodNote }}
		</p>

		<div class="mb-3 flex shrink-0 flex-wrap gap-3 px-5">
			<ScoreStatCard v-for="card in cards" :key="card.title" v-bind="card" :loading="loading" />
		</div>

		<div class="mb-3 flex shrink-0 flex-wrap items-stretch gap-3 px-5">
			<section class="min-w-0 flex-[3_1_480px] rounded-[10px] border border-ch-line bg-ch-surface px-4 py-3">
				<header class="mb-1 flex items-center justify-between">
					<h3 class="text-[14px] font-semibold text-ch-ink">Overall Score Trend</h3>
					<select v-model.number="trendMonths" aria-label="Trend length" class="rounded-[6px] border border-ch-line bg-ch-surface px-1.5 py-[3px] text-[12.5px] text-ch-ink">
						<option v-for="months in TREND_CHOICES" :key="months" :value="months">Last {{ months }} Months</option>
					</select>
				</header>
				<TrendChart :points="trendPoints" label="Avg Overall Score" />
			</section>
			<section class="min-w-0 flex-[2_1_340px] rounded-[10px] border border-ch-line bg-ch-surface px-4 py-3">
				<h3 class="mb-2 text-[13.5px] font-semibold text-ch-ink">Performance Distribution</h3>
				<DonutChart :slices="slices" />
			</section>
		</div>

		<ScoreTablePanel
			v-model:search="table.search"
			v-model:page="table.page"
			v-model:page-size="table.pageSize"
			search-placeholder="Search by employee name or code..."
			:columns="10"
			:total="table.filtered.length"
			:page-count="table.pageCount"
			:pages="table.pages"
			:loading="loading"
			:error="error"
		>
			<template #head>
				<th>SL. No</th>
				<SortHeader v-for="column in SORTABLE" :key="column.key" :active="table.sortKey === column.key" :order="table.sortOrder" @sort="table.toggleSort(column.key)">
					{{ column.label }}
				</SortHeader>
				<th>Overall Remark</th>
				<th>Actions</th>
			</template>

			<tr v-for="row in table.pageRows" :key="row.employee">
				<td class="tabular-nums">{{ row.sl_no }}</td>
				<td>{{ row.employee }}</td>
				<td>{{ row.employee_name }}</td>
				<td>{{ row.department || "—" }}</td>
				<td>{{ row.designation || "—" }}</td>
				<td class="min-w-[110px]">
					<template v-if="row.kpi_score !== null">
						<div class="mb-1 text-[12.5px] tabular-nums" :style="{ color: overallBand(row.kpi_score).color }">{{ percent(row.kpi_score) }}</div>
						<div class="h-1.5 w-full overflow-hidden rounded-[6px] bg-[#eef0f2]">
							<div class="h-full rounded-[6px]" :style="{ width: `${Math.min(100, row.kpi_score)}%`, background: overallBand(row.kpi_score).color }" />
						</div>
					</template>
					<template v-else>—</template>
				</td>
				<td>
					<div class="tabular-nums">{{ percent(row.review_score) }}</div>
					<!-- The score counts the reviews that are in; it says so while some are still missing -->
					<div v-if="row.reviews_done < row.reviews_total" class="text-[11.5px] text-ch-amber-ink">{{ row.reviews_done }} of {{ row.reviews_total }} reviews</div>
				</td>
				<td>
					<span v-if="row.overall_score !== null" class="score-pill tabular-nums" :style="overallBand(row.overall_score).pill">{{ percent(row.overall_score) }}</span>
					<template v-else>—</template>
				</td>
				<td>
					<span v-if="row.overall_remark" class="score-pill" :style="remarkPill(row.overall_remark, row.overall_score)">{{ row.overall_remark }}</span>
					<template v-else>—</template>
				</td>
				<td class="whitespace-nowrap">
					<div class="flex items-center gap-1">
						<Button size="sm" icon="lucide-eye" aria-label="Employee score details" tooltip="Employee score details" @click="details = row" />
						<Dropdown :options="moreOptions(row)" align="end">
							<Button size="sm" icon="lucide-ellipsis-vertical" :aria-label="`More about ${row.employee_name}`" />
						</Dropdown>
					</div>
				</td>
			</tr>
		</ScoreTablePanel>
	</div>

	<Dialog :open="!!details" title="Employee Score Details" @update:open="(value: boolean) => !value && (details = null)">
		<table v-if="details" class="w-full border-collapse text-[13px]">
			<tr v-for="item in detailItems" :key="item.label">
				<th class="w-2/5 border border-ch-line bg-ch-subtle px-3 py-2 text-left font-medium text-ch-ink-2">{{ item.label }}</th>
				<td class="border border-ch-line px-3 py-2 text-ch-ink">{{ item.value || "—" }}</td>
			</tr>
		</table>
	</Dialog>

	<ExportDialog v-model:open="exportOpen" :download="(fileType) => exportOverallScores(filters!, fileType)" />
</template>

<script setup lang="ts">
import { computed, reactive, ref, watch } from "vue"
import { useRouter } from "vue-router"
import { Button, Dialog, Dropdown } from "frappe-ui"
import PageHeader from "@/components/layout/PageHeader.vue"
import { useClientTable } from "@/data/clientTable"
import { exportOverallScores, getDefaultFilters, getOverallScoreRows, getOverallTrend, type DashboardFilters as Filters, type OverallScoreRow } from "@/data/pms"
import { routeFor } from "@/utils/routes"
import { OVERALL_DISTRIBUTION, overallBand, percent, remarkPill } from "@/utils/scoreBands"
import DashboardFilters from "../dashboard/DashboardFilters.vue"
import DonutChart from "../dashboard/DonutChart.vue"
import ExportDialog from "../dashboard/ExportDialog.vue"
import ScoreStatCard from "../dashboard/ScoreStatCard.vue"
import ScoreTablePanel from "../dashboard/ScoreTablePanel.vue"
import SortHeader from "../dashboard/SortHeader.vue"
import TrendChart from "../dashboard/TrendChart.vue"

const RELOAD_DELAY_MS = 300
const TREND_CHOICES = [3, 6, 12]
const SORTABLE = [
	{ key: "employee", label: "Employee Code" },
	{ key: "employee_name", label: "Employee Name" },
	{ key: "department", label: "Department" },
	{ key: "designation", label: "Designation" },
	{ key: "kpi_score", label: "KPI Score" },
	{ key: "review_score", label: "360 Score" },
	{ key: "overall_score", label: "Overall Score" },
]

const router = useRouter()
// Null until the month the dashboard opens on is known
const filters = ref<Filters | null>(null)
const filtersShown = ref(true)
const exportOpen = ref(false)
const trendMonths = ref(6)
const trend = ref<{ label: string; avg_score: number | null }[]>([])
// The employee whose scores the dialog shows
const details = ref<OverallScoreRow | null>(null)

const rows = ref<OverallScoreRow[]>([])
const loading = ref(true)
const error = ref<string | null>(null)
const table = reactive(useClientTable(rows, (row) => `${row.employee_name} ${row.employee}`))

let requestId = 0
async function load() {
	if (!filters.value?.fiscalYear) return
	const id = ++requestId
	loading.value = true
	error.value = null
	try {
		const data = await getOverallScoreRows(filters.value)
		// A slower, older request must not overwrite a newer one
		if (id !== requestId) return
		rows.value = data
		table.reset()
	} catch (e: any) {
		if (id === requestId) error.value = e?.messages?.[0] || "Could not load the scores"
	} finally {
		if (id === requestId) loading.value = false
	}
}

let trendRequest = 0
/** The trend runs over other months than the table, so it loads apart and never holds the table up. */
async function loadTrend() {
	if (!filters.value?.fiscalYear) return
	const id = ++trendRequest
	const data = await getOverallTrend(filters.value, trendMonths.value).catch(() => [])
	if (id === trendRequest) trend.value = data
}

// A change of filter reloads by itself; one that sets several filters reloads once
let timer: ReturnType<typeof setTimeout> | undefined
watch(filters, () => {
	clearTimeout(timer)
	timer = setTimeout(() => {
		load()
		loadTrend()
	}, RELOAD_DELAY_MS)
})
watch(trendMonths, loadTrend)

const trendPoints = computed(() => trend.value.map((month) => ({ label: month.label, value: month.avg_score })))
/** The employees with an overall score, by band. */
const slices = computed(() =>
	OVERALL_DISTRIBUTION.map((band) => ({
		label: band.label,
		color: band.color,
		count: rows.value.filter((row) => row.overall_score !== null && overallBand(row.overall_score).label === band.key).length,
	}))
)
getDefaultFilters().then((defaults) => (filters.value = defaults))

const periodNote = computed(() => {
	if (!filters.value) return ""
	return filters.value.view === "Quarterly"
		? `KPI score is the average of the months of ${filters.value.quarter}.`
		: `KPI score of ${filters.value.month}; 360 score of its quarter.`
})

/** Mean of the scores that exist, with how many of the employees have one. */
function average(key: "kpi_score" | "review_score" | "overall_score") {
	const scores = rows.value.map((row) => row[key]).filter((score): score is number => score !== null)
	return {
		value: scores.length ? percent(scores.reduce((sum, score) => sum + score, 0) / scores.length) : "—",
		sub: `${scores.length} of ${rows.value.length} submitted`,
	}
}
const topPerformer = computed(() => rows.value.reduce<OverallScoreRow | null>((best, row) => (row.overall_score !== null && (!best || row.overall_score > best.overall_score!) ? row : best), null))

const cards = computed(() => {
	const top = topPerformer.value
	return [
		{ title: "Total Employees", value: String(rows.value.length), sub: "Active Employees", icon: "lucide-users", tint: "#eaf2ff", accent: "#2563eb" },
		{ title: "Average KPI Score", ...average("kpi_score"), icon: "lucide-trending-up", tint: "#e9f9ef", accent: "#16a34a" },
		{ title: "Average 360 Score", ...average("review_score"), icon: "lucide-star", tint: "#fef6e0", accent: "#f59e0b" },
		{ title: "Average Overall Score", ...average("overall_score"), icon: "lucide-trophy", tint: "#f2edfd", accent: "#7c3aed" },
		{
			title: "Top Performer",
			value: top?.employee_name || "—",
			sub: top ? `${top.employee} · ${percent(top.overall_score)} Overall Score` : "No data",
			icon: "lucide-award",
			tint: "#fdecec",
			accent: "#dc2626",
		},
	]
})

const detailItems = computed(() => {
	const row = details.value!
	return [
		{ label: "Employee Code", value: row.employee },
		{ label: "Employee Name", value: row.employee_name },
		{ label: "Department", value: row.department },
		{ label: "Designation", value: row.designation },
		{ label: "KPI Score", value: percent(row.kpi_score) },
		{ label: "360 Score", value: percent(row.review_score) },
		{ label: "Overall Score", value: percent(row.overall_score) },
		{ label: "Overall Remark", value: row.overall_remark },
	]
})

function moreOptions(row: OverallScoreRow) {
	return [
		{ label: "View Employee", icon: "lucide-user", onClick: () => router.push(routeFor("Employee", row.employee)!) },
		{
			label: "View KPI Results",
			icon: "lucide-chart-column",
			onClick: () => router.push({ name: "KpiResultList", query: { q: row.employee, fiscal_year: filters.value!.fiscalYear } }),
		},
	]
}
</script>

<style scoped>
.score-pill {
	display: inline-block;
	padding: 3px 10px;
	border-radius: 999px;
	font-size: 12px;
	font-weight: 600;
}
</style>
