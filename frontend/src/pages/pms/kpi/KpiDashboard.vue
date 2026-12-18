<template>
	<PageHeader :crumbs="[{ label: 'KPI Dashboard' }]">
		<template #actions>
			<Button icon-left="lucide-filter" label="Filters" :aria-pressed="filtersShown" @click="filtersShown = !filtersShown" />
			<Button variant="solid" icon-left="lucide-download" label="Export" :disabled="!rows.length" @click="exportOpen = true" />
		</template>
	</PageHeader>

	<div class="flex min-h-0 flex-1 flex-col overflow-y-auto">
		<DashboardFilters v-if="filters && filtersShown" v-model="filters" />
		<ScorePulse class="mx-5 mb-3 shrink-0" :class="{ 'mt-2.5': !filtersShown }" v-bind="pulse" :loading="loading" />

		<div class="mb-3 flex shrink-0 flex-wrap items-stretch gap-3 px-5">
			<section :class="CHART_CARD" class="flex-[3_1_480px]">
				<header class="mb-2 flex items-start justify-between gap-2">
					<div>
						<h3 class="text-[15px] font-bold text-ch-ink">KPI score trend</h3>
						<p class="text-[12.5px] text-ch-ink-3">Average score of the submitted KPIs, month by month</p>
					</div>
					<select v-model.number="trendMonths" aria-label="Trend length" class="rounded-full border-0 bg-ch-subtle py-1 pl-3 pr-7 text-[12.5px] font-medium text-ch-ink">
						<option v-for="months in TREND_CHOICES" :key="months" :value="months">Last {{ months }} months</option>
					</select>
				</header>
				<TrendChart :points="trendPoints" label="Avg KPI Score" />
			</section>
			<section :class="CHART_CARD" class="flex-[2_1_360px]">
				<h3 class="text-[15px] font-bold text-ch-ink">Performance distribution</h3>
				<p class="mb-3 text-[12.5px] text-ch-ink-3">Submitted KPIs by rating</p>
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
					<div class="flex items-center gap-3">
						<PersonAvatar :name="row.employee_name" :size="34" />
						<div class="min-w-0">
							<div class="truncate font-semibold text-ch-ink">{{ row.employee_name }}</div>
							<div class="text-[12px] text-ch-ink-3">{{ row.employee }}</div>
						</div>
					</div>
				</td>
				<td class="text-ch-ink-2">{{ row.designation || "—" }}</td>
				<td>
					<span class="score-pill" :style="row.kpi_submitted ? SUBMITTED_PILL : PENDING_PILL">
						<span class="size-1.5 rounded-full bg-current" aria-hidden="true" />{{ row.kpi_submitted ? "Submitted" : "Pending" }}
					</span>
					<div v-if="row.kpi_submitted" class="mt-0.5 text-[11.5px] text-ch-ink-3">{{ formatDateShort(row.kpi_modified) }}</div>
				</td>
				<td>
					<ScoreRing v-if="row.overall_score !== null" :value="row.overall_score" :size="42" :colors="ringColors(kpiBand(row.overall_score).label)">
						<span class="text-[11.5px] font-bold tabular-nums text-ch-ink">{{ Math.round(row.overall_score) }}</span>
					</ScoreRing>
					<span v-else class="text-ch-ink-4">—</span>
				</td>
				<td>
					<span v-if="row.overall_score !== null" class="score-pill" :style="kpiBand(row.overall_score).pill">{{ kpiBand(row.overall_score).label }}</span>
					<span v-else class="text-ch-ink-4">—</span>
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
import { formatDateShort } from "@/utils/format"
import { routeFor } from "@/utils/routes"
import { KPI_DISTRIBUTION, kpiBand, ringColors } from "@/utils/scoreBands"
import DashboardFilters from "../dashboard/DashboardFilters.vue"
import DonutChart from "../dashboard/DonutChart.vue"
import ExportDialog from "../dashboard/ExportDialog.vue"
import PersonAvatar from "../dashboard/PersonAvatar.vue"
import ScorePulse from "../dashboard/ScorePulse.vue"
import ScoreRing from "../dashboard/ScoreRing.vue"
import ScoreTablePanel from "../dashboard/ScoreTablePanel.vue"
import SortHeader from "../dashboard/SortHeader.vue"
import TrendChart from "../dashboard/TrendChart.vue"

const RELOAD_DELAY_MS = 300
const TREND_CHOICES = [3, 6, 12]
const CHART_CARD = "min-w-0 rounded-[16px] border border-ch-line bg-ch-surface p-4 shadow-[0_1px_3px_rgba(16,24,40,0.05)]"
const SUBMITTED_PILL = { background: "var(--pms-slate)", color: "var(--pms-paper)" }
const PENDING_PILL = { background: "var(--pms-wash)", color: "var(--pms-slate)", boxShadow: "inset 0 0 0 1px var(--pms-mist)" }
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

const summary = computed(() => overview.value?.summary)
const pulse = computed(() => {
	const total = summary.value?.total_employees || 0
	const done = summary.value?.kpi_submitted || 0
	const pending = summary.value?.pending_reviews || 0
	const excellent = overview.value?.distribution.excellent || 0
	const share = (count: number, of: number) => (of ? (count / of) * 100 : 0)
	const average = summary.value?.avg_score
	const top = topPerformer.value
	return {
		score: {
			value: average,
			label: "Average KPI",
			band: average === null || average === undefined ? "No scores yet" : kpiBand(average).label,
			note: againstLastMonth(summary.value?.avg_score_delta).sub,
		},
		stats: [
			{ label: "Employees", value: String(total), sub: "All active employees", icon: "lucide-users" },
			{ label: "KPI submitted", value: String(done), sub: `${share(done, total).toFixed(1)}% of employees`, icon: "lucide-circle-check", progress: share(done, total) },
			{ label: "Pending reviews", value: String(pending), sub: `${share(pending, total).toFixed(1)}% still to come`, icon: "lucide-clock", progress: share(pending, total) },
			{ label: "Excellent", value: String(excellent), sub: "Scored 90 or more", icon: "lucide-sparkles", progress: share(excellent, done) },
		],
		top: top ? { name: top.employee_name, code: top.employee, score: top.overall_score!.toFixed(1) } : null,
	}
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
	display: inline-flex;
	align-items: center;
	gap: 5px;
	padding: 2px 10px;
	border-radius: 999px;
	font-size: 12px;
	font-weight: 600;
}
</style>
