<template>
	<PageHeader :crumbs="[{ label: 'KPI Dashboard' }]">
		<template #actions>
			<Button icon-left="lucide-filter" label="Filters" :aria-pressed="filtersShown" @click="filtersShown = !filtersShown" />
			<Button variant="solid" icon-left="lucide-download" label="Export" :disabled="!rows.length" @click="exportOpen = true" />
		</template>
	</PageHeader>

	<div class="flex min-h-0 flex-1 flex-col overflow-y-auto">
		<DashboardFilters v-if="filters && filtersShown" v-model="filters" />
		<p class="px-5 pb-2.5 text-[12.5px] text-ch-ink-3" :class="{ 'pt-2.5': !filtersShown }">Overview of employee KPI performance.</p>

		<div class="mb-3 flex shrink-0 flex-wrap gap-3 px-5">
			<ScoreStatCard v-for="card in cards" :key="card.title" v-bind="card" trend :loading="loading" />
		</div>

		<div class="mb-3 flex shrink-0 flex-wrap items-stretch gap-3 px-5">
			<section class="min-w-0 flex-[3_1_480px] rounded-[10px] border border-ch-line bg-ch-surface px-4 py-3">
				<header class="mb-1 flex items-center justify-between">
					<h3 class="text-[14px] font-semibold text-ch-ink">KPI Score Trend</h3>
					<select v-model.number="trendMonths" aria-label="Trend length" class="rounded-[6px] border border-ch-line bg-ch-surface px-1.5 py-[3px] text-[12.5px] text-ch-ink">
						<option v-for="months in TREND_CHOICES" :key="months" :value="months">Last {{ months }} Months</option>
					</select>
				</header>
				<TrendChart :points="trendPoints" label="Avg KPI Score" />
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
			title="Employee KPI Performance"
			search-placeholder="Search employee..."
			note="KPI scores are calculated based on approved submissions."
			:columns="7"
			:total="table.filtered.length"
			:page-count="table.pageCount"
			:pages="table.pages"
			:loading="loading"
			:error="error"
		>
			<template #head>
				<SortHeader v-for="column in SORTABLE" :key="column.key" :active="table.sortKey === column.key" :order="table.sortOrder" @sort="table.toggleSort(column.key)">
					{{ column.label }}
				</SortHeader>
				<th>Rating</th>
				<th>Remark</th>
				<th>Action</th>
			</template>

			<tr v-for="row in table.pageRows" :key="row.employee">
				<td>
					<div class="flex items-center gap-2.5">
						<span class="flex size-8 shrink-0 items-center justify-center rounded-full bg-[#dbeafe] text-[12px] font-bold text-[#1d4ed8]">{{ initials(row.employee_name) }}</span>
						<div class="min-w-0">
							<div class="font-semibold text-ch-ink">{{ row.employee_name }}</div>
							<div class="text-[12px] text-ch-ink-3">{{ row.employee }}</div>
						</div>
					</div>
				</td>
				<td>{{ row.designation || "—" }}</td>
				<td>
					<template v-if="row.kpi_submitted">
						<span class="score-pill" :style="SUBMITTED_PILL">Submitted</span>
						<div class="mt-0.5 text-[11.5px] text-ch-ink-3">on {{ formatDateShort(row.kpi_modified) }}</div>
					</template>
					<span v-else class="score-pill" :style="PENDING_PILL">Pending</span>
				</td>
				<td class="min-w-[110px]">
					<template v-if="row.overall_score !== null">
						<div class="text-[15px] font-bold tabular-nums text-ch-ink">{{ row.overall_score.toFixed(2) }}</div>
						<div class="my-1 h-1.5 w-full overflow-hidden rounded-[6px] bg-[#eef0f2]">
							<div class="h-full rounded-[6px]" :style="{ width: `${Math.min(100, row.overall_score)}%`, background: kpiBand(row.overall_score).color }" />
						</div>
						<div class="text-[11.5px]" :style="{ color: kpiBand(row.overall_score).color }">{{ kpiBand(row.overall_score).label }}</div>
					</template>
					<template v-else>—</template>
				</td>
				<td>
					<span v-if="row.overall_score !== null" class="score-pill" :style="kpiBand(row.overall_score).pill">{{ kpiBand(row.overall_score).label }}</span>
					<template v-else>—</template>
				</td>
				<td>{{ row.remark || "—" }}</td>
				<td class="whitespace-nowrap">
					<div class="flex items-center gap-1">
						<Button size="sm" :icon="action(row).icon" :aria-label="action(row).label" :tooltip="action(row).label" :route="action(row).route" />
						<Dropdown :options="[{ label: 'View Employee', icon: 'lucide-user', onClick: () => router.push(routeFor('Employee', row.employee)!) }]" align="end">
							<Button size="sm" icon="lucide-ellipsis-vertical" :aria-label="`More about ${row.employee_name}`" />
						</Dropdown>
					</div>
				</td>
			</tr>
		</ScoreTablePanel>
	</div>

	<ExportDialog v-model:open="exportOpen" :download="(fileType) => exportKpiOverview(filters!, fileType)" />
</template>

<script setup lang="ts">
import { computed, reactive, ref, watch } from "vue"
import { useRouter, type RouteLocationRaw } from "vue-router"
import { Button, Dropdown } from "frappe-ui"
import PageHeader from "@/components/layout/PageHeader.vue"
import { useClientTable } from "@/data/clientTable"
import { exportKpiOverview, getDefaultFilters, getKpiOverview, type DashboardFilters as Filters, type KpiOverview, type KpiRow } from "@/data/pms"
import { formatDateShort, initials } from "@/utils/format"
import { routeFor } from "@/utils/routes"
import { KPI_DISTRIBUTION, kpiBand } from "@/utils/scoreBands"
import DashboardFilters from "../dashboard/DashboardFilters.vue"
import DonutChart from "../dashboard/DonutChart.vue"
import ExportDialog from "../dashboard/ExportDialog.vue"
import ScoreStatCard from "../dashboard/ScoreStatCard.vue"
import ScoreTablePanel from "../dashboard/ScoreTablePanel.vue"
import SortHeader from "../dashboard/SortHeader.vue"
import TrendChart from "../dashboard/TrendChart.vue"

const RELOAD_DELAY_MS = 300
const TREND_CHOICES = [3, 6, 12]
const SUBMITTED_PILL = { background: "#e8f9ee", color: "#15803d" }
const PENDING_PILL = { background: "#fef3e0", color: "#b45309" }
const SORTABLE = [
	{ key: "employee_name", label: "Employee" },
	{ key: "designation", label: "Designation" },
	{ key: "kpi_submitted", label: "Status" },
	{ key: "overall_score", label: "KPI Score" },
]

const router = useRouter()
// Null until the month the dashboard opens on is known
const filters = ref<Filters | null>(null)
const filtersShown = ref(true)
const trendMonths = ref(6)
const exportOpen = ref(false)

const overview = ref<KpiOverview | null>(null)
const loading = ref(true)
const error = ref<string | null>(null)
const rows = computed(() => overview.value?.rows || [])
const table = reactive(useClientTable(rows, (row) => `${row.employee_name} ${row.employee}`))

let requestId = 0
async function load() {
	if (!filters.value?.fiscalYear) return
	const id = ++requestId
	loading.value = true
	error.value = null
	try {
		const data = await getKpiOverview(filters.value, trendMonths.value)
		// A slower, older request must not overwrite a newer one
		if (id !== requestId) return
		overview.value = data
		table.reset()
	} catch (e: any) {
		if (id === requestId) error.value = e?.messages?.[0] || "Could not load the KPIs"
	} finally {
		if (id === requestId) loading.value = false
	}
}

// A change of filter reloads by itself; one that sets several filters reloads once
let timer: ReturnType<typeof setTimeout> | undefined
watch([filters, trendMonths], () => {
	clearTimeout(timer)
	timer = setTimeout(load, RELOAD_DELAY_MS)
})
getDefaultFilters().then((defaults) => (filters.value = defaults))

const trend = computed(() => overview.value?.trend || [])
const trendPoints = computed(() => trend.value.map((month) => ({ label: month.label, value: month.avg_score })))
const slices = computed(() => KPI_DISTRIBUTION.map((band) => ({ label: band.label, color: band.color, count: overview.value?.distribution[band.key] || 0 })))
const topPerformer = computed(() => rows.value.reduce<KpiRow | null>((best, row) => (row.overall_score !== null && (!best || row.overall_score > best.overall_score!) ? row : best), null))

const cards = computed(() => {
	const summary = overview.value?.summary
	const total = summary?.total_employees || 0
	const share = (count: number) => `${(total ? (count / total) * 100 : 0).toFixed(2)}% of total`
	const top = topPerformer.value
	return [
		{ title: "Total Employees", value: String(total), sub: "All active employees", icon: "lucide-users", tint: "#eaf2ff", accent: "#2563eb" },
		{
			title: "KPI Submitted",
			value: String(summary?.kpi_submitted || 0),
			sub: share(summary?.kpi_submitted || 0),
			icon: "lucide-circle-check",
			tint: "#e9f9ef",
			accent: "#16a34a",
			series: trend.value.map((month) => month.submitted_count),
		},
		{
			title: "Pending Reviews",
			value: String(summary?.pending_reviews || 0),
			sub: share(summary?.pending_reviews || 0),
			icon: "lucide-clock",
			tint: "#fef6e0",
			accent: "#f59e0b",
			series: trend.value.map((month) => Math.max(0, total - month.submitted_count)),
		},
		{
			title: "Average KPI Score",
			value: summary?.avg_score === null || summary?.avg_score === undefined ? "—" : summary.avg_score.toFixed(2),
			...againstLastMonth(summary?.avg_score_delta),
			icon: "lucide-star",
			tint: "#f2edfd",
			accent: "#7c3aed",
			series: trend.value.map((month) => month.avg_score),
		},
		{
			title: "Top Performer",
			value: top?.employee_name || "—",
			sub: top ? `${top.employee} · ${top.overall_score!.toFixed(2)} KPI Score` : "No data",
			icon: "lucide-trophy",
			tint: "#fdecec",
			accent: "#dc2626",
		},
	]
})

function againstLastMonth(delta: number | null | undefined): { sub: string; subTone?: "up" | "down" } {
	if (delta === null || delta === undefined) return { sub: "No prior data" }
	if (delta > 0) return { sub: `↑ ${delta.toFixed(2)} vs last month`, subTone: "up" }
	if (delta < 0) return { sub: `↓ ${Math.abs(delta).toFixed(2)} vs last month`, subTone: "down" }
	return { sub: "→ 0.00 vs last month" }
}

/** What can be done about an employee's KPIs of the month: read the result, fill it in, or start
 * with the template the result is made from. */
function action(row: KpiRow): { icon: string; label: string; route: RouteLocationRaw } {
	if (row.kpi_submitted) return { icon: "lucide-eye", label: "View KPI Result", route: routeFor("KPI Result", row.kpi_result_name!)! }
	if (row.kpi_result_name) return { icon: "lucide-pencil", label: "Fill in the KPI Result", route: routeFor("KPI Result", row.kpi_result_name)! }
	if (row.kpi_template) return { icon: "lucide-clipboard-list", label: "Open the KPI Template to submit it", route: routeFor("KPI Template", row.kpi_template)! }
	const period = { employee: row.employee, fiscal_year: filters.value!.fiscalYear, month: filters.value!.month }
	return { icon: "lucide-plus", label: "Create the KPI Template", route: { name: "KpiTemplateNew", query: period } }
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
