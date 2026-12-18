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

		<ScorePulse class="mx-5 mb-3 shrink-0" v-bind="pulse" :loading="loading" />

		<div class="mb-3 flex shrink-0 flex-wrap items-stretch gap-3 px-5">
			<section :class="CHART_CARD" class="flex-[3_1_480px]">
				<header class="mb-2 flex items-start justify-between gap-2">
					<div>
						<h3 class="text-[15px] font-bold text-ch-ink">Overall score trend</h3>
						<p class="text-[12.5px] text-ch-ink-3">Average overall score, month by month</p>
					</div>
					<select v-model.number="trendMonths" aria-label="Trend length" class="rounded-full border-0 bg-ch-subtle py-1 pl-3 pr-7 text-[12.5px] font-medium text-ch-ink">
						<option v-for="months in TREND_CHOICES" :key="months" :value="months">Last {{ months }} months</option>
					</select>
				</header>
				<TrendChart :points="trendPoints" label="Avg Overall Score" />
			</section>
			<section :class="CHART_CARD" class="flex-[2_1_360px]">
				<h3 class="text-[15px] font-bold text-ch-ink">Performance distribution</h3>
				<p class="mb-3 text-[12.5px] text-ch-ink-3">Employees with an overall score, by band</p>
				<DonutChart :slices="slices" />
			</section>
		</div>

		<ScoreTablePanel
			v-model:search="table.search"
			v-model:page="table.page"
			v-model:page-size="table.pageSize"
			title="Employee scores"
			search-placeholder="Search by employee name or code..."
			:columns="8"
			:total="table.filtered.length"
			:page-count="table.pageCount"
			:pages="table.pages"
			:loading="loading"
			:error="error"
		>
			<template #head>
				<th class="w-12">#</th>
				<SortHeader v-for="column in SORTABLE" :key="column.key" :active="table.sortKey === column.key" :order="table.sortOrder" @sort="table.toggleSort(column.key)">
					{{ column.label }}
				</SortHeader>
				<th>Overall Remark</th>
				<th>Actions</th>
			</template>

			<tr v-for="row in table.pageRows" :key="row.employee" class="cursor-pointer" @click="details = row">
				<td class="tabular-nums text-ch-ink-3">{{ row.sl_no }}</td>
				<td>
					<div class="flex items-center gap-3">
						<PersonAvatar :name="row.employee_name" :size="34" />
						<div class="min-w-0">
							<div class="truncate font-semibold text-ch-ink">{{ row.employee_name }}</div>
							<div class="text-[12px] text-ch-ink-3">{{ row.employee }}</div>
						</div>
					</div>
				</td>
				<td class="max-w-[240px]">
					<div class="truncate text-ch-ink">{{ row.designation || "—" }}</div>
					<div class="truncate text-[12px] text-ch-ink-3">{{ row.department || "—" }}</div>
				</td>
				<td v-for="score in rowScores(row)" :key="score.key">
					<span v-if="score.value === null" class="text-ch-ink-4">—</span>
					<div v-else class="flex items-center gap-2">
						<ScoreRing :value="score.value" :size="score.main ? 46 : 40" :thickness="score.main ? 5 : 4" :colors="ringColors(overallBand(score.value).label)">
							<span class="font-bold tabular-nums text-ch-ink" :class="score.main ? 'text-[12.5px]' : 'text-[11.5px]'">{{ Math.round(score.value) }}</span>
						</ScoreRing>
						<span v-if="score.note" class="text-[11.5px] leading-4 text-ch-amber-ink">{{ score.note }}</span>
					</div>
				</td>
				<td>
					<span v-if="row.overall_remark" class="score-pill" :style="remarkPill(row.overall_remark, row.overall_score)">{{ row.overall_remark }}</span>
					<span v-else class="text-ch-ink-4">—</span>
				</td>
				<td class="whitespace-nowrap">
					<div class="flex items-center gap-1" @click.stop>
						<Button size="sm" icon="lucide-eye" aria-label="Employee score details" tooltip="Employee score details" @click="details = row" />
						<Dropdown :options="moreOptions(row)" align="end">
							<Button size="sm" icon="lucide-ellipsis-vertical" :aria-label="`More about ${row.employee_name}`" />
						</Dropdown>
					</div>
				</td>
			</tr>
		</ScoreTablePanel>
	</div>

	<ScoreDetailsDialog
		:row="details"
		@close="details = null"
		@employee="(row) => router.push(routeFor('Employee', row.employee)!)"
		@kpi-results="(row) => openKpiResults(row)"
	/>

	<ExportDialog v-model:open="exportOpen" :download="(fileType) => exportOverallScores(filters!, fileType)" />
</template>

<script setup lang="ts">
import { computed, reactive, ref, watch } from "vue"
import { useRouter } from "vue-router"
import { Button, Dropdown } from "frappe-ui"
import PageHeader from "@/components/layout/PageHeader.vue"
import { useClientTable } from "@/data/clientTable"
import { exportOverallScores, getDefaultFilters, getOverallScoreRows, getOverallTrend, type DashboardFilters as Filters, type OverallScoreRow } from "@/data/pms"
import { routeFor } from "@/utils/routes"
import { OVERALL_DISTRIBUTION, overallBand, percent, remarkPill, ringColors } from "@/utils/scoreBands"
import DashboardFilters from "../dashboard/DashboardFilters.vue"
import DonutChart from "../dashboard/DonutChart.vue"
import ExportDialog from "../dashboard/ExportDialog.vue"
import PersonAvatar from "../dashboard/PersonAvatar.vue"
import ScorePulse from "../dashboard/ScorePulse.vue"
import ScoreRing from "../dashboard/ScoreRing.vue"
import ScoreTablePanel from "../dashboard/ScoreTablePanel.vue"
import SortHeader from "../dashboard/SortHeader.vue"
import TrendChart from "../dashboard/TrendChart.vue"
import ScoreDetailsDialog from "./ScoreDetailsDialog.vue"

const RELOAD_DELAY_MS = 300
const TREND_CHOICES = [3, 6, 12]
const SORTABLE = [
	{ key: "employee_name", label: "Employee" },
	{ key: "designation", label: "Role" },
	{ key: "kpi_score", label: "KPI" },
	{ key: "review_score", label: "360" },
	{ key: "overall_score", label: "Overall" },
]
const CHART_CARD = "min-w-0 rounded-[16px] border border-ch-line bg-ch-surface p-4 shadow-[0_1px_3px_rgba(16,24,40,0.05)]"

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

/** Mean of the scores that exist, and how many employees have one. */
function average(key: "kpi_score" | "review_score" | "overall_score") {
	const scores = rows.value.map((row) => row[key]).filter((score): score is number => score !== null)
	return { value: scores.length ? scores.reduce((sum, score) => sum + score, 0) / scores.length : null, count: scores.length }
}
const topPerformer = computed(() => rows.value.reduce<OverallScoreRow | null>((best, row) => (row.overall_score !== null && (!best || row.overall_score > best.overall_score!) ? row : best), null))

const pulse = computed(() => {
	const total = rows.value.length
	const sub = (count: number) => `${count} of ${total} employees`
	const shown = (value: number | null) => (value === null ? "—" : value.toFixed(1))
	const share = (count: number) => (total ? (count / total) * 100 : 0)
	const [kpi, review, overall] = [average("kpi_score"), average("review_score"), average("overall_score")]
	const top = topPerformer.value
	return {
		score: {
			value: overall.value,
			label: "Average overall",
			band: overall.value === null ? "No scores yet" : overallBand(overall.value).label,
			note: `Across ${overall.count} scored employees`,
		},
		stats: [
			{ label: "Employees", value: String(total), sub: "Active employees", icon: "lucide-users" },
			{ label: "Average KPI", value: shown(kpi.value), sub: sub(kpi.count), icon: "lucide-trending-up", progress: share(kpi.count) },
			{ label: "Average 360", value: shown(review.value), sub: sub(review.count), icon: "lucide-star", progress: share(review.count) },
			{ label: "Scored", value: String(overall.count), sub: "With an overall score", icon: "lucide-circle-check", progress: share(overall.count) },
		],
		top: top ? { name: top.employee_name, code: top.employee, score: percent(top.overall_score) } : null,
	}
})

/** The three scores of a row; the 360 says so while reviews are missing. */
function rowScores(row: OverallScoreRow) {
	return [
		{ key: "kpi", value: row.kpi_score, note: "" },
		{ key: "review", value: row.review_score, note: row.reviews_done < row.reviews_total ? `${row.reviews_done}/${row.reviews_total} reviews` : "" },
		{ key: "overall", value: row.overall_score, note: "", main: true },
	]
}

function openKpiResults(row: OverallScoreRow) {
	router.push({ name: "KpiResultList", query: { q: row.employee, fiscal_year: filters.value!.fiscalYear } })
}

function moreOptions(row: OverallScoreRow) {
	return [
		{ label: "View Employee", icon: "lucide-user", onClick: () => router.push(routeFor("Employee", row.employee)!) },
		{ label: "View KPI Results", icon: "lucide-chart-column", onClick: () => openKpiResults(row) },
	]
}
</script>

<style scoped>
.score-pill {
	display: inline-block;
	padding: 2px 10px;
	border-radius: 999px;
	font-size: 12px;
	font-weight: 600;
}
</style>
