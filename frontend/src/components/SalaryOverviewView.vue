<template>
	<!-- One scroll area under the page header: the summary, checks and filters above the table are too tall
	     to leave the table room to scroll on its own -->
	<div class="min-h-0 flex-1 overflow-y-auto">
		<div class="flex flex-col gap-3 px-5 pt-3">
			<div class="flex flex-wrap items-center gap-2">
				<!-- The Payroll Dashboard sets company and cycle in its own header -->
				<template v-if="!hideScope">
					<div class="w-56">
						<FilterLink v-model="state.company" doctype="Company" placeholder="All companies" />
					</div>
					<PayrollCycleNav show-rule :company="state.company" :from="state.from" :to="state.to" @update:from="state.from = $event" @update:to="state.to = $event" />
				</template>
				<Button class="ml-auto" icon-left="lucide-file-spreadsheet" label="Export to Excel" :loading="exporting" :disabled="!filtered.length" @click="exportRows" />
			</div>
			<slot name="toolbar" />
			<PayrollAuditPanel v-if="audit" :rows="rows" :period="state" :loading="loading" />
			<CollapsibleSection title="Summary" :storage-key="`summary`" :summary="`${formatNumber(rows.length)} employees`">
				<SalaryStatTiles v-model="state.tile" :tiles="TILES" :counts="tileCounts" :loading="loading" />
			</CollapsibleSection>
			<div class="flex flex-wrap items-center gap-2">
				<SegmentedTabs v-model="state.view" :tabs="STRUCTURE_VIEWS.map((v) => ({ label: v.label, value: v.key, count: viewCounts[v.key] }))" />
				<SegmentedTabs v-model="state.layout" class="ml-auto" :tabs="LAYOUTS" />
			</div>
		</div>

		<FilterBar v-model:search="state.search" :total="filtered.length" :active="hasFilters" search-placeholder="Search name, ID, department…" noun="employee" @clear="overview.clearFilters">
			<FilterLink v-model="state.employee" doctype="Employee" placeholder="Employee" :filters="companyFilter" />
			<FilterLink v-model="state.department" doctype="Department" placeholder="Department" :filters="companyFilter" />
			<FilterLink v-model="state.structure" doctype="Salary Structure" placeholder="Salary structure" :filters="companyFilter" />
			<FilterLink v-model="state.account" doctype="Account" placeholder="Payable account" :filters="accountFilters" />
		</FilterBar>

		<div v-if="selectable && selected.length" class="mx-5 mb-2 flex flex-wrap items-center gap-2 rounded-4 bg-ch-subtle px-3 py-2 text-[13px]">
			<span class="font-medium">{{ selected.length }} selected</span>
			<slot name="bulk" :rows="selectedRows" />
			<Button size="sm" variant="ghost" label="Clear selection" class="ml-auto" @click="selected = []" />
		</div>

		<p v-if="byDepartment && !loading && !groups.length" class="px-5 py-8 text-center text-ch-ink-3">No employees match these filters</p>
		<template v-for="group in groups" :key="group.key">
			<!-- By department, each department has a header with its payroll progress and can be folded away -->
			<button
				v-if="byDepartment"
				type="button"
				class="mx-5 mt-3 flex w-[calc(100%-2.5rem)] flex-wrap items-center gap-x-3 gap-y-1 rounded-4 border border-ch-line bg-ch-subtle px-3 py-2 text-left text-[13px]"
				:aria-expanded="!collapsed.includes(group.key)"
				@click="toggleGroup(group.key)"
			>
				<span class="lucide-chevron-right size-4 text-ch-ink-3 transition-transform" :class="{ 'rotate-90': !collapsed.includes(group.key) }" aria-hidden="true" />
				<span class="font-medium text-ch-ink">{{ group.label }}</span>
				<span class="text-ch-ink-3">{{ group.rows.length }} employees</span>
				<span class="ml-auto flex flex-wrap items-center gap-1.5">
					<StatusBadge pill tone="green" :status="`${group.submitted} submitted`" />
					<StatusBadge v-if="group.draft" pill tone="amber" :status="`${group.draft} draft`" />
					<StatusBadge v-if="group.pending" pill tone="red" :status="`${group.pending} pending`" />
					<span class="h-1.5 w-20 overflow-hidden rounded-full bg-ch-line" :title="`${group.submitted} of ${group.rows.length} submitted`">
						<span class="block h-full rounded-full bg-ch-green-dot" :style="{ width: `${(group.submitted / group.rows.length) * 100}%` }" />
					</span>
				</span>
			</button>
			<DataTable
				v-if="!byDepartment || !collapsed.includes(group.key)"
				v-model:selected="selected"
				:selectable="selectable && !byDepartment"
				:columns="shownColumns"
				:rows="group.rows"
				:loading="loading"
				:error="error"
				:sort-field="state.sort"
				:sort-order="state.order"
				:show-clear="hasFilters"
				empty-icon="lucide-users"
				empty-message="No employees match these filters"
				mobile-aside="slip_status"
				min-width="1080px"
				@sort="overview.toggleSort"
				@row-click="(row) => (quickView = row.name)"
				@clear-filters="overview.clearFilters"
			>
				<template #cell-name="{ row }">
					<span class="font-medium text-ch-primary">{{ row.name }}</span>
				</template>
				<template #cell-salary_structure="{ row }">
					<RouterLink
						v-if="row.salary_structure"
						:to="routeFor('Salary Structure Assignment', row.assignment)!"
						class="flex min-w-0 items-center gap-1.5"
						:title="`Open assignment ${row.assignment}`"
						@click.stop
					>
						<span class="truncate rounded-full bg-ch-subtle px-2 py-0.5 text-[12px] font-medium text-ch-ink-2 hover:text-ch-ink">{{ row.salary_structure }}</span>
						<StatusBadge v-if="row.structure_inactive" pill tone="red" status="Inactive" />
					</RouterLink>
					<StatusBadge v-else tone="amber" status="Missing" />
				</template>
				<template #cell-slip_status="{ row }">
					<RouterLink v-if="row.salary_slip" :to="routeFor('Salary Slip', row.salary_slip)!" class="inline-flex" @click.stop>
						<StatusBadge pill doctype="Salary Slip" :status="row.slip_status" />
					</RouterLink>
					<StatusBadge v-else pill tone="gray" status="Pending" />
				</template>
				<template #cell-actions="{ row }">
					<div class="flex justify-end gap-1.5" @click.stop>
						<slot name="actions" :row="row" />
						<Button size="sm" icon="lucide-eye" aria-label="Quick view" tooltip="Quick view" @click="quickView = row.name" />
						<Button size="sm" icon-left="lucide-user" label="Profile" :route="employeeRoute(row.name)" />
					</div>
				</template>
			</DataTable>
		</template>

		<Pager v-if="!byDepartment" v-model:page="state.page" v-model:page-size="state.pageSize" :total="filtered.length" />
	</div>

	<EmployeeQuickView :employee="quickView" :from="state.from" :to="state.to" @close="quickView = null" @changed="overview.load" />
</template>

<script setup lang="ts">
import { computed, ref, watch } from "vue"
import { Button } from "frappe-ui"
import CollapsibleSection from "@/components/CollapsibleSection.vue"
import DataTable, { type Column } from "@/components/DataTable.vue"
import EmployeeQuickView from "@/components/EmployeeQuickView.vue"
import FilterBar from "@/components/FilterBar.vue"
import FilterLink from "@/components/FilterLink.vue"
import Pager from "@/components/Pager.vue"
import PayrollAuditPanel from "@/components/PayrollAuditPanel.vue"
import PayrollCycleNav from "@/components/PayrollCycleNav.vue"
import SalaryStatTiles from "@/components/SalaryStatTiles.vue"
import SegmentedTabs from "@/components/SegmentedTabs.vue"
import StatusBadge from "@/components/StatusBadge.vue"
import { COLUMNS, STRUCTURE_VIEWS, TILES, exportSalaryOverview, groupByDepartment, type SalaryRow } from "@/data/salaryOverview"
import type { SalaryOverview } from "@/data/useSalaryOverview"
import { formatNumber } from "@/utils/format"
import { readStorage, writeStorage } from "@/utils/storage"
import { routeFor } from "@/utils/routes"

/** Company and period pickers, summary tiles, structure chips, filters and the employee table of a salary overview page. */
const props = defineProps<{ overview: SalaryOverview; columns: Column[]; audit?: boolean; hideScope?: boolean; selectable?: boolean }>()
defineSlots<{
	toolbar?: () => any
	actions?: (props: { row: Record<string, any> }) => any
	/** Actions on the ticked rows, shown above the table while any are ticked. */
	bulk?: (props: { rows: SalaryRow[] }) => any
}>()

// Top-level bindings, so the template reads them without .value
const { state, rows, loading, error, tileCounts, viewCounts, filtered, pageRows, hasFilters } = props.overview

// The employee whose quick view is open
const quickView = ref<string | null>(null)
const exporting = ref(false)

const companyFilter = computed(() => (state.company ? { company: state.company } : undefined))
// Payroll payable accounts are liabilities, as HRMS asks of them
const accountFilters = computed(() => ({ root_type: "Liability", is_group: 0, ...(companyFilter.value || {}) }))

const LAYOUTS = [
	{ label: "Table", value: "table" },
	{ label: "By department", value: "departments" },
]
const byDepartment = computed(() => state.layout === "departments")
// The table pages through its rows; by department every employee shows, under their department
const groups = computed(() => (byDepartment.value ? groupByDepartment(filtered.value) : [{ key: "all", label: "", rows: pageRows.value, submitted: 0, draft: 0, pending: 0 }]))

// Departments folded away, remembered for the next visit
const COLLAPSED_KEY = "centhr-salary-overview-collapsed-departments"
const collapsed = ref<string[]>(readCollapsed())
watch(collapsed, (value) => writeStorage(COLLAPSED_KEY, JSON.stringify(value)))
function readCollapsed(): string[] {
	try {
		const value = JSON.parse(readStorage(COLLAPSED_KEY, "[]"))
		return Array.isArray(value) ? value : []
	} catch {
		return []
	}
}
function toggleGroup(key: string) {
	collapsed.value = collapsed.value.includes(key) ? collapsed.value.filter((k) => k !== key) : [...collapsed.value, key]
}

// Employee IDs ticked for a bulk action; a new period or company starts over, while a reload (the
// dashboard polls while a payroll entry is queued) keeps those still listed
const selected = ref<string[]>([])
const selectedRows = computed(() => rows.value.filter((r) => selected.value.includes(r.name)))
watch([() => state.company, () => state.from, () => state.to], () => (selected.value = []))
watch(rows, (value) => {
	const listed = new Set(value.map((r) => r.name))
	if (selected.value.some((name) => !listed.has(name))) selected.value = selected.value.filter((name) => listed.has(name))
})
// With every company listed, each row needs to say whose employee it is
const shownColumns = computed(() =>
	state.company ? props.columns : props.columns.flatMap((c) => (c.key === "employee_name" ? [c, COLUMNS.company] : [c]))
)

async function exportRows() {
	exporting.value = true
	try {
		await exportSalaryOverview(state.company, state, filtered.value.map((r) => r.name))
	} catch {
		// downloadFile already showed the server's message
	} finally {
		exporting.value = false
	}
}

const employeeRoute = (name: string) => routeFor("Employee", name)!
</script>
